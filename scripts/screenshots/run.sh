#!/usr/bin/env bash
# Takes the README pictures: the real CXEdit, managing two example switches (example_switch.py) on loopback addresses.
# Run as root, because the switches answer on port 443. Usage: run.sh <output folder>
# PYTHON names a Python that has requirements.txt installed (default python3).
set -euo pipefail
cd "$(dirname "$0")/../.."
out=${1:?output folder}
work=$(mktemp -d)
switches=(192.0.2.10 192.0.2.11) # documentation addresses, RFC 5737
export NO_PROXY=192.0.2.10,192.0.2.11,127.0.0.1 no_proxy=192.0.2.10,192.0.2.11,127.0.0.1
cleanup() {
  kill $(jobs -p) 2>/dev/null || true
  for a in "${switches[@]}"; do ip addr del "$a/32" dev lo 2>/dev/null || true; done
  rm -rf "$work"
}
trap cleanup EXIT
mkdir -p "$out"
openssl req -x509 -newkey rsa:2048 -nodes -days 2 -subj /CN=example-switch -keyout "$work/key.pem" -out "$work/cert.pem" 2>/dev/null
for a in "${switches[@]}"; do
  ip addr add "$a/32" dev lo
  "${PYTHON:-python3}" scripts/screenshots/example_switch.py "$a" "$work/cert.pem" "$work/key.pem" &
done
# The app logs every login address, password included, so its log is never printed. The login itself is made up.
unset REQUESTS_CA_BUNDLE CURL_CA_BUNDLE # they would override SSL_VERIFY=False for the example certificate
SWITCH_USER=example SWITCH_PASSWORD=$(openssl rand -hex 12) SSL_VERIFY=False FLASK_DEBUG=False \
  "${PYTHON:-python3}" app.py > "$work/app.log" 2>&1 &
for _ in {1..40}; do curl -fs http://127.0.0.1:5001/healthz >/dev/null && break; sleep 0.5; done
curl -fs http://127.0.0.1:5001/healthz >/dev/null
node scripts/screenshots/capture.js "$out"
