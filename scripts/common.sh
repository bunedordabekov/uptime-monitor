#!/usr/bin/env bash
# Барлық скрипттерге ортақ функциялар
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

if [[ ! -f .env ]]; then
  echo "[ERROR] .env табылмады. Алдымен: cp .env.example .env" >&2
  exit 1
fi
# .env-ті жүктеу (Windows CRLF жол соңдарын тазалап)
set -a
# shellcheck disable=SC1090
source <(tr -d '\r' < .env | grep -Ev '^\s*(#|$)')
set +a

API_URL="http://127.0.0.1:${API_PORT:-8000}"

log()  { printf '[%s] %s\n' "$(date '+%H:%M:%S')" "$*"; }
ok()   { printf '[%s] \033[32mOK\033[0m %s\n' "$(date '+%H:%M:%S')" "$*"; }
fail() { printf '[%s] \033[31mFAIL\033[0m %s\n' "$(date '+%H:%M:%S')" "$*" >&2; }

wait_health() {   # wait_health <секунд>
  local timeout=${1:-60}
  for ((i = 1; i <= timeout; i++)); do
    if curl -fsS "$API_URL/health" >/dev/null 2>&1; then
      return 0
    fi
    sleep 1
  done
  return 1
}
