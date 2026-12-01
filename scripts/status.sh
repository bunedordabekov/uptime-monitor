#!/usr/bin/env bash
# status.sh — сервистер күйі, денсаулық, ресурстар және соңғы қателер
source "$(dirname "$0")/common.sh"

echo "===== Контейнерлер ====="
docker compose ps

echo
echo "===== /health ====="
if body=$(curl -sS -w ' (HTTP %{http_code})' "$API_URL/health" 2>&1); then
  echo "$body"
else
  fail "API қолжетімсіз: $body"
fi

echo
echo "===== Ресурстар (docker stats) ====="
docker stats --no-stream --format 'table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.MemPerc}}\t{{.PIDs}}' \
  $(docker compose ps -q)

echo
echo "===== Соңғы 10 минуттағы қателер мен ескертулер ====="
docker compose logs --since 10m --no-color api checker 2>&1 \
  | grep -E 'ERROR|WARNING|DOWN' | tail -n 15 || echo "қате жоқ"
