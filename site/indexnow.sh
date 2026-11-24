#!/usr/bin/env bash
# Sends every URL of docs/sitemap.xml to IndexNow (Bing, Yandex, Seznam, Naver; Bing also feeds DuckDuckGo and Yahoo).
# Run it after the site is pushed and GitHub Pages has published it, so the key file is reachable at
# https://kwy404.github.io/kwy404/<key>.txt. No account is needed.
# Usage: bash site/indexnow.sh
set -euo pipefail
cd "$(dirname "$0")"
KEY="$(tr -d '[:space:]' < indexnow.key)"
HOST="kwy404.github.io"
KEY_LOCATION="https://${HOST}/kwy404/${KEY}.txt"
SITEMAP="../docs/sitemap.xml"

if ! curl -fsS -o /dev/null "$KEY_LOCATION"; then
  echo "key file not published yet: $KEY_LOCATION" >&2
  exit 1
fi

BODY="$(python3 - "$SITEMAP" "$HOST" "$KEY" "$KEY_LOCATION" <<'PY'
import json, re, sys
sitemap, host, key, loc = sys.argv[1:5]
urls = re.findall(r'<loc>([^<]+)</loc>', open(sitemap, encoding='utf-8').read())
print(json.dumps({'host': host, 'key': key, 'keyLocation': loc, 'urlList': urls}))
PY
)"

COUNT="$(printf '%s' "$BODY" | python3 -c 'import json,sys; print(len(json.load(sys.stdin)["urlList"]))')"
echo "sending $COUNT URLs to IndexNow"
CODE="$(curl -sS -o /dev/stderr -w '%{http_code}' -X POST 'https://api.indexnow.org/indexnow' \
  -H 'Content-Type: application/json; charset=utf-8' --data-binary "$BODY")"
echo "IndexNow answered HTTP $CODE (200 or 202 means accepted)"
