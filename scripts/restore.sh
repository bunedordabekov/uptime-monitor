#!/usr/bin/env bash
# restore.sh — ДҚ-ны дамптан қалпына келтіреді
# Қолдану: ./scripts/restore.sh [backups/файл.sql.gz]   (файл берілмесе — ең соңғысы)
source "$(dirname "$0")/common.sh"

FILE=${1:-$(ls -1t backups/uptime_*.sql.gz 2>/dev/null | head -n 1 || true)}
if [[ -z "$FILE" || ! -f "$FILE" ]]; then
  fail "дамп файлы табылмады"; exit 1
fi

log "Қалпына келтіруге дейін: targets=$(docker compose exec -T db psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -tAc 'SELECT count(*) FROM targets')"
log "Қалпына келтіру: $FILE"
gzip -dc "$FILE" | docker compose exec -T db psql -q -v ON_ERROR_STOP=1 \
  -U "$POSTGRES_USER" -d "$POSTGRES_DB" >/dev/null

T=$(docker compose exec -T db psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -tAc 'SELECT count(*) FROM targets')
C=$(docker compose exec -T db psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -tAc 'SELECT count(*) FROM checks')
ok "қалпына келтірілді: targets=$T, checks=$C"

if wait_health 30; then
  ok "API жұмыс істейді: $(curl -fsS "$API_URL/health")"
fi
