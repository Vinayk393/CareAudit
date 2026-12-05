# Data plan

No raw source files are present in Phase 0. `data/raw/` is ignored because hospital files and current CMS releases must be reproducibly fetched and attributed by the Phase 1 ingester.

## Approved source families

| Source | Intended Phase 1 use | Status |
| --- | --- | --- |
| CMS Medicare NCCI PTP edits | Current hospital and practitioner Column 1/Column 2 edits, effective and deletion dates, modifier indicator | Use the official quarterly ZIP releases linked by CMS; current at build time must be recorded during ingestion. |
| CMS NCCI Policy Manual | Citation chunks with page numbers | Use the current official PDF chapters required by a particular finding. |
| Hospital MRFs | Published gross, cash, payer, and negotiated charge records | Select three public hospital files after validating direct download URLs and CMS-template conformance. At least one JSON and one CSV source are required. |

## Selection protocol

Before an MRF is admitted, the ingester will save its direct source URL, retrieval timestamp, SHA-256, declared format, organizational identifier, parser version, and row counts. It will reject non-machine-readable documents, Excel/PDF substitutes, and absent code fields. This keeps citations resolvable to a source file and row.

