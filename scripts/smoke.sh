#!/usr/bin/env sh
set -eu

base_url="${1:-http://localhost:8000}"

curl --fail --silent --show-error "$base_url/health"
# A fake header must not become trusted unless the deployment explicitly enables it.
curl --fail --silent --show-error \
  -H 'CF-Connecting-IP: 203.0.113.99' \
  -H 'X-Forwarded-For: 203.0.113.98, 10.0.0.2' \
  -H 'Content-Type: application/json' \
  --data '{"redacted_text":"99214 1 $185.00 Office"}' \
  "$base_url/audits"
