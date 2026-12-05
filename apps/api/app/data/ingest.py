"""Idempotent, auditable ingestion of public hospital and CMS records."""

import csv
import hashlib
import io
import os
import zipfile
from collections.abc import Iterator
from datetime import date, datetime
from pathlib import Path
from typing import Any

import ijson
import psycopg
import requests

from app.data.config import HOSPITAL_SOURCES, NCCI_HOSPITAL_PTP_URL, HospitalSource
from app.data.normalize import code_candidates, normalize_price_row, text

RAW_DIR = Path("/app/data/raw")
COMMON_CODES = {"99213", "99214", "99215", "71046", "72148", "74177", "80053", "85025", "93000", "36415"}


def download(source: HospitalSource) -> tuple[Path, str]:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    destination = RAW_DIR / f"{source.hospital_id}.{source.file_format}"
    probe = requests.get(source.url, headers={"Range": "bytes=0-0"}, timeout=(10, 30))
    probe.raise_for_status()
    content_range = probe.headers.get("Content-Range", "")
    expected_bytes = int(content_range.rsplit("/", maxsplit=1)[-1]) if "/" in content_range else None
    if expected_bytes is not None and destination.exists() and destination.stat().st_size == expected_bytes:
        with destination.open("rb") as existing:
            return destination, hashlib.file_digest(existing, "sha256").hexdigest()

    temporary = destination.with_suffix(f"{destination.suffix}.part")
    digest = hashlib.sha256()
    with requests.get(source.url, stream=True, timeout=(10, 180)) as response:
        response.raise_for_status()
        with temporary.open("wb") as output:
            for block in response.iter_content(1024 * 1024):
                if block:
                    digest.update(block)
                    output.write(block)
    temporary.replace(destination)
    return destination, digest.hexdigest()


def rows_from_csv(path: Path) -> Iterator[dict[str, Any]]:
    with path.open("r", encoding="utf-8-sig", newline="") as raw:
        # CMS CSV tall v3 starts with a metadata header/value pair; its third
        # physical row is the actual per-charge column header.
        next(raw, None)
        next(raw, None)
        yield from csv.DictReader(raw)


def rows_from_json(path: Path) -> Iterator[dict[str, Any]]:
    # CMS JSON v2.0 MRFs are arrays under standard_charge_information.
    with path.open("rb") as raw:
        yield from ijson.items(raw, "standard_charge_information.item")


def normalized_json_rows(raw: dict[str, Any], row_number: int) -> Iterator[dict[str, Any]]:
    """Flatten CMS JSON v3 code_information × standard_charges records."""
    for code_info in raw.get("code_information", []):
        code = text(code_info.get("code"))
        if not code:
            continue
        for charge in raw.get("standard_charges", []):
            yield {
                "code": code.upper(),
                "code_type": text(code_info.get("type")),
                "description": text(raw.get("description")),
                "setting": text(charge.get("setting")),
                "payer": text(charge.get("payer_name")),
                "plan": text(charge.get("plan_name")),
                "gross": charge.get("gross_charge"),
                "cash": charge.get("discounted_cash"),
                "negotiated": charge.get("negotiated_dollar"),
                "min_neg": charge.get("standard_charge|min"),
                "max_neg": charge.get("standard_charge|max"),
                "source_row": row_number,
            }


def seed_hospital(connection: psycopg.Connection[Any], source: HospitalSource) -> int:
    path, digest = download(source)
    rows = rows_from_csv(path) if source.file_format == "csv" else rows_from_json(path)
    accepted = 0
    with connection.cursor() as cursor:
        cursor.execute("DELETE FROM prices WHERE hospital_id = %s", (source.hospital_id,))
        cursor.execute("DELETE FROM hospitals WHERE id = %s", (source.hospital_id,))
        cursor.execute(
            "INSERT INTO hospitals (id, name, source_url, source_sha256) VALUES (%s, %s, %s, %s)",
            (source.hospital_id, source.name, source.url, digest),
        )
        for row_number, raw in enumerate(rows, start=2):
            normalized_rows = (
                normalized_json_rows(raw, row_number)
                if source.file_format == "json"
                else (normalize_price_row(raw, row_number),)
            )
            for row in normalized_rows:
                if row is None:
                    continue
                matching_code = next((code for code in code_candidates(raw) if code in COMMON_CODES), row["code"])
                if matching_code not in COMMON_CODES:
                    continue
                row["code"] = matching_code
                cursor.execute(
                """INSERT INTO prices (hospital_id, code, code_type, description, setting, payer, plan,
                   gross, cash, negotiated, min_neg, max_neg, source_file, source_row)
                   VALUES (%(hospital_id)s, %(code)s, %(code_type)s, %(description)s, %(setting)s, %(payer)s,
                   %(plan)s, %(gross)s, %(cash)s, %(negotiated)s, %(min_neg)s, %(max_neg)s, %(source_file)s,
                   %(source_row)s)""",
                    {**row, "hospital_id": source.hospital_id, "source_file": path.name},
                )
                accepted += 1
    return accepted


def parse_date(value: str | None) -> date | None:
    if not value:
        return None
    for fmt in ("%m/%d/%Y", "%Y-%m-%d", "%m/%d/%y", "%Y%m%d"):
        try:
            return datetime.strptime(value.strip(), fmt).date()
        except ValueError:
            pass
    return None


def seed_ncci(connection: psycopg.Connection[Any]) -> int:
    paths = sorted(RAW_DIR.glob("ncci_hospital_ptp_f*.zip"))
    if len(paths) != 4:
        raise FileNotFoundError(
            f"CMS requires all four current Hospital PTP source ZIPs after accepting the AMA license. "
            f"Download {NCCI_HOSPITAL_PTP_URL} and save each as ncci_hospital_ptp_f1.zip through f4.zip in {RAW_DIR}."
        )
    inserted = 0
    with connection.cursor() as cursor:
        cursor.execute("TRUNCATE ncci_ptp_edits")
        with cursor.copy(
            """COPY ncci_ptp_edits
            (code_1, code_2, modifier_indicator, effective_date, deletion_date, source_file, source_row)
            FROM STDIN"""
        ) as copy:
            for path in paths:
                with zipfile.ZipFile(path) as archive:
                    for member in archive.namelist():
                        if not member.lower().endswith(".txt"):
                            continue
                        with archive.open(member) as handle:
                            content = io.TextIOWrapper(handle, encoding="latin-1", newline="")
                            for row_number, row in enumerate(csv.reader(content, delimiter="\t"), start=1):
                                if len(row) < 7 or not (text(row[0]) or "").isalnum():
                                    continue
                                copy.write_row(
                                    (
                                        text(row[0]),
                                        text(row[1]),
                                        text(row[5]) or "",
                                        parse_date(text(row[3])),
                                        parse_date(text(row[4])),
                                        member,
                                        row_number,
                                    )
                                )
                                inserted += 1
    return inserted


def seed() -> dict[str, int]:
    database_url = os.environ["DATABASE_URL"]
    ncci_paths = list(RAW_DIR.glob("ncci_hospital_ptp_f*.zip"))
    if len(ncci_paths) != 4:
        raise FileNotFoundError(
            f"CMS requires all four current Hospital PTP source ZIPs after accepting the AMA license. "
            f"Download {NCCI_HOSPITAL_PTP_URL} and save each as ncci_hospital_ptp_f1.zip through f4.zip in {RAW_DIR}."
        )
    schema = Path(__file__).with_name("schema.sql").read_text()
    with psycopg.connect(database_url, autocommit=False) as connection:
        connection.execute(schema)
        price_rows = sum(seed_hospital(connection, source) for source in HOSPITAL_SOURCES)
        ncci_rows = seed_ncci(connection)
        connection.commit()
    return {"prices": price_rows, "ncci_ptp_edits": ncci_rows}
