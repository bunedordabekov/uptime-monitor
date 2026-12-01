#!/usr/bin/env bash
# backup.sh — PostgreSQL SQL-дампын жасайды, тексереді және ескілерін өшіреді
source "$(dirname "$0")/common.sh"

KEEP=${BACKUP_KEEP:-7}
mkdir -p backups
FILE="backups/uptime_$(date '+%Y%m%d_%H%M%S').sql.gz"

log "SQL-дамп жасау: $FILE"
docker compose exec -T db pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" \
  --clean --if-exists --no-owner | gzip > "$FILE"

# Тексеру: архив бүтін және кестелер бар
gzip -t "$FILE"
TABLES=$(gzip -dc "$FILE" | grep -c '^CREATE TABLE' || true)
if [[ "$TABLES" -lt 2 ]]; then
  fail "дамп толық емес (CREATE TABLE саны: $TABLES)"; exit 1
fi
ok "дамп дайын: $FILE ($(du -h "$FILE" | cut -f1), кестелер: $TABLES)"

# Ротация: соңғы $KEEP көшірме сақталады
ls -1t backups/uptime_*.sql.gz | tail -n +"$((KEEP + 1))" | xargs -r rm -f
log "сақталған көшірмелер:"
ls -lh backups/
