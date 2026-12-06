# Decisions

Last checked: 2026-12-05.

## Scope and safety

- This product offers billing questions supported by published records, not medical, legal, or financial advice. It must not claim an error or an amount owed.
- No real patient information belongs in source control, logs, traces, evaluations, or stored uploads. Phase 0 has no medical-bill ingestion surface.
- CPT is copyrighted by the AMA. We will retain only short descriptions that appear in the public source records we ingest; no complete CPT catalogue will be distributed. HCPCS Level II and CMS records are public federal materials, subject to their stated notices.

## Platform choices

| Choice | Decision and current free-tier constraint |
| --- | --- |
| Frontend | Vercel Hobby for a personal/non-commercial portfolio deployment. Official docs list 4 CPU-hours, 360 GB-hours memory, 1M function invocations, and 100 deploys/day. The browser talks directly to the API. |
| API | Render Free web service. It spins down after 15 minutes idle, may take about one minute to wake, has an ephemeral filesystem, and has 750 instance-hours/month. Do not persist uploads locally. |
| Database | Neon Free, currently 1 GB Postgres storage per project. Restrict the initial price corpus to selected shoppable codes and preserve raw files outside the database. |
| Local stack | Docker: Postgres 16 + pgvector, Redis 7, FastAPI, and Next.js. Python 3.12 satisfies the required 3.11+ baseline. |
| Data format | CMS requires MRF template layouts (CSV tall, CSV wide, or JSON). Normalization must accommodate all three and 2026 allowed-amount fields. |

## Sources checked

- [Vercel Hobby](https://vercel.com/docs/plans/hobby)
- [Render Free](https://render.com/docs/free)
- [Neon Free plan storage](https://neon.com/blog/neon-free-plan-1-gb-per-project)
- [CMS hospital price transparency](https://www.cms.gov/priorities/key-initiatives/hospital-price-transparency/hospitals)
- [CMS 2026 MRF requirements](https://www.cms.gov/files/document/steps-making-public-standard-charges-mrf-updated-nov2025-508c-0.pdf)
- [CMS NCCI PTP edits](https://www.cms.gov/medicare/coding-billing/national-correct-coding-initiative-ncci-edits/medicare-ncci-procedure-procedure-ptp-edits)

## Deferred decisions

- Confirm the Gemini, Groq, Langfuse, Hugging Face, and Upstash free-tier terms immediately before enabling each service; this Phase 0 scaffold does not activate any of them.
- In Phase 1, record each actual hospital MRF URL, its retrieval date, format, license/notice, and parser observations in `docs/DATA.md` before downloading.

## Retrieval implementation

- Phase 3 uses a 64-dimensional deterministic hash embedding by default, so CI and local use do not download a model or require a GPU. The vector column and retrieval interface are provider-neutral. Before deployment, set `EMBED_PROVIDER=bge` and benchmark `BAAI/bge-small-en-v1.5`; record its local/Render memory measurement here.
- Exact code lookup is always a separate retrieval path. PostgreSQL full-text search, pgvector cosine search, and exact-code results are fused with reciprocal-rank fusion and then lexically reranked. This protects alphanumeric CPT/HCPCS queries that semantic retrieval alone commonly misses.

## Live AI provider privacy and cost

- Provider policies and prices were checked on **2026-12-05**. Live AI is opt-in per audit: the API requires `acknowledged_third_party_processing=true`; otherwise it returns a canned demo audit and never calls a provider.
- Gemini is primary (`GEMINI_MODEL`, default `gemini-2.5-flash`). Google's free-tier pricing page says free-tier content may be used to improve Google products; it must receive only normalized line-item fields (code, modifiers, units, charge, service date), never raw bill text. The reference paid standard rate is $0.30 input / $2.50 output per million text tokens.
- Groq is fallback (`GROQ_MODEL`, default `openai/gpt-oss-20b`). Groq's privacy policy permits use of Personal Information or User Data to improve its services, so it receives the same normalized-only prompt. The selected model is listed in Groq's supported models and its public developer limits include 1,000 requests/day; actual availability remains account-dependent. Reference rate: $0.17 input / $0.36 output per million tokens.
- Metrics record aggregate latency, token counts, and a reference cost based on the provider/model that served the request. These reference costs are informative only: no amount is billed to the user.

Sources: [Gemini pricing](https://ai.google.dev/gemini-api/docs/pricing), [Groq supported models](https://console.groq.com/docs/models), [Groq rate limits](https://console.groq.com/docs/rate-limits), and [Groq privacy policy](https://groq.com/wp-content/uploads/2024/05/Groq-Privacy-Policy_Final_30MAY2024.pdf).

## Deferred deployment work

- Redis-backed cache/session/budget state is deferred to the deploy phase. The current in-memory interface is safe for the single-worker deployment documented in `docs/DEPLOY.md`; adding Redis now would not change the public API and is not required to finish Phase 5.

## Local LoRA benchmark

- Phase 7 uses `Qwen/Qwen3-4B` as an optional local benchmark base model. Its official model card and Qwen3 repository listed the weights as Apache-2.0 when checked on **2026-12-05**. The benchmark uses QLoRA on only generated synthetic extraction pairs; it does not feed the hosted demo, receive real bill text, or upload an adapter. Sources: [Qwen3-4B model card](https://huggingface.co/Qwen/Qwen3-4B) and [Qwen3 repository](https://github.com/QwenLM/Qwen3).

