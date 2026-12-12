@echo off
setlocal EnableExtensions
title FINPULSE Microservices ^& Ngrok Launcher
cd /d "%~dp0"
set "SOA_ROOT=%~dp0"
if "%SOA_ROOT:~-1%"=="\" set "SOA_ROOT=%SOA_ROOT:~0,-1%"

:: Ho tro tham so CLI gon nhe trong cung 1 file:
::   start.bat dev      -> Che do DEV Hot-Reload (sua React/Python tu cap nhat tuc thi, KHONG build lai!)
::   start.bat          -> Menu chon che do (DEV Hot-Reload / Fast Start / Build / Ngrok / Stop)
::   start.bat build    -> Ep build lai Docker image khi doi Dockerfile/requirements.txt
::   start.bat stop     -> Dung toan bo container & giai phong port, don tien trinh rac
set "NO_WAIT=0"
set "FORCE_BUILD=0"
set "DEV_MODE=0"
:parse_args
if "%~1"=="" goto :args_done
if /i "%~1"=="--no-wait"   (set "NO_WAIT=1"     & shift & goto :parse_args)
if /i "%~1"=="dev"         (set "DEV_MODE=1"    & shift & goto :parse_args)
if /i "%~1"=="--dev"       (set "DEV_MODE=1"    & shift & goto :parse_args)
if /i "%~1"=="build"       (set "FORCE_BUILD=1" & shift & goto :parse_args)
if /i "%~1"=="--build"     (set "FORCE_BUILD=1" & shift & goto :parse_args)
if /i "%~1"=="stop"        goto :mode_stop
if /i "%~1"=="down"        goto :mode_stop
if /i "%~1"=="clean"       goto :mode_stop
shift
goto :parse_args
:args_done

echo ======================================================================
echo   KHOI CHAY HE THONG FINPULSE MICROSERVICES ^& NGROK TUNNEL
echo ======================================================================
echo.

call :require_docker || exit /b 1
call :ensure_env

set "USE_LOCAL_NGROK=0"
if "%NO_WAIT%"=="1" goto :clean_host_ports
if "%DEV_MODE%"=="1" goto :clean_host_ports
if "%FORCE_BUILD%"=="1" goto :clean_host_ports

echo Chon che do khoi chay:
echo   1. DEV Hot-Reload ^(Khuyen dung khi code: sua React/Python tu reload tuc thi, KHONG build lai!^)
echo   2. Khoi dong nhanh tu Cache ^(Khong build lai^)
echo   3. Build lai Docker Images + Khoi dong localhost
echo   4. Build + Khoi dong kem NGROK ^(Demo Internet^)
echo   5. Dung toan bo he thong
echo.
set "MENU_CHOICE="
set /p "MENU_CHOICE=Nhap lua chon [1-5] (mac dinh 1 - DEV Hot-Reload): "
if "%MENU_CHOICE%"=="" set "MENU_CHOICE=1"
if "%MENU_CHOICE%"=="5" goto :mode_stop
if "%MENU_CHOICE%"=="1" set "DEV_MODE=1"
if "%MENU_CHOICE%"=="3" set "FORCE_BUILD=1"
if "%MENU_CHOICE%"=="4" (
    set "USE_LOCAL_NGROK=1"
    set "FORCE_BUILD=1"
)
echo.

:clean_host_ports
set "DEV_CONFLICT="
set "FP_PORTS_TMP=%TEMP%\soa_dev_ports_%RANDOM%.txt"
powershell -NoProfile -Command "$ports = @(3000,3001,4040,8000,8001,8002,8003,8004,8005,8007,8008,8025,8080,8552,9000,9001,9090,9101,9102,9103,9104,9105,1025); $conns = Get-NetTCPConnection -LocalPort $ports -State Listen -ErrorAction SilentlyContinue; $items = foreach ($c in $conns) { $pr = Get-Process -Id $c.OwningProcess -ErrorAction SilentlyContinue; if ($pr -and $pr.ProcessName -notmatch 'docker|com\.docker|vpnkit|wslrelay') { $pr.ProcessName + ':' + $c.LocalPort } }; $uniq = $items | Select-Object -Unique; if ($uniq) { [IO.File]::WriteAllText($env:FP_PORTS_TMP, ($uniq -join ', ')) }"
if exist "%FP_PORTS_TMP%" (
    set /p DEV_CONFLICT=<"%FP_PORTS_TMP%"
    del /q "%FP_PORTS_TMP%" >nul 2>&1
)
if not defined DEV_CONFLICT goto :boot_docker
echo [CANH BAO] Cong he thong dang bi chiem ngoai Docker: %DEV_CONFLICT%
if "%NO_WAIT%"=="1" (
    call :kill_dev_processes
    goto :boot_docker
)
set "KILL_DEV_PORTS="
set /p "KILL_DEV_PORTS=Tu dong tat cac tien trinh nay de Docker su dung cong? [Y/n]: "
if /i not "%KILL_DEV_PORTS%"=="n" call :kill_dev_processes
echo.

:boot_docker
call :cleanup_legacy_mysql_container

:: Tu dong phat hien xem cac image microservice da co san chua de khoi dong nhanh (~15s)
set "BUILD_FLAG="
if "%FORCE_BUILD%"=="1" set "BUILD_FLAG=--build"
if not defined BUILD_FLAG (
    if "%DEV_MODE%"=="1" (
        powershell -NoProfile -Command "$req = @('backend-auth-service:latest','backend-finance-core-service:latest','backend-category-service:latest','backend-analytics-service:latest','backend-attachment-service:latest','backend-notification-service:latest','backend-integration-service:latest','backend-cron-worker:latest','backend-api-gateway:latest'); foreach ($img in $req) { docker image inspect $img *>$null; if ($LASTEXITCODE -ne 0) { exit 1 } }; exit 0"
    ) else (
        powershell -NoProfile -Command "$req = @('backend-auth-service:latest','backend-finance-core-service:latest','backend-category-service:latest','backend-analytics-service:latest','backend-attachment-service:latest','backend-notification-service:latest','backend-integration-service:latest','backend-cron-worker:latest','backend-api-gateway:latest','backend-frontend:latest'); foreach ($img in $req) { docker image inspect $img *>$null; if ($LASTEXITCODE -ne 0) { exit 1 } }; exit 0"
    )
    if errorlevel 1 set "BUILD_FLAG=--build"
)

set "COMPOSE_FILES=-f docker-compose.yml"
if "%DEV_MODE%"=="1" set "COMPOSE_FILES=-f docker-compose.yml -f docker-compose.dev.yml"

set "PROFILE_FLAG="
set "NGROK_MODE=NONE"
if "%USE_LOCAL_NGROK%"=="1" (
    where ngrok >nul 2>&1
    if not errorlevel 1 (
        set "NGROK_MODE=LOCAL"
        echo [INFO] Se mo ngrok http 3000 sau khi khoi dong Docker...
    ) else (
        powershell -NoProfile -Command "$c = Get-Content 'Backend\.env' -ErrorAction SilentlyContinue; if ($c | Where-Object { $_ -match '^NGROK_AUTHTOKEN=\S+' }) { exit 0 } else { exit 1 }"
        if not errorlevel 1 (
            set "NGROK_MODE=DOCKER"
            set "PROFILE_FLAG=--profile tunnel"
            echo [INFO] Khong tim thay ngrok CLI local - su dung container finpulse-ngrok...
        ) else (
            echo [CANH BAO] Chua cai ngrok CLI tren may local va chua co NGROK_AUTHTOKEN trong Backend\.env. Chi khoi dong localhost.
        )
    )
)

pushd "Backend"
echo [1/2] Khoi dong MySQL 8.0 va kiem tra an toan du lieu InnoDB...
docker compose up -d mysql
if errorlevel 1 (
    popd
    echo [LOI] Khong the khoi dong container finpulse-mysql ^(kiem tra cong 8552^).
    if not "%NO_WAIT%"=="1" pause
    exit /b 1
)

:: Cho MySQL healthy; neu phat hien volume bi hong redo log (MY-012960 do tat may dot ngot luc init) thi tu phuc hoi
call :wait_or_heal_mysql
if errorlevel 1 (
    popd
    echo [LOI] Container finpulse-mysql khong vuot qua duoc healthcheck. Xem chi tiet: docker logs finpulse-mysql
    if not "%NO_WAIT%"=="1" pause
    exit /b 1
)

echo.
if "%DEV_MODE%"=="1" (
    echo [2/2] Dang bat che do DEV HOT-RELOAD ^(Vite HMR + Uvicorn --reload, sua code tu cap nhat ngay!^)...
) else (
    if defined BUILD_FLAG (
        echo [2/2] Dang build va khoi chay cum Docker Containers...
    ) else (
        echo [2/2] Khoi chay nhanh cum Docker Containers tu cache san co...
    )
)
docker compose %COMPOSE_FILES% %PROFILE_FLAG% up -d %BUILD_FLAG% --remove-orphans
if errorlevel 1 (
    popd
    echo [LOI] Khoi chay Docker Compose that bai. Vui long kiem tra thong bao loi phia tren.
    if not "%NO_WAIT%"=="1" pause
    exit /b 1
)
popd

:: Doi Web App Frontend (:3000) mo cong xong truoc khi tu dong bat trinh duyet (tranh ERR_EMPTY_RESPONSE lan dau npm install)
powershell -NoProfile -Command "for ($i = 0; $i -lt 45; $i++) { try { $r = Invoke-WebRequest -Uri 'http://127.0.0.1:3000' -UseBasicParsing -TimeoutSec 2 -ErrorAction Stop; if ($r.StatusCode -ge 200) { break } } catch {}; if ($i -eq 2) { Write-Host '  ... dang doi Frontend Vite khoi dong cong 3000...' }; Start-Sleep -Seconds 1 }"

set "NGROK_PUBLIC_URL="
if "%NGROK_MODE%"=="NONE" goto :show_info

if "%NGROK_MODE%"=="LOCAL" (
    powershell -NoProfile -Command "try { $r = Invoke-RestMethod -Uri 'http://127.0.0.1:4040/api/tunnels' -TimeoutSec 1 -ErrorAction Stop; if ($r.tunnels.Count -gt 0) { exit 0 } } catch {}; exit 1"
    if errorlevel 1 (
        echo [3/3] Dang khoi dong Ngrok Tunnel ^(cong 3000^)...
        start "FINPULSE Ngrok Tunnel" /min ngrok http 3000
    ) else (
        echo [3/3] Ngrok Tunnel dang chay san tren cong 4040...
    )
)

set "FP_URL_TMP=%TEMP%\soa_ngrok_url_%RANDOM%.txt"
powershell -NoProfile -Command "$url = ''; for ($i = 0; $i -lt 15; $i++) { try { $r = Invoke-RestMethod -Uri 'http://127.0.0.1:4040/api/tunnels' -TimeoutSec 2 -ErrorAction Stop; $t = $r.tunnels | Where-Object { $_.proto -eq 'https' } | Select-Object -First 1; if (-not $t) { $t = $r.tunnels | Select-Object -First 1 }; if ($t -and $t.public_url) { $url = $t.public_url; break } } catch {}; Start-Sleep -Seconds 1 }; if ($url) { [IO.File]::WriteAllText($env:FP_URL_TMP, $url) }"
if exist "%FP_URL_TMP%" (
    set /p NGROK_PUBLIC_URL=<"%FP_URL_TMP%"
    del /q "%FP_URL_TMP%" >nul 2>&1
)

:show_info
echo.
echo ======================================================================
echo   HE THONG FINPULSE MICROSERVICES DA SAN SANG!
echo ======================================================================
if defined NGROK_PUBLIC_URL (
    echo   * Public Internet ^(ngrok^) : %NGROK_PUBLIC_URL%
    echo   * Ngrok Web Inspector     : http://localhost:4040
) else (
    if not "%NGROK_MODE%"=="NONE" (
        echo   * Public Internet ^(ngrok^) : Xem tai http://localhost:4040
    ) else (
        echo   * Public Internet ^(ngrok^) : Tat ^(chay cuc bo^)
    )
)
if "%DEV_MODE%"=="1" (
    echo   * Che do dang chay        : DEV HOT-RELOAD ^(Sua Frontend/Backend tu cap nhat ngay, khong can chay lai start.bat!^)
)
echo   * Web App ^(Frontend^)      : http://localhost:3000
echo   * API Gateway             : http://localhost:8000
echo   * Mock Providers ^(5 App^)  : http://localhost:9101 ^(EVN^) ^| :9102 ^(SAWACO^) ^| :9103 ^(FPT^) ^| :9104 ^(Bank/Vi^) ^| :9105 ^(TDTU^)
echo   * Mailpit ^(Xem Email OTP^) : http://localhost:8025
echo   * MinIO Console           : http://localhost:9001  ^(minioadmin / miniopassword^)
echo   * phpMyAdmin ^(MySQL UI^)   : http://localhost:8080  ^(root / rootpassword^)
echo   * Prometheus / Grafana    : http://localhost:9090  ^|  http://localhost:3001
echo   * Chay nhanh DEV mode     : start.bat dev
echo   * Build lai khi doi pkg   : start.bat build
echo   * Dung ^& don he thong     : start.bat stop
echo ======================================================================
echo.
if "%NO_WAIT%"=="1" exit /b 0
if defined NGROK_PUBLIC_URL (
    start "" "%NGROK_PUBLIC_URL%"
) else (
    start "" "http://localhost:3000"
)
pause
exit /b 0

:: ====================================================================
:: CHE DO: start.bat stop (hoac start.bat down / start.bat clean)
:: ====================================================================
:mode_stop
echo [INFO] Dang dung toan bo container va don tien trinh cua du an...
call :kill_dev_processes
call :cleanup_legacy_mysql_container
pushd "Backend"
docker compose -f docker-compose.yml -f docker-compose.dev.yml --profile tunnel down --remove-orphans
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
if not "%NO_WAIT%"=="1" pause
exit /b 1

:ensure_env
if not exist "Backend\.env" (
    copy /y "Backend\.env.example" "Backend\.env" >nul
    exit /b 0
)
powershell -NoProfile -Command "$envPath = 'Backend\.env'; $exPath = 'Backend\.env.example'; $cur = @(Get-Content $envPath); $keys = @{}; foreach ($l in $cur) { if ($l -match '^\s*([A-Za-z_][A-Za-z0-9_]*)=') { $keys[$matches[1]] = $true } }; $added = @(); foreach ($l in (Get-Content $exPath)) { if ($l -match '^\s*([A-Za-z_][A-Za-z0-9_]*)=' -and -not $keys.ContainsKey($matches[1])) { $added += $l } }; if ($added.Count -gt 0) { Add-Content -Path $envPath -Value $added }"
exit /b 0

:cleanup_legacy_mysql_container
powershell -NoProfile -Command "$raw = docker inspect -f '{{json .Config.Labels}}' mysql 2>$null; if ($LASTEXITCODE -eq 0 -and $raw) { try { $lbl = $raw | ConvertFrom-Json; if ($lbl.'com.docker.compose.project' -eq 'backend') { docker stop mysql *>$null; docker rm mysql *>$null } } catch {} }"
exit /b 0

:wait_or_heal_mysql
:: Doi finpulse-mysql healthy (toi da 360s cho lan khoi tao volume dau tien tren o cung cham); neu gap loi MY-012960 thi tu dong tai tao volume sach
powershell -NoProfile -Command "$healed = $false; for ($i = 0; $i -lt 180; $i++) { $st = (docker inspect -f '{{.State.Health.Status}}' finpulse-mysql 2>$null).Trim(); if ($st -eq 'healthy') { exit 0 }; $logs = docker logs --tail 30 finpulse-mysql 2>&1 | Out-String; if ($logs -match 'ready for connections.*port: 8552') { Start-Sleep -Seconds 3; $st2 = (docker inspect -f '{{.State.Health.Status}}' finpulse-mysql 2>$null).Trim(); if ($st2 -eq 'healthy') { exit 0 } }; if (-not $healed -and $logs -match 'MY-012960') { Write-Host '[TU PHUC HOI] Volume MySQL cu bi loi InnoDB redo log (MY-012960). Dang tai tao volume du lieu sach...'; docker compose down --remove-orphans *>$null; docker volume rm backend_mysql_data *>$null; docker compose up -d mysql *>$null; $healed = $true; $i = 0; Start-Sleep -Seconds 3; continue }; if ($i -gt 0 -and ($i %% 10 -eq 0)) { Write-Host ('  ... dang cho MySQL khoi tao/san sang (' + ($i * 2) + 's)...') }; Start-Sleep -Seconds 2 }; exit 1"
exit /b %ERRORLEVEL%

:kill_dev_processes
powershell -NoProfile -Command "$root = [regex]::Escape($env:SOA_ROOT); $ports = @(3000,3001,4040,8000,8001,8002,8003,8004,8005,8007,8008,9090,9101,9102,9103,9104,9105); $pids = @(Get-NetTCPConnection -LocalPort $ports -State Listen -ErrorAction SilentlyContinue | Select-Object -ExpandProperty OwningProcess -Unique); foreach ($procId in $pids) { if (-not $procId -or $procId -le 4) { continue }; $p = Get-Process -Id $procId -ErrorAction SilentlyContinue; if ($p -and $p.ProcessName -notmatch 'docker|com\.docker|vpnkit|wslrelay') { & taskkill.exe /F /T /PID $procId *>$null } }; Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | Where-Object { $_.Name -in @('python.exe','pythonw.exe','node.exe','ngrok.exe') -and $_.CommandLine -and $_.CommandLine -match $root } | ForEach-Object { & taskkill.exe /F /T /PID $_.ProcessId *>$null }"
exit /b 0
