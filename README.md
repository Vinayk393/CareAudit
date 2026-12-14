<p align="center">
  <img src="docs/assets/hero-banner.png" alt="CareAudit — Privacy-First Medical Bill Evidence" width="100%" />
</p>

**A privacy-conscious medical-billing review tool that turns a redacted itemized bill into evidence-backed questions for a billing office.**

[**Try the Live Demo →**](https://care-audit-nine.vercel.app/audit) · [How it works](https://care-audit-nine.vercel.app/how-it-works) · [Price lookup](https://care-audit-nine.vercel.app/prices) · [About & privacy](https://care-audit-nine.vercel.app/about)

> **Demo Path:** `synthetic demo · local mode · no bill upload` (when the third-party AI acknowledgement is left unchecked, the browser parses and audits the sample bill locally with zero `/api/` requests). CareAudit is a portfolio project—not medical, legal, or financial advice.

- **Pre-LLM Privacy & Confirmation Gate:** Selectable-text PDFs are parsed in memory only, pre-redacted, and require explicit line-item confirmation before server-side rules run.
- **QLoRA Extraction (`Qwen/Qwen3-1.7B`):** Fine-tuned on 2,400 synthetic records (Kaggle T4, `2.48 GiB` VRAM), lifting held-out (`1,200` `messy_ocr` + `modifier` cases) schema validity and code F1 from `0.0` to `1.0` with a `3.36×` batched p50 speedup (`308.0 ms` → `91.68 ms`).
- **Verified Suite:** `71` Python tests passed (`1` skipped) + `138` synthetic evaluation cases + `20` PDF extraction fixtures.

---

## Bill-to-Evidence Walkthrough

<p align="center">
  <img src="docs/assets/care-audit-demo.gif" alt="CareAudit desktop walkthrough: synthetic bill to confirmed line items to highlighted finding and question-letter draft" width="100%" />
</p>
<p align="center"><em>Synthetic bill → editable line-item confirmation → NCCI / unit-limit findings with CMS citations → billing-office question letter.</em></p>

1. Open the [live audit demo](https://care-audit-nine.vercel.app/audit) and choose **Clinic & lab** under “Try a sample bill.”
2. Leave the third-party AI acknowledgement unchecked for the local, no-network demo path.
3. Review the six extracted lines and select **Confirm lines and run audit** to inspect duplicate visit, E&M context, NCCI overlap (`80053` + `80048`), and unit-limit (`36415 × 3`) questions.

---

## QLoRA Fine-Tuning Benchmark (Kaggle Tesla T4)

<p align="center">
  <img src="docs/assets/qlora-chart.png" alt="CareAudit QLoRA benchmark chart" width="100%" />
</p>

> **Benchmark Caveat:** The zero-shot base run used a raw completion prompt (`prompt + "\n\nJSON:\n"`) without chat formatting or few-shot examples, so the untuned model spent its 160-token budget on prose/`<think>` text. Hosted-provider API comparisons remain pending. Full outputs: [base_benchmark.json](eval/results/base_benchmark.json) · [lora_benchmark.json](eval/results/lora_benchmark.json).

<details>
<summary>Full QLoRA table &amp; design trade-offs</summary>

| Model | Schema Validity | Code F1 | Exact-Code Acc | p50 Latency | p95 Latency |
| --- | :---: | :---: | :---: | :---: | :---: |
| `Qwen/Qwen3-1.7B` (zero-shot raw prompt) | `0.0%` | `0.0` | `0.0%` | `308.0 ms/item` | `309.86 ms/item` |
| `Qwen/Qwen3-1.7B` + QLoRA adapter | `100.0%` | `1.0` | `100.0%` | `91.68 ms/item` | `96.02 ms/item` |

- Deterministic NCCI and unit checks run after editable extraction confirmation; they cannot recover fields left incorrect by the user.
- Exact-code and lexical paths complement `pgvector` similarity for opaque five-digit CPT/HCPCS identifiers.
- PDF extraction handles selectable text only; image-only/scanned PDFs return an explicit error rather than unverified OCR.

</details>

---

## Architecture & Run Locally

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

```bash
cp .env.example .env
docker compose up --build
```

Open `http://localhost:3000`; API health is at `http://localhost:8000/health`. Run `make test`, `make eval-mock`, or `docker compose run --rm web npm run build`. See [docs/DATA.md](docs/DATA.md), [docs/DEPLOY.md](docs/DEPLOY.md), and [docs/RESUME_PORTFOLIO_PACK.md](docs/RESUME_PORTFOLIO_PACK.md).
