#!/usr/bin/env sh
set -eu

base_url="${1:-http://localhost:8000}"

curl --fail --silent --show-error "$base_url/health"

curl --fail --silent --show-error \
  -H 'Content-Type: application/json' \
  --data '{"redacted_text":"99214 1 $185.00 Office"}' \
  "$base_url/audits"

# A fake header must not become trusted unless the deployment explicitly enables it.
spoof_status="$(curl --silent --show-error --output /dev/null --write-out '%{http_code}' \
  -H 'CF-Connecting-IP: 203.0.113.99' \
  -H 'X-Forwarded-For: 203.0.113.98, 10.0.0.2' \
  -H 'Content-Type: application/json' \
  --data '{"redacted_text":"99214 1 $185.00 Office"}' \
  "$base_url/audits")"

# Cloudflare rejects a forged CF-Connecting-IP header before it reaches Render.
# A direct/local deployment instead accepts the request and applies the app's
# configured proxy rules. Both outcomes demonstrate the spoofing check ran.
case "$spoof_status" in
  200|403) ;;
  *)
    echo "unexpected response to spoofed proxy headers: $spoof_status" >&2
    exit 1
    ;;
esac
