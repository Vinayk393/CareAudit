# CareAudit — verified resume and portfolio pack

## Verified project facts

- Built a full-stack medical-billing question tool with a Next.js 14 frontend and a FastAPI/Python backend, deployed to Vercel and Render.
- Implemented deterministic duplicate-charge, E&M-context, NCCI panel-overlap, unit-limit, price-comparison, and code-quality checks with source citations.
- Current repository test suite: **51 passing tests** (`make test`).
- Frozen mock evaluation: **120 synthetic cases**, including **30 clean bills**, across **6 layouts**; no patient data or provider calls are used.
- Mock-evaluation metrics: **100% extraction field F1**, **100% strict schema validity**, **0.0% clean-bill false-positive rate**, and **100% citation fixture resolution/match rate**.
- Retrieval benchmark: hybrid exact-code retrieval has **MRR 1.0** and **Recall@1 1.0**; vector-only baseline has **MRR 0.833** and **Recall@1 0.75**.
- Includes a reproducible **3,600-record synthetic** QLoRA extraction-data generator (seed `20261205`) for a local Qwen3-4B PEFT adapter. The saved LoRA benchmark is explicitly **not run**; no model-quality figures are claimed.

## Resume bullets

- Built and deployed CareAudit, a full-stack Next.js/FastAPI patient-billing portal that converts redacted itemized bills into citation-backed questions using deterministic duplicate, price, CMS NCCI, and unit-limit checks.
- Designed a privacy-first audit workflow with editable extraction review, PII-aware provider opt-in, SSE progress streaming, and structured logging/metrics that exclude raw bill text.
- Developed a 120-case frozen synthetic evaluation suite spanning six document layouts; achieved 100% schema validity and extraction field F1 with a 0.0% clean-bill false-positive rate in the mock benchmark.
- Improved opaque medical-code retrieval by combining exact-code/hybrid retrieval, reaching Recall@1 of 1.0 versus 0.75 for a vector-only baseline.

## ATS keywords

`TypeScript`, `React`, `Next.js`, `Python`, `FastAPI`, `PostgreSQL`, `Docker`, `Redis`, `SSE`, `REST APIs`, `LLM orchestration`, `LangGraph`, `RAG`, `hybrid retrieval`, `evaluation`, `pytest`, `CI/CD`, `Vercel`, `Render`, `Neon`, `privacy engineering`, `healthcare data`, `CMS NCCI`, `accessibility`, `responsive UI`.

## Evidence limits

All published accuracy figures are from frozen synthetic/mock fixtures. The repository does not claim live-provider performance, real patient-data performance, or a completed GPU LoRA benchmark.
