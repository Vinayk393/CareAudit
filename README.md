# CareAudit

CareAudit helps people formulate evidence-backed questions about a **redacted** U.S. medical bill. It is not medical, legal, or financial advice and never determines what anyone owes.

## Local start

1. Copy `.env.example` to `.env` and add only the provider credentials you choose to use.
2. Run `docker compose up --build`.
3. Open `http://localhost:3000`; API health is at `http://localhost:8000/health`.

The repository contains only synthetic bill examples. Locally seeded public hospital-price and CMS NCCI source files stay in ignored `data/raw/`; see `docs/DATA.md` for provenance and verification.

## Extraction privacy

Paste only a redacted bill. The deterministic extractor creates a SHA-256 source hash for correlation and never logs raw bill text. It always asks the person using CareAudit to confirm or correct extracted lines before any audit proceeds.

The PII detector is only a backstop for a raw-text fallback: it cannot reliably identify names. Never paste names or other unredacted personal information.

## Retrieval verification

After `make seed`, run `make index` to rebuild exact-code, PostgreSQL full-text, and pgvector retrieval indexes. Run `make eval-retrieval` for the deterministic code-query comparison; the output is written to `eval/results/retrieval.json` and `eval/results/retrieval.svg`.

## Audit rules

The Phase 4 audit graph pauses for line-item confirmation before checks run. Its rules and evidence boundaries are documented in `docs/RULES.md`.

## Data and licensing guardrails

The repository will use only public CMS material and selected hospital-published records. CPT is owned by the AMA; CareAudit will not redistribute a full CPT set or long descriptors. Synthetic data only is committed.

