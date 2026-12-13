# CareAudit — Antigravity handoff

## Open this project

- **Local repository:** `/Users/vinaykrishna/Documents/Codex/2026-12-05/plan-plan-users-vinaykrishna-codex-plugins`
- **GitHub:** `https://github.com/Vinayk393/CareAudit`
- **Primary branch:** `main`
- **Current handoff commit:** `674bce2` (`docs: add desktop walkthrough GIF and Kaggle T4 QLoRA benchmark`)
- **Live web demo:** `https://care-audit-nine.vercel.app/audit`
- **Live API:** `https://careaudit-api.onrender.com/health`

Do not add `.env`, API keys, Neon URLs, real patient data, raw hospital-price archives, adapters/model weights, or generated build artifacts to Git.

## What this product is

CareAudit is a portfolio medical-billing question tool. A user submits a **synthetic or redacted** itemized bill, confirms editable extracted line items, then receives source-backed questions to ask a billing office. It is not medical, legal, or financial advice and must never determine liability, coverage, or what a user owes.

The intended end-to-end flow is:

1. Paste redacted text or upload a selectable-text PDF.
2. Extract, pre-redact, and show editable line items.
3. Run deterministic duplicate, E&M-context, NCCI panel-overlap, unit-limit, price, and code-quality checks.
4. Display evidence/citations and create a question-letter draft.

The default browser Demo mode does not call a provider. Live explanations are opt-in and require `acknowledged_third_party_processing=true`.

## Architecture map

| Area | Location | Notes |
| --- | --- | --- |
| Next.js 14 portal | `apps/web/app/` | Routes: `/`, `/audit`, `/prices`, `/how-it-works`, `/about`, `/appeal`. Main audit UI: `apps/web/app/audit/page.tsx`. |
| FastAPI API | `apps/api/app/` | Entrypoint: `main.py`; agent workflow: `agent.py`; schemas: `schemas.py`. |
| Extraction/privacy | `extraction.py`, `pdf_extraction.py`, `privacy.py` | PDFs are in-memory only; reject scans with no selectable text; redact before model use. |
| Rules/retrieval | `rules.py`, `code_rules.py`, `price_rules.py`, `retrieval.py`, `citations.py` | Deterministic rules follow editable extraction confirmation. |
| LLM/runtime | `llm.py`, `runtime.py`, `telemetry.py`, `audit_logging.py` | Gemini primary, Groq fallback; quota/demo fallback, SSE metrics, structured logs without raw bill text. |
| Evaluation | `eval/` | Synthetic/mock, PDF, retrieval, local LoRA, and three-way evaluator code/results. |
| QLoRA | `ml/train_lora.py`, `ml/train_lora.ipynb`, `ml/README.md` | Synthetic data generator: `eval/synth/lora_data.py`. |
| Deployment | `render.yaml`, `vercel.json`, `docs/DEPLOY.md` | Render API, Vercel frontend, Neon/pgvector, Redis when available. |
| Verification | `Makefile`, `scripts/smoke.sh`, `scripts/playwright_live_smoke.mjs` | Docker tests and live browser smoke coverage. |

## Run locally

```bash
cp .env.example .env
docker compose up --build
make test
make eval-mock
docker compose run --rm web npm ci
docker compose run --rm web npm run build
```

Open `http://localhost:3000`; API health is `http://localhost:8000/health`.

For a deployed smoke test:

```bash
scripts/smoke.sh https://careaudit-api.onrender.com
docker run --rm -v "$PWD:/work:ro" -w /tmp mcr.microsoft.com/playwright:v1.49.1-noble sh -lc 'npm init -y >/dev/null && npm install playwright@1.49.1 >/dev/null && cp /work/scripts/playwright_live_smoke.mjs ./smoke.mjs && SAMPLE_PDF=/work/apps/web/public/samples/sample-er-bill.pdf node smoke.mjs'
```

## Verified state at handoff

- Docker API suite: **61 passed** on 2026-12-06.
- Local Python suite: **71 passed, 1 skipped** (reported separately from Docker).
- Next.js production build completed with TypeScript validation/linting and seven static routes.
- Live Playwright: **12 route HTTP-200 checks** across desktop and mobile; four PDF extraction/review checks passed; sample audit telemetry appeared on both audit and appeal screens.
- Live Render PDF endpoint is deployed and responds successfully.
- Synthetic fixture evaluation: **138 synthetic cases** and **20 PDF text-extraction fixtures**. Treat all published mock metrics as synthetic-fixture results, never production/patient-data claims.

## Model-evaluation status — do not blur these results

### Completed and committed

`eval/results/base_benchmark.json` and `eval/results/lora_benchmark.json` contain a real **Kaggle Tesla T4** benchmark:

- Model family: `Qwen/Qwen3-1.7B`.
- Synthetic generator: 3,600 records, seed `20261205`; 2,400 train / 1,200 held-out `messy_ocr` and `modifier` layouts.
- QLoRA configuration: 4-bit NF4, PEFT `r=16`, `alpha=32`, two epochs; 300 steps in 32m45s; train loss `0.01019`; peak VRAM `2.48 GiB`.
- Raw zero-shot completion prompt: 0% schema validity, 0.0 code F1, 308.0 ms p50.
- QLoRA adapter: 100% schema validity, 1.0 code F1, 91.68 ms p50.

These figures are limited to the synthetic held-out fixture and the raw-prompt protocol documented in `README.md`; they are not real-bill, hosted-provider, or clinical-safety results.

### Still pending

- `eval/results/three_way.json` is intentionally `pending_model_runs` for the originally designed **Qwen3-4B base vs 4B QLoRA vs hosted API** comparison.
- Hosted API benchmark is pending because no provider-run evaluation has been recorded.
- Do not replace the pending report with inferred or copied values. Run the exact evaluator only when all three actual model runs and their raw outputs are available.

## Non-negotiable privacy and honesty constraints

1. Never log raw bill text, PDF bytes, PII, keys, or database URLs. Use counts, hashes, latency, token counts, model ID, cache state, and error codes only.
2. PDFs must remain in memory (`BytesIO`), capped at 5 MB and 10 pages. Never persist them to disk, object storage, database, telemetry, or logs.
3. Redact PII before every possible provider interaction. Normal provider prompts may contain only normalized billing fields—not original free text.
4. Keep the explicit third-party processing acknowledgement. No acknowledgement, absent key, rate limit, daily cap, or quota/provider error must degrade to clearly labelled demo mode.
5. Preserve the citation/evidence distinction: findings are questions to ask, not determinations or claims of overbilling.
6. Never commit raw CMS archives, real patient material, model adapters/weights, `.env`, or secrets.

## Deployment facts

- Vercel root directory: `apps/web`; browser-visible `NEXT_PUBLIC_API_URL` must contain no secret.
- Render root directory: `apps/api`; start command uses **one worker** because fallback session/quota/cache state is process-local.
- Render is configured to auto-deploy from `main`. `CORS_ORIGINS`, `DATABASE_URL`, and any provider keys are managed only in Render's encrypted environment settings.
- Use `TRUST_PROXY_HEADERS` plus `TRUSTED_PROXY_COUNT` for the Render proxy path. See `docs/DEPLOY.md` before changing client-IP handling.

## Recommended first actions for Antigravity

1. Read `README.md`, `docs/DEPLOY.md`, `docs/DECISIONS.md`, and `docs/RESUME_PORTFOLIO_PACK.md` before editing.
2. Run `git status --short`, `make test`, `make eval-mock`, and the frontend production build before starting feature work.
3. Run `scripts/playwright_live_smoke.mjs` against the Vercel deployment after any changes to `/audit`, PDF intake, or appeal telemetry.
4. Make small, single-purpose commits with tests. Preserve history; fix mistakes with follow-up commits rather than rewriting `main`.
5. Before claiming an AI metric, link it to its saved raw JSON in `eval/results/` and document model, fixture split, runtime, prompt protocol, and limits.
