@echo off
setlocal EnableExtensions
title FINPULSE Microservices ^& Ngrok Launcher
cd /d "%~dp0"
set "SOA_ROOT=%~dp0"
if "%SOA_ROOT:~-1%"=="\" set "SOA_ROOT=%SOA_ROOT:~0,-1%"

:: Ho tro tham so CLI gon nhe trong cung 1 file:
::   start.bat          -> Khoi chay Docker Microservices + Ngrok (mac dinh 1-click)
::   start.bat --no-wait -> Khoi chay khong dung man hinh pause (dung khi kiem thu tu dong)
::   start.bat stop     -> Dung toan bo container & giai phong port, don tien trinh rac
set "NO_WAIT=0"
if /i "%~1"=="--no-wait" set "NO_WAIT=1"
if /i "%~1"=="stop"  goto :mode_stop
if /i "%~1"=="down"  goto :mode_stop
if /i "%~1"=="clean" goto :mode_stop

echo ======================================================================
echo   KHOI CHAY HE THONG FINPULSE MICROSERVICES ^& NGROK TUNNEL
echo ======================================================================
echo.

call :require_docker || exit /b 1
call :ensure_env

:: Kiem tra NGROK_AUTHTOKEN trong Backend\.env
set "HAS_NGROK_TOKEN=0"
powershell -NoProfile -Command "$c = Get-Content 'Backend\.env' -ErrorAction SilentlyContinue; if ($c | Where-Object { $_ -match '^NGROK_AUTHTOKEN=\S+' }) { exit 0 } else { exit 1 }"
if errorlevel 1 goto :ask_ngrok_token
set "HAS_NGROK_TOKEN=1"
goto :clean_host_ports

:ask_ngrok_token
echo [CAU HINH NGROK] Chua co NGROK_AUTHTOKEN trong Backend\.env.
echo Lay ma mien phi tai: https://dashboard.ngrok.com/get-started/your-authtoken
set "USER_NGROK_TOKEN="
set /p "USER_NGROK_TOKEN=Dan NGROK_AUTHTOKEN ^(hoac Enter de chay cuc bo khong dung ngrok^): "
if not defined USER_NGROK_TOKEN (
    echo [INFO] Bo qua ngrok - khoi chay cum container cuc bo.
    echo.
    goto :clean_host_ports
)
powershell -NoProfile -Command "$p = Join-Path (Get-Location) 'Backend\.env'; $t = $env:USER_NGROK_TOKEN.Trim(); $lines = @(Get-Content $p); $found = $false; $out = foreach ($l in $lines) { if ($l -match '^NGROK_AUTHTOKEN=') { 'NGROK_AUTHTOKEN=' + $t; $found = $true } else { $l } }; if (-not $found) { $out += ('NGROK_AUTHTOKEN=' + $t) }; [System.IO.File]::WriteAllLines($p, $out)"
set "HAS_NGROK_TOKEN=1"
echo [OK] Da luu NGROK_AUTHTOKEN vao Backend\.env.
echo.

:clean_host_ports
set "DEV_CONFLICT="
set "FP_PORTS_TMP=%TEMP%\soa_dev_ports_%RANDOM%.txt"
powershell -NoProfile -Command "$ports = @(3000,3001,4040,8000,8001,8002,8003,8004,8005,8007,9090); $conns = Get-NetTCPConnection -LocalPort $ports -State Listen -ErrorAction SilentlyContinue; $items = foreach ($c in $conns) { $pr = Get-Process -Id $c.OwningProcess -ErrorAction SilentlyContinue; if ($pr -and $pr.ProcessName -notmatch 'docker|com\.docker|vpnkit|wslrelay') { $pr.ProcessName + ':' + $c.LocalPort } }; $uniq = $items | Select-Object -Unique; if ($uniq) { [IO.File]::WriteAllText($env:FP_PORTS_TMP, ($uniq -join ', ')) }"
if exist "%FP_PORTS_TMP%" (
    set /p DEV_CONFLICT=<"%FP_PORTS_TMP%"
    del /q "%FP_PORTS_TMP%" >nul 2>&1
)
if not defined DEV_CONFLICT goto :boot_docker
echo [CANH BAO] Cong he thong dang bi chiem ngoai Docker: %DEV_CONFLICT%
set "KILL_DEV_PORTS="
set /p "KILL_DEV_PORTS=Tu dong tat cac tien trinh nay de Docker su dung cong? [Y/n]: "
if /i not "%KILL_DEV_PORTS%"=="n" call :kill_dev_processes
echo.

:boot_docker
echo [1/3] Khoi dong va dong bo MySQL 8.0...
call :cleanup_legacy_mysql_container
pushd "Backend"
docker compose up -d mysql
if errorlevel 1 (
    popd
    echo [LOI] Khong the khoi dong container finpulse-mysql ^(kiem tra cong 8552^).
    pause
    exit /b 1
)
call :sync_mysql_migrations

echo.
if "%HAS_NGROK_TOKEN%"=="1" goto :up_with_tunnel
echo [2/3] Khoi chay cum Docker Containers cuc bo...
docker compose up -d --build --remove-orphans
goto :after_compose_up

:up_with_tunnel
echo [2/3] Khoi chay cum Docker Containers ^(kem ngrok^)...
docker compose --profile tunnel up -d --build --remove-orphans

:after_compose_up
if errorlevel 1 (
    popd
    echo [LOI] Khoi chay Docker Compose that bai. Vui long kiem tra thong bao loi phia tren.
    if not "%NO_WAIT%"=="1" pause
    exit /b 1
)
popd

set "NGROK_PUBLIC_URL="
if not "%HAS_NGROK_TOKEN%"=="1" goto :show_info
set "FP_URL_TMP=%TEMP%\soa_ngrok_url_%RANDOM%.txt"
powershell -NoProfile -Command "$url = ''; for ($i = 0; $i -lt 15; $i++) { try { $r = Invoke-RestMethod -Uri 'http://127.0.0.1:4040/api/tunnels' -TimeoutSec 2 -ErrorAction Stop; $t = $r.tunnels | Where-Object { $_.proto -eq 'https' } | Select-Object -First 1; if (-not $t) { $t = $r.tunnels | Select-Object -First 1 }; if ($t -and $t.public_url) { $url = $t.public_url; break } } catch {}; Start-Sleep -Seconds 1 }; if ($url) { [IO.File]::WriteAllText($env:FP_URL_TMP, $url) }"
if exist "%FP_URL_TMP%" (
    set /p NGROK_PUBLIC_URL=<"%FP_URL_TMP%"
    del /q "%FP_URL_TMP%" >nul 2>&1
)

:show_info
echo.
echo ======================================================================
echo   [3/3] HE THONG FINPULSE MICROSERVICES DA SAN SANG!
echo ======================================================================
if defined NGROK_PUBLIC_URL (
    echo   * Public Internet ^(ngrok^) : %NGROK_PUBLIC_URL%
    echo   * Ngrok Web Inspector     : http://localhost:4040
) else (
    if "%HAS_NGROK_TOKEN%"=="1" (
        echo   * Public Internet ^(ngrok^) : Xem tai http://localhost:4040
    ) else (
        echo   * Public Internet ^(ngrok^) : Tat ^(chay cuc bo^)
    )
)
echo   * Web App ^(Frontend^)      : http://localhost:3000
echo   * API Gateway             : http://localhost:8000
echo   * Mailpit ^(Xem Email OTP^) : http://localhost:8025
echo   * MinIO Console           : http://localhost:9001  ^(minioadmin / miniopassword^)
echo   * Prometheus / Grafana    : http://localhost:9090  ^|  http://localhost:3001
echo   * Dung ^& don he thong     : start.bat stop
echo ======================================================================
echo.
if "%NO_WAIT%"=="1" exit /b 0
start "" "http://localhost:3000"
pause
exit /b 0

:: ====================================================================
:: CHE DO: start.bat stop (hoac start.bat down / start.bat clean)
:: ====================================================================
:mode_stop
echo [INFO] Dang dung toan bo container va don tien trinh dev cua du an...
call :kill_dev_processes
call :cleanup_legacy_mysql_container
pushd "Backend"
docker compose --profile tunnel down --remove-orphans
popd
del /q "%TEMP%\soa_dev_ports_*.txt" "%TEMP%\soa_ngrok_url_*.txt" "%TEMP%\cron_heartbeat" >nul 2>&1
echo [OK] Da dung toan bo he thong, don sach tien trinh rac va giai phong port.
exit /b 0

:: ====================================================================
:: HAM NOI BO DUNG CHUNG
:: ====================================================================
:require_docker
docker info >nul 2>&1
if not errorlevel 1 exit /b 0
echo [LOI] Docker Desktop chua chay! Vui long mo Docker Desktop truoc.
pause
exit /b 1

:ensure_env
if not exist "Backend\.env" (
    copy /y "Backend\.env.example" "Backend\.env" >nul
    exit /b 0
)
powershell -NoProfile -Command "$envPath = 'Backend\.env'; $exPath = 'Backend\.env.example'; $cur = @(Get-Content $envPath); $keys = @{}; foreach ($l in $cur) { if ($l -match '^\s*([A-Za-z_][A-Za-z0-9_]*)=') { $keys[$matches[1]] = $true } }; $added = @(); foreach ($l in (Get-Content $exPath)) { if ($l -match '^\s*([A-Za-z_][A-Za-z0-9_]*)=' -and -not $keys.ContainsKey($matches[1])) { $added += $l } }; if ($added.Count -gt 0) { Add-Content -Path $envPath -Value $added }"
exit /b 0

:cleanup_legacy_mysql_container
:: Neu con container cu dat ten la 'mysql' (truoc khi doi sang 'finpulse-mysql') thuoc compose project nay thi go bo de tranh xung dot cong 8552
powershell -NoProfile -Command "$raw = docker inspect -f '{{json .Config.Labels}}' mysql 2>$null; if ($LASTEXITCODE -eq 0 -and $raw) { try { $lbl = $raw | ConvertFrom-Json; if ($lbl.'com.docker.compose.project' -eq 'backend') { docker stop mysql *>$null; docker rm mysql *>$null } } catch {} }"
exit /b 0

:kill_dev_processes
:: Chi tat cac tien trinh ngoai Docker dang chiem cong cua FINPULSE hoac duoc khoi chay tu thu muc du an SOA_ROOT (khong anh huong du an khac)
powershell -NoProfile -Command "$root = [regex]::Escape($env:SOA_ROOT); $ports = @(3000,3001,4040,8000,8001,8002,8003,8004,8005,8007,9090); $pids = @(Get-NetTCPConnection -LocalPort $ports -State Listen -ErrorAction SilentlyContinue | Select-Object -ExpandProperty OwningProcess -Unique); foreach ($procId in $pids) { if (-not $procId -or $procId -le 4) { continue }; $p = Get-Process -Id $procId -ErrorAction SilentlyContinue; if ($p -and $p.ProcessName -notmatch 'docker|com\.docker|vpnkit|wslrelay') { & taskkill.exe /F /T /PID $procId *>$null } }; Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | Where-Object { $_.Name -in @('python.exe','pythonw.exe','node.exe','ngrok.exe') -and $_.CommandLine -and $_.CommandLine -match $root } | ForEach-Object { & taskkill.exe /F /T /PID $_.ProcessId *>$null }"
exit /b 0

:sync_mysql_migrations
powershell -NoProfile -Command "$rootPass = 'rootpassword'; foreach ($l in (Get-Content '.env' -ErrorAction SilentlyContinue)) { if ($l -match '^MYSQL_ROOT_PASSWORD=(.+)$') { $rootPass = $matches[1].Trim() } }; $cid = 'finpulse-mysql'; docker inspect $cid >$null 2>&1; if ($LASTEXITCODE -ne 0) { $cid = 'mysql' }; for ($i = 0; $i -lt 30; $i++) { $st = docker inspect -f '{{.State.Health.Status}}' $cid 2>$null; if ($st -eq 'healthy') { break }; Start-Sleep -Seconds 2 }; $files = @('scripts\db_grants.sql','auth-service\db\migrations\001_otp_hash.sql','finance-core-service\db\migrations\001_wallet_account_number.sql','finance-core-service\db\migrations\002_recurring_anchor_day.sql','notification-service\db\migrations\001_broadcasts_and_reminder_date.sql'); foreach ($f in $files) { if (Test-Path $f) { Get-Content -Raw -Encoding UTF8 $f | docker exec -i $cid mysql -h 127.0.0.1 -P 8552 -uroot ('-p' + $rootPass) --default-character-set=utf8mb4 2>$null | Out-Null } }"
exit /b 0
