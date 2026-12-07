# CareAudit — verified resume and portfolio pack

## Verified project facts

- Built a full-stack medical-billing question tool with a Next.js 14 frontend and a FastAPI/Python backend, deployed to Vercel and Render.
- Implemented deterministic duplicate-charge, E&M-context, NCCI panel-overlap, unit-limit, price-comparison, and code-quality checks with source citations.
- Latest local Python-suite run: **71 passing tests and 1 skipped test**. This is not a Docker or deployed-service result.
- Docker Desktop rebuild completed on 2026-12-06; the configured `make test` container suite passed **61/61 tests**. The lower count reflects the API container's configured `tests/` suite, not the root synthetic-evaluation tests.
- The Dockerized Next.js 14 production build completed with TypeScript validation and linting enabled, producing all seven static application routes. The frontend lockfile is committed so future `npm ci` runs are reproducible.
- After Render deployed source revision `b97bd64`, Playwright verified all six public Vercel routes at desktop and mobile widths (**12 HTTP 200 route checks**), plus **four successful PDF extraction/review checks** (one-click sample and direct sample-PDF upload in each viewport). Both complete sample-PDF audits also displayed Run Telemetry on the audit and appeal pages; the live `/extract-pdf` endpoint returned HTTP 200.
- Frozen mock evaluation includes **138 synthetic cases** and **20 generated text-based PDF fixtures**; no patient data or provider calls are used.
- Mock-evaluation metrics: **100% extraction field F1**, **100% strict schema validity**, **0.0% clean-bill false-positive rate**, and **100% citation fixture resolution/match rate**.
- The committed retrieval comparison reports hybrid and vector-only scores only as a **synthetic fixture ranking comparison**, not Neon, cross-encoder, or production retrieval measurements.
- Includes a reproducible **3,600-record synthetic** QLoRA extraction-data generator (seed `20261205`) and a PyTorch/Transformers/PEFT/TRL `SFTTrainer` pipeline. On a Kaggle Tesla T4 (`Qwen/Qwen3-1.7B`, 2 epochs, `300` steps, `train_loss=0.01019`, peak VRAM `~2.48 GiB`), evaluation across **1,200 held-out** `messy_ocr` and `modifier` records (`batch_size=32`) improved strict JSON schema validity and code F1 from **0.0** (raw zero-shot base) to **1.0** while cutting batched p50 latency **3.36×** (**308.0 ms** → **91.68 ms**). Hosted-provider API runs remain pending.

## Resume bullets

- Built and deployed CareAudit, a full-stack Next.js/FastAPI patient-billing portal that converts redacted itemized bills into citation-backed questions using deterministic duplicate, price, CMS NCCI, and unit-limit checks.
- Designed a privacy-first audit workflow with editable extraction review, PII-aware provider opt-in, SSE progress streaming, and structured logging/metrics that exclude raw bill text.
- Developed a 138-case synthetic evaluation corpus plus 20 generated PDF fixtures, with mock-only measurements separated from future GPU and hosted-provider evaluation.
- Fine-tuned `Qwen3-1.7B` with `PyTorch`, `PEFT/QLoRA` (`SFTTrainer`, 4-bit NF4), and 2,400 synthetic records on a Tesla T4; on 1,200 held-out `messy_ocr`/`modifier` examples, raised strict JSON schema validity and code F1 from 0.0 (raw zero-shot base) to 1.0 while cutting batched p50 latency 3.36× (308.0 ms → 91.68 ms).
- Designed exact-code, lexical, and pgvector retrieval paths for opaque medical billing codes, with an optional reranker interface and explicitly labeled fixture comparisons.

## ATS keywords

`TypeScript`, `React`, `Next.js`, `Python`, `FastAPI`, `PyTorch`, `Hugging Face Transformers`, `PEFT`, `QLoRA`, `TRL`, `PostgreSQL`, `pgvector`, `Docker`, `Redis`, `SSE`, `REST APIs`, `LLM orchestration`, `LangGraph`, `RAG`, `hybrid retrieval`, `OpenTelemetry`, `evaluation`, `pytest`, `CI/CD`, `Vercel`, `Render`, `Neon`, `privacy engineering`, `healthcare data`, `CMS NCCI`, `accessibility`, `responsive UI`.

## Evidence limits

All published accuracy figures are from frozen synthetic/mock fixtures and a Kaggle Tesla T4 evaluation on held-out synthetic layouts (`messy_ocr`, `modifier`). The repository does not claim live-provider performance or real patient-data performance.
