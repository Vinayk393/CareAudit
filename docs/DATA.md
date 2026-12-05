# Data plan

No raw source files are present in Phase 0. `data/raw/` is ignored because hospital files and current CMS releases must be reproducibly fetched and attributed by the Phase 1 ingester.

## Approved source families

| Source | Intended Phase 1 use | Status |
| --- | --- | --- |
| CMS Medicare NCCI PTP edits | Current hospital and practitioner Column 1/Column 2 edits, effective and deletion dates, modifier indicator | Use the official quarterly ZIP releases linked by CMS; current at build time must be recorded during ingestion. |
| CMS NCCI Policy Manual | Citation chunks with page numbers | Use the current official PDF chapters required by a particular finding. |
| Hospital MRFs | Published gross, cash, payer, and negotiated charge records | Three Phase 1 candidates selected below. At least one JSON and one CSV source are represented. |

## Phase 1 hospital candidates

These are candidates, not downloaded datasets. The ingester must revalidate each HTTP response, format, and current file date before accepting it.

| Hospital | Size/type rationale | Public source | Expected format |
| --- | --- | --- | --- |
| Stanford Health Care (CA) | Large academic/tertiary center | [Hospital transparency page](https://stanfordhealthcare.org/content/shc/en/for-patients-visitors/price-transparency.html) and its linked [MRF](https://stanfordhealthcare.org/content/dam/SHC/patientsandvisitors/pricingtransparency/946174066_stanford-health-care_standardcharges.json) | JSON |
| UW Medical Center (WA) | Public academic system | [UW Medicine transparency page](https://www.uwmedicine.org/patient-resources/billing-and-insurance/price-transparency) (links individual facility MRFs) | Revalidate before use |
| Strong Memorial Hospital (NY) | Large nonprofit teaching hospital | [Hospital-hosted MRF](https://www.urmc.rochester.edu/getmedia/b1fa98a4-bf2c-4b54-883d-edbc50653e7a/161029490-STRONG-MEMORIAL-HOSPITAL-standardcharges.csv) | CSV tall |

## Selection protocol

Before an MRF is admitted, the ingester will save its direct source URL, retrieval timestamp, SHA-256, declared format, organizational identifier, parser version, and row counts. It will reject non-machine-readable documents, Excel/PDF substitutes, and absent code fields. This keeps citations resolvable to a source file and row.

