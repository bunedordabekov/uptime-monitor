#!/usr/bin/env bash
# deploy.sh — жүйені жинап, іске қосып, денсаулығын тексереді
source "$(dirname "$0")/common.sh"

log "1/4 docker-compose.yml конфигурациясын тексеру"
docker compose config --quiet
ok "конфигурация дұрыс"

log "2/4 образды жинау"
docker compose build

log "3/4 сервистерді іске қосу (db -> api, checker)"
docker compose up -d --remove-orphans

log "4/4 /health тексеру (60 с дейін күтеміз)"
if wait_health 60; then
  ok "API жұмыс істейді: $(curl -fsS "$API_URL/health")"
else
  fail "API 60 секундта жауап бермеді. Логтар:"
  docker compose logs --tail 30 api
  exit 1
fi

docker compose ps
ok "Орналастыру аяқталды: $API_URL"
