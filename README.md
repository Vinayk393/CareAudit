# CareAudit

CareAudit helps people formulate evidence-backed questions about a **redacted** U.S. medical bill. It is not medical, legal, or financial advice and never determines what anyone owes.

## Local start

1. Copy `.env.example` to `.env` and add only the provider credentials you choose to use.
2. Run `docker compose up --build`.
3. Open `http://localhost:3000`; API health is at `http://localhost:8000/health`.

This is Phase 0: it contains no real or patient data and no price or NCCI data yet. See `docs/DECISIONS.md` for current constraints and `docs/DATA.md` for approved Phase 1 sources.

## Data and licensing guardrails

The repository will use only public CMS material and selected hospital-published records. CPT is owned by the AMA; CareAudit will not redistribute a full CPT set or long descriptors. Synthetic data only is committed.

