#!/usr/bin/env bash
# Smoke test for a running doc2md REST API.
#
# Walks: health → engines → sync convert → async submit → poll → result.
# Exits non-zero on any failure. Designed for CI post-deploy + local sanity.
#
# Usage:
#   BASE_URL=http://localhost:8000 ./scripts/smoke-test-api.sh path/to/sample.docx
#   API_KEY=secret BASE_URL=https://doc2md.example.com ./scripts/smoke-test-api.sh sample.docx

set -euo pipefail

BASE_URL="${BASE_URL:-http://localhost:8000}"
SAMPLE="${1:-}"
API_KEY="${API_KEY:-}"

auth_header=()
if [[ -n "${API_KEY}" ]]; then
    auth_header=(-H "X-API-Key: ${API_KEY}")
fi

if [[ -z "${SAMPLE}" || ! -f "${SAMPLE}" ]]; then
    echo "usage: $0 <path-to-sample-document>" >&2
    exit 2
fi

step() { printf "\n\033[1;36m==>\033[0m %s\n" "$*"; }
fail() { printf "\033[1;31mFAIL:\033[0m %s\n" "$*" >&2; exit 1; }

step "GET /v1/health"
status=$(curl -sS -o /tmp/d2m.health -w "%{http_code}" "${BASE_URL}/v1/health")
[[ "${status}" == "200" ]] || fail "health returned ${status}"
grep -q '"status":"ok"' /tmp/d2m.health || fail "health body unexpected: $(cat /tmp/d2m.health)"

step "GET /v1/engines"
curl -sSf "${auth_header[@]}" "${BASE_URL}/v1/engines" | grep -q '"engines"' \
    || fail "engines list missing"

step "POST /v1/convert (sync)"
status=$(curl -sS -o /tmp/d2m.sync -w "%{http_code}" \
    "${auth_header[@]}" \
    -F "file=@${SAMPLE}" \
    -F "output_format=md" \
    "${BASE_URL}/v1/convert")
[[ "${status}" == "200" ]] || fail "sync convert returned ${status}: $(cat /tmp/d2m.sync)"
grep -q '"markdown"' /tmp/d2m.sync || fail "sync response missing markdown field"

step "POST /v1/convert/async"
status=$(curl -sS -o /tmp/d2m.async -w "%{http_code}" \
    "${auth_header[@]}" \
    -F "file=@${SAMPLE}" \
    -F "output_format=bundle" \
    "${BASE_URL}/v1/convert/async")
[[ "${status}" == "202" ]] || fail "async submit returned ${status}: $(cat /tmp/d2m.async)"

job_id=$(python3 -c "import json,sys; print(json.load(open('/tmp/d2m.async'))['job_id'])")
[[ -n "${job_id}" ]] || fail "no job_id in async response"
printf "    job_id=%s\n" "${job_id}"

step "Poll /v1/jobs/${job_id} until terminal"
deadline=$(( $(date +%s) + 60 ))
while :; do
    body=$(curl -sSf "${auth_header[@]}" "${BASE_URL}/v1/jobs/${job_id}")
    state=$(python3 -c "import json,sys; print(json.loads('''${body}''')['status'])")
    printf "    status=%s\n" "${state}"
    case "${state}" in
        completed) break ;;
        failed)   fail "job failed: ${body}" ;;
        running|pending) sleep 1 ;;
        *) fail "unknown status: ${state}" ;;
    esac
    [[ $(date +%s) -lt ${deadline} ]] || fail "job did not complete in 60s"
done

step "GET /v1/jobs/${job_id}/result"
status=$(curl -sS -o /tmp/d2m.result -w "%{http_code}" \
    "${auth_header[@]}" \
    "${BASE_URL}/v1/jobs/${job_id}/result")
[[ "${status}" == "200" ]] || fail "result fetch returned ${status}"
[[ -s /tmp/d2m.result ]] || fail "result body is empty"

ctype=$(curl -sSI "${auth_header[@]}" "${BASE_URL}/v1/jobs/${job_id}/result" \
    | awk -F': ' 'tolower($1)=="content-type" {print $2}' | tr -d '\r\n')
case "${ctype}" in
    application/zip*) : ;;
    *) fail "expected application/zip Content-Type for bundle, got '${ctype}'" ;;
esac

printf "\n\033[1;32mOK\033[0m  doc2md API at %s passed all smoke checks.\n" "${BASE_URL}"
