# CareAudit

> A privacy-conscious medical-billing review tool that turns a redacted itemized bill into evidence-backed questions for a billing office.

[**Try the live demo →**](https://care-audit-nine.vercel.app/audit) · [How it works](https://care-audit-nine.vercel.app/how-it-works) · [Price lookup](https://care-audit-nine.vercel.app/prices) · [About & privacy](https://care-audit-nine.vercel.app/about)

CareAudit is a portfolio project—not medical, legal, or financial advice. It does not determine what a person owes or whether a claim will be paid.

## Try it in 30 seconds

1. Open the [live audit demo](https://care-audit-nine.vercel.app/audit).
2. Choose **Clinic & lab** under “Try a sample bill.”
3. Leave the third-party AI processing acknowledgement unchecked to use the local, no-network demo path.
4. Review the six extracted lines and select **Confirm lines and run audit**.

The sample surfaces four distinct questions: a duplicate office visit, E&M context, overlapping metabolic panels (`80053` + `80048`), and a unit-limit question for `36415 × 3`. The demo uses only synthetic data and does not send the sample bill to an API.

## What it demonstrates

| User need | CareAudit behavior |
| --- | --- |
| Understand an itemized bill | Parses editable line items: code, modifiers, units, charge, date, and description. |
| Spot potentially questionable patterns | Checks duplicate charges, E&M context, NCCI panel overlap, unit limits, and published-price differences. |
| Know why an item was flagged | Connects findings to bill-line evidence and CMS/public-source citations where available. |
| Start a billing-office conversation | Produces a question-letter draft from selected findings. |
| Avoid unnecessary transmission | Default Demo mode parses and audits in the browser, with no `/api/` request or third-party AI call. |

## Product flow

```text
Paste redacted bill / choose sample
              ↓
Confirm and edit extracted line items
              ↓
Run deterministic checks + source retrieval
              ↓
Review evidence-backed questions
              ↓
Create a billing-office question letter
```

## Architecture

```mermaid
flowchart LR
  W[Next.js clinical portal] -->|confirmed, redacted line items| A[FastAPI audit service]
  W -->|demo mode| D[Browser deterministic rules]
  A --> G[Confirmation-gated workflow]
  G --> R[CMS NCCI and price retrieval]
  G --> L[Optional Gemini then Groq explanation]
  A --> S[SSE findings and telemetry]
  R --> P[(PostgreSQL + pgvector)]
  A --> C[(Redis cache and live-provider limit)]
```

The web application deploys on [Vercel](https://care-audit-nine.vercel.app); the API is designed for a single-worker Render deployment. See [docs/DEPLOY.md](docs/DEPLOY.md) for environment and proxy guidance.

## Safety and privacy boundaries

- Upload **synthetic or redacted text-based PDFs** (5 MB / 10 pages maximum) or paste redacted itemized text. PDFs are processed in memory only, pre-redacted before any model call, and never stored.
- Every audit requires line-item confirmation before server-side rules run.
- Raw bill text is not included in structured logs or metrics; the extractor uses a SHA-256 source hash for correlation.
- Live AI processing requires an explicit acknowledgement. The system sends normalized line-item fields where possible, not raw bill text.
- The PII detector is only a backstop and cannot reliably identify names. Do not paste names or other personal information.

## Verified project signals

- **71 Python tests passed and one was skipped** in the latest local suite run. Build, Docker, GPU, and hosted-provider results are reported separately when actually run.
- **Two one-click synthetic samples** exercise the recruiter demo path.
- **138 synthetic evaluation cases** and **20 generated PDF extraction fixtures** are included; mock evaluations do not call an LLM provider.
- The three-way Base Qwen3-4B / QLoRA / hosted evaluator is committed but marked pending until GPU and provider runs occur.

For resume-ready, repository-verified claims and limitations, see [docs/RESUME_PORTFOLIO_PACK.md](docs/RESUME_PORTFOLIO_PACK.md).

## Run locally

```bash
cp .env.example .env
docker compose up --build
```

Open `http://localhost:3000`; API health is at `http://localhost:8000/health`.

Common checks:

```bash
make test
make eval-mock
docker compose run --rm web npm run build
```

The repository contains only synthetic bill examples. Locally seeded public hospital-price and CMS NCCI source files stay in ignored `data/raw/`; see [docs/DATA.md](docs/DATA.md) for provenance and verification.

## Data and licensing guardrails

CareAudit uses public CMS material and selected hospital-published records. CPT is owned by the AMA; this repository does not redistribute a full CPT set or long descriptors. Synthetic data only is committed.

## Optional technical exploration

The local-only QLoRA benchmark in [ml/](ml/) generates 3,600 reproducible synthetic bill-extraction pairs, holds out entire layouts, and writes code F1, strict JSON validity, exact-code accuracy, and p50/p95 latency after a local T4 GPU run. It is explicitly marked `not_run` until executed—no performance figures are invented.

## Design trade-offs & failure modes

- Deterministic NCCI and unit checks run after editable extraction confirmation: this makes rule inputs inspectable, but it cannot recover fields a user leaves incorrect.
- Pure vector search is weak for opaque five-digit CPT/HCPCS identifiers, so exact-code and lexical paths complement pgvector similarity.
- PDF extraction intentionally handles selectable text only. Image-only/scanned PDFs return a clear error rather than silently performing unverified OCR.
- Redis is used when reachable for cache and live-provider limit state; a bounded in-memory fallback keeps local demos usable but is not shared across processes.
- Live-provider explanations are opt-in, privacy-restricted, and can fall back to deterministic demo mode for quota, rate-limit, or provider failures.
