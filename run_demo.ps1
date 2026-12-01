# run_demo.ps1 — СӨЖ №15 демонстрациясы: барлық кезеңді ретімен орындайды.
# Іске қосу:  powershell -ExecutionPolicy Bypass -File .\run_demo.ps1
# Әр кезеңнен кейін скрипт тоқтайды: скриншот жасап, Enter басыңыз.

$ErrorActionPreference = 'Continue'
Set-Location $PSScriptRoot
try { [Console]::OutputEncoding = [System.Text.Encoding]::UTF8 } catch {}

$Api = 'http://127.0.0.1:8000'
$Bash = @(
    "$env:ProgramFiles\Git\bin\bash.exe",
    "${env:ProgramFiles(x86)}\Git\bin\bash.exe",
    "$env:LOCALAPPDATA\Programs\Git\bin\bash.exe"
) | Where-Object { $_ -and (Test-Path $_) } | Select-Object -First 1

if (-not $Bash) {
    Write-Host "Git Bash табылмады. Git for Windows орнатыңыз: https://git-scm.com/download/win" -ForegroundColor Red
    exit 1
}

function Step([string]$n, [string]$title) {
    Clear-Host
    Write-Host ("=" * 70) -ForegroundColor Cyan
    Write-Host " $n. $title" -ForegroundColor Cyan
    Write-Host ("=" * 70) -ForegroundColor Cyan
}
function Cmd([string]$text) { Write-Host "`nPS> $text" -ForegroundColor Green }
function Shot([string]$n) {
    Write-Host ""
    Write-Host ">>> СКРИН $n — сделайте скриншот и нажмите Enter" -ForegroundColor Yellow
    [void](Read-Host)
}
function Health { curl.exe -s -w "  (HTTP %{http_code})" "$Api/health"; Write-Host "" }
function Post-Target([string]$name, [string]$url) {
    $body = @{ name = $name; url = $url } | ConvertTo-Json -Compress
    try {
        $r = Invoke-RestMethod -Method Post -Uri "$Api/targets" -ContentType 'application/json' -Body $body
        Write-Host ("  201 Created  id={0}  {1}  {2}" -f $r.id, $r.name, $r.url)
    } catch {
        $code = [int]$_.Exception.Response.StatusCode
        Write-Host ("  {0} Error  {1} -> {2}" -f $code, $url, $_.ErrorDetails.Message) -ForegroundColor Red
    }
}

# ---------- 0. .env дайындау ----------
if (-not (Test-Path .env)) {
    $pass = -join ((48..57) + (65..90) + (97..122) | Get-Random -Count 20 | ForEach-Object { [char]$_ })
    (Get-Content .env.example -Raw) -replace 'change_me_please', $pass |
        Set-Content -NoNewline -Encoding Ascii .env
    Write-Host ".env создан из .env.example (сгенерирован случайный пароль БД)"
}

# ---------- 1 ----------
Step 1 "Жоба құрылымы"
Cmd "Get-ChildItem -Recurse -File (жоба файлдары)"
Get-ChildItem -Recurse -File -Force |
    Where-Object { $_.FullName -notmatch '\\(\.git|__pycache__|backups|\.pytest_cache)\\' -and $_.Name -ne '.env' } |
    ForEach-Object { $_.FullName.Substring($PSScriptRoot.Length + 1) } | Sort-Object
Shot 1

# ---------- 2 ----------
Step 2 "Linting (flake8) және автотесттер (pytest) — контейнер ішінде"
Cmd "docker run --rm -v `${PWD}:/src -w /src python:3.12.7-slim sh -c 'pip install ... && flake8 app tests && pytest -v'"
docker run --rm -v "${PWD}:/src" -w /src python:3.12.7-slim sh -c "pip install -q --root-user-action=ignore -r requirements.txt -r requirements-dev.txt && flake8 app tests && echo 'flake8: OK, 0 errors' && python -m pytest -v -p no:cacheprovider"
Shot 2

# ---------- 3 ----------
Step 3 "Орналастыру: scripts/deploy.sh"
Cmd "bash scripts/deploy.sh"
& $Bash scripts/deploy.sh
Shot 3

# ---------- 4 ----------
Step 4 "Контейнерлер мен образ"
Cmd "docker compose ps"
docker compose ps
Cmd "docker images uptime-api"
docker images uptime-api
Cmd "docker volume ls / docker network ls (uptime)"
docker volume ls --filter name=uptime
docker network ls --filter name=uptime
Shot 4

# ---------- 5 ----------
Step 5 "REST API: ресурстарды қосу және дереу тексеру"
Cmd "POST /targets (4 ресурс + 1 қате енгізу)"
Post-Target "GitHub"     "https://github.com"
Post-Target "Example"    "https://example.com"
Post-Target "Satbayev"   "https://satbayev.university"
Post-Target "Broken"     "http://nonexistent-host.invalid"
Post-Target "BadInput"   "ftp://wrong.scheme"
Cmd "POST /targets/{id}/check"
foreach ($t in (Invoke-RestMethod "$Api/targets")) {
    $c = Invoke-RestMethod -Method Post "$Api/targets/$($t.id)/check"
    Write-Host ("  {0,-10} is_up={1,-5} code={2,-4} latency={3} ms error={4}" -f $t.name, $c.is_up, $c.status_code, $c.latency_ms, $c.error)
}
Shot 5

# ---------- 6 ----------
Step 6 "Мониторинг: checker логтары"
Write-Host "checker циклін күтеміз (35 с)..."
Start-Sleep -Seconds 35
Cmd "docker compose logs --tail 15 checker"
docker compose logs --tail 15 --no-color checker
Cmd "docker compose logs checker | Select-String 'DOWN|ERROR'   (логтарды сүзу)"
docker compose logs --no-color checker | Select-String 'DOWN|ERROR' | Select-Object -Last 5
Shot 6

# ---------- 7 ----------
Step 7 "Статистика (/stats) және ресурстар (docker stats)"
Cmd "Invoke-RestMethod $Api/stats"
Invoke-RestMethod "$Api/stats" | Format-Table id, name, url, checks, uptime_percent, avg_latency_ms -AutoSize
Cmd "docker stats --no-stream"
docker stats --no-stream --format "table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.MemPerc}}\t{{.PIDs}}"
Shot 7

# ---------- 8 ----------
Step 8 "Күйді тексеру: scripts/status.sh"
Cmd "bash scripts/status.sh"
& $Bash scripts/status.sh
Shot 8

# ---------- 9 ----------
Step 9 "Апатты модельдеу: db сервисін тоқтату"
Cmd "docker compose stop db"
docker compose stop db
Start-Sleep -Seconds 3
Cmd "curl /health"
Health
Cmd "docker compose ps -a"
docker compose ps -a
Cmd "docker compose logs api | Select-String 'health check failed'"
docker compose logs --no-color api | Select-String 'health check failed' | Select-Object -Last 3
Shot 9

# ---------- 10 ----------
Step 10 "Қалпына келу: db сервисін іске қосу"
Cmd "docker compose start db"
docker compose start db
Write-Host "ДҚ көтерілуін күтеміз..."
for ($i = 0; $i -lt 30; $i++) {
    $code = curl.exe -s -o NUL -w "%{http_code}" "$Api/health"
    if ($code -eq '200') { break }
    Start-Sleep -Seconds 1
}
Cmd "curl /health"
Health
Cmd "docker compose ps -a"
docker compose ps -a
Shot 10

# ---------- 11 ----------
Step 11 "Резервтік көшіру: scripts/backup.sh"
Cmd "bash scripts/backup.sh"
& $Bash scripts/backup.sh
Shot 11

# ---------- 12 ----------
Step 12 "Қалпына келтіру тесті: деректерді өшіріп, дамптан қайтару"
Cmd "GET /targets (өшіруге дейін)"
Invoke-RestMethod "$Api/targets" | Format-Table -AutoSize
Cmd "DELETE /targets/1, DELETE /targets/2  (апатты модельдеу)"
Invoke-RestMethod -Method Delete "$Api/targets/1" | Out-Null
Invoke-RestMethod -Method Delete "$Api/targets/2" | Out-Null
Invoke-RestMethod "$Api/targets" | Format-Table -AutoSize
Cmd "bash scripts/restore.sh"
& $Bash scripts/restore.sh
Cmd "GET /targets (қалпына келтіргеннен кейін)"
Invoke-RestMethod "$Api/targets" | Format-Table -AutoSize
Shot 12

# ---------- 13 ----------
Step 13 "Қауіпсіздік аудиті: non-root, read-only, порттар, желілер"
Cmd "docker compose exec api id"
docker compose exec -T api id
Cmd "docker compose exec api touch /app/hack.txt"
docker compose exec -T api touch /app/hack.txt
Cmd "docker inspect (User, ReadOnly, CapDrop, Memory)"
docker inspect -f "{{.Name}}  user={{.Config.User}}  read_only={{.HostConfig.ReadonlyRootfs}}  cap_drop={{.HostConfig.CapDrop}}  mem={{.HostConfig.Memory}}" (docker compose ps -q)
Cmd "docker compose ps --format (порттар)"
docker compose ps --format "table {{.Name}}\t{{.Ports}}"
Cmd "netstat -ano | findstr LISTENING | findstr :8000 :5432"
netstat -ano | Select-String 'LISTENING' | Select-String ':8000 |:5432 '
Cmd "docker network inspect uptime_backend (internal?)"
docker network inspect uptime_backend -f "backend internal = {{.Internal}}"
Shot 13

Clear-Host
Write-Host "Демонстрация аяқталды. Стек жұмыс істеп тұр: $Api" -ForegroundColor Green
Write-Host "Тоқтату: docker compose down     (деректерімен бірге өшіру: docker compose down -v)"
