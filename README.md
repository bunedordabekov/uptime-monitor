# Uptime Monitor — сервистердің қолжетімділігін бақылау жүйесі

СӨЖ №15, «DevOps қолданбалы аспектілері», **30-нұсқа**.

HTTP-ресурстарды мерзімді түрде пингтеп, жауап кодтары мен кідірістерді (latency) PostgreSQL-де
сақтайтын сервис. REST API арқылы ресурстарды қосуға, тексеру тарихын және қолжетімділік
статистикасын (uptime %) көруге болады.

## Архитектура

```mermaid
flowchart LR
    U[Пайдаланушы / curl] -->|HTTP :8000<br/>127.0.0.1| API
    subgraph frontend [frontend желісі]
        API[api<br/>Flask + gunicorn<br/>uid 10001]
        CH[checker<br/>python -m app.checker<br/>uid 10001]
    end
    subgraph backend [backend желісі — internal]
        DB[(db<br/>PostgreSQL 16.4)]
    end
    API -->|SQL| DB
    CH -->|SQL| DB
    CH -->|HTTP GET әр 30 с| EXT[Сыртқы сайттар]
    DB --- V[(pgdata томы)]
    B[backup.sh] -->|pg_dump| DB
    B --> F[backups/*.sql.gz]
```

| Сервис | Образ | Рөлі |
|---|---|---|
| `db` | `postgres:16.4-alpine` | Деректер қоры, `pgdata` атаулы томы, тек `backend` ішкі желісінде |
| `api` | `uptime-api:1.0.0` | REST API, `/health` эндпоинті, тек `127.0.0.1:8000`-да жарияланады |
| `checker` | `uptime-api:1.0.0` | Фондық сервис: ресурстарды `CHECK_INTERVAL` сайын тексереді |

## API

| Әдіс | Жол | Сипаттама |
|---|---|---|
| GET | `/health` | Сервис пен ДҚ күйі (200 / 503) |
| GET | `/targets` | Бақыланатын ресурстар тізімі |
| POST | `/targets` | Ресурс қосу: `{"name": "...", "url": "https://..."}` |
| GET / DELETE | `/targets/{id}` | Ресурсты алу / өшіру |
| POST | `/targets/{id}/check` | Дереу тексеру |
| GET | `/targets/{id}/checks?limit=20` | Тексеру тарихы |
| GET | `/stats` | Әр ресурс бойынша uptime % және орташа кідіріс |

## Іске қосу

```bash
cp .env.example .env          # құпия сөзді өзгертіңіз
./scripts/deploy.sh           # жинау + іске қосу + /health тексеру
./scripts/status.sh           # күй, ресурстар, соңғы қателер
```

Мысал:

```bash
curl -X POST http://127.0.0.1:8000/targets -H 'Content-Type: application/json' \
     -d '{"name":"GitHub","url":"https://github.com"}'
curl http://127.0.0.1:8000/stats
```

## Резервтік көшіру және қалпына келтіру

```bash
./scripts/backup.sh                          # backups/uptime_YYYYMMDD_HHMMSS.sql.gz, соңғы 7 сақталады
./scripts/restore.sh                         # ең соңғы дамптан
./scripts/restore.sh backups/uptime_X.sql.gz # нақты файлдан
```

Регламент: дамп күн сайын жасалады (мысалы, cron: `0 2 * * * /opt/uptime/scripts/backup.sh`),
айына бір рет тесттік қалпына келтіру орындалады.

## CI/CD (GitHub Actions)

`main` және `feature/**` тармақтарына push пен `main`-ге pull request кезінде:

1. **lint** — `flake8`;
2. **test** — `pytest` (PostgreSQL сервис-контейнерімен);
3. **build** — `docker build`, `docker compose up`, `/health` және API smoke-тест, non-root тексеру.

## Қауіпсіздік

- `.env` `.gitignore` арқылы репозиторийден жасырылған, үлгі — `.env.example`;
- контейнерлер `appuser` (uid 10001) атынан, `read_only`, `cap_drop: ALL`, `no-new-privileges`;
- ДҚ тек `internal` желіде, сыртқа порт ашылмаған; API тек `127.0.0.1`-де;
- образ нұсқалары бекітілген (`python:3.12.7-slim`, `postgres:16.4-alpine`), көп кезеңді жинау;
- жад шектеулері: db 256 МБ, api 256 МБ, checker 128 МБ.

## Тармақталу

- `main` — тұрақты нұсқа;
- `feature/*` — жаңа мүмкіндіктер, `main`-ге pull request арқылы біріктіріледі.
