# Deployment

Deploy `apps/api` as a Render web service and `apps/web` separately. Use one API worker (`uvicorn app.main:app --host 0.0.0.0 --port $PORT --workers 1`): the Phase 5 session, daily LLM quota, cache, and metrics are process-local. A multi-worker deployment requires shared Redis/Postgres-backed state, deferred to the deploy phase.

## Required environment

Set `DATABASE_URL`, `CORS_ORIGINS`, `TRUST_PROXY_HEADERS`, and `TRUSTED_PROXY_COUNT`. Live AI is disabled unless provider keys are configured. `GEMINI_API_KEY`, `GEMINI_MODEL`, `GROQ_API_KEY`, `GROQ_MODEL`, and `DAILY_LLM_CALL_CAP` are optional server-side values and must never be exposed to the browser. A live audit also requires the API request field `acknowledged_third_party_processing=true`.

## Client IP on Render

Render places the application behind a proxy. `TRUST_PROXY_HEADERS=false` is the safe default: the app uses the socket peer and ignores spoofable forwarded headers. When explicitly enabled, it accepts a valid `CF-Connecting-IP`; otherwise it removes `TRUSTED_PROXY_COUNT` trusted hops from the right of `X-Forwarded-For`. Render does not formally document `CF-Connecting-IP`; this header behavior was verified empirically on 2026-12-05 and should be rechecked after any ingress change.

Run `scripts/smoke.sh https://your-service.onrender.com` after deployment. It includes a curl request with fake proxy headers to ensure the service accepts the request without relying on client-supplied identity.

## Provider privacy

Provider policies were checked on 2026-12-05. Gemini free-tier content may be used to improve Google products, and Groq's policy permits use of Personal Information or User Data to improve services. Only normalized billing fields are sent after explicit acknowledgement; raw bill text is never sent by the normal live path. The free live demo is unavailable in the EEA, Switzerland, and UK, and is for adults 18+.

