"""Versioned public data sources; secrets never belong here."""

from dataclasses import dataclass


@dataclass(frozen=True)
class HospitalSource:
    hospital_id: str
    name: str
    url: str
    file_format: str


HOSPITAL_SOURCES = (
    HospitalSource(
        "stanford-health-care",
        "Stanford Health Care",
        "https://stanfordhealthcare.org/content/dam/SHC/patientsandvisitors/"
        "pricingtransparency/946174066_stanford-health-care_standardcharges.json",
        "json",
    ),
    HospitalSource(
        "highland-hospital-rochester",
        "Highland Hospital of Rochester",
        "https://www.urmc.rochester.edu/getmedia/5479e418-958b-4a8a-b3ab-610f5962d661/"
        "160743037-HIGHLAND-HOSPITAL-OF-ROCHESTER-standardcharges.csv",
        "csv",
    ),
    HospitalSource(
        "strong-memorial-hospital",
        "Strong Memorial Hospital",
        "https://www.urmc.rochester.edu/getmedia/b1fa98a4-bf2c-4b54-883d-edbc50653e7a/"
        "161029490-STRONG-MEMORIAL-HOSPITAL-standardcharges.csv",
        "csv",
    ),
)

# CMS presents the AMA license before this file. The user must download it after
# accepting the terms, then put the ZIP at this ignored local location.
NCCI_HOSPITAL_PTP_URL = (
    "https://www.cms.gov/files/zip/"
    "medicare-ncci-q1-2027-hospital-ptp-edits-ccioph-v330r0-f1.zip"
)
