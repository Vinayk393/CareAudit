# Data plan

No raw source files are present in Phase 0. `data/raw/` is ignored because hospital files and current CMS releases must be reproducibly fetched and attributed by the Phase 1 ingester.

## Approved source families

| Source | Intended Phase 1 use | Status |
| --- | --- | --- |
| CMS Medicare NCCI PTP edits | Current hospital and practitioner Column 1/Column 2 edits, effective and deletion dates, modifier indicator | Use the official quarterly ZIP releases linked by CMS; current at build time must be recorded during ingestion. |
| CMS NCCI Policy Manual | Citation chunks with page numbers | Use the current official PDF chapters required by a particular finding. |
| Hospital MRFs | Published gross, cash, payer, and negotiated charge records | Three Phase 1 candidates selected below. At least one JSON and one CSV source are represented. |

## Phase 1 hospital candidates

These sources were retrieved and normalized locally on 2026-12-05. Raw files stay in ignored `data/raw/`; only their source URLs, hashes, and normalized citation coordinates are stored.

| Hospital | Size/type rationale | Public source | Expected format |
| --- | --- | --- | --- |
| Stanford Health Care (CA) | Large academic/tertiary center | [Hospital transparency page](https://stanfordhealthcare.org/content/shc/en/for-patients-visitors/price-transparency.html) and its linked [MRF](https://stanfordhealthcare.org/content/dam/SHC/patientsandvisitors/pricingtransparency/946174066_stanford-health-care_standardcharges.json) | JSON |
| Highland Hospital of Rochester (NY) | Medium nonprofit community hospital | [Hospital-hosted MRF](https://www.urmc.rochester.edu/getmedia/5479e418-958b-4a8a-b3ab-610f5962d661/160743037-HIGHLAND-HOSPITAL-OF-ROCHESTER-standardcharges.csv) | CSV tall |
| Strong Memorial Hospital (NY) | Large nonprofit teaching hospital | [Hospital-hosted MRF](https://www.urmc.rochester.edu/getmedia/b1fa98a4-bf2c-4b54-883d-edbc50653e7a/161029490-STRONG-MEMORIAL-HOSPITAL-standardcharges.csv) | CSV tall |

## Selection protocol

Before an MRF is admitted, the ingester will save its direct source URL, retrieval timestamp, SHA-256, declared format, organizational identifier, parser version, and row counts. It will reject non-machine-readable documents, Excel/PDF substitutes, and absent code fields. This keeps citations resolvable to a source file and row.

## Seed verification — 2026-12-05

The local seed retained only the configured common billing-code subset, not the full MRF corpus. This is deliberate to fit the planned Neon free storage budget while preserving source file and row coordinates for every imported record.

| Source | SHA-256 | Retained records | Parsing note |
| --- | --- | ---: | --- |
| Stanford Health Care JSON | `0b2bca16f8d971e98ea865d6047584b949a63b5c7e017ce0082b4a0511e62915` | 123 | CMS JSON v3 `standard_charge_information` is flattened across its code and charge arrays. |
| Highland Hospital of Rochester CSV | `734164aedc20c29937da4cb769c097737448302ecae8aa2527c2aec8a57b9816` | 1,465 | CMS CSV tall has two metadata rows before the actual charge header. |
| Strong Memorial Hospital CSV | `b3cb782a58cea8fba4af6ca28d0a03a0d710541b3e241c2ded866a118d858989` | 7,975 | CMS CSV tall has two metadata rows before the actual charge header. |
| CMS Hospital PTP v330r0 | User-downloaded after AMA license acceptance | 1,871,935 | 2027 Q1; four official TXT files: f1 475,118; f2 474,975; f3 474,870; f4 446,972. |

Sample verification query: the imported record for NCCI pair `0001A`/`0591T` resolves to `ccioph-v330r0-f1.txt`, source row 7, modifier indicator `1`, effective `2022-01-01`, deletion `2023-12-31`. A price query for Highland code `71046` resolves, for example, to source row `1526134` with published gross charge `$437.00`.

## Local seed run

`make seed` downloads the three listed MRFs and retains only a small set of common shoppable codes. It needs one local prerequisite: CMS places the current NCCI Hospital PTP downloads behind an AMA license-acceptance page. After accepting the terms yourself, download all four current Hospital PTP ZIPs and save them as `data/raw/ncci_hospital_ptp_f1.zip` through `data/raw/ncci_hospital_ptp_f4.zip`; the source release is recorded in `app/data/config.py`. Raw source files remain ignored and are never committed.

