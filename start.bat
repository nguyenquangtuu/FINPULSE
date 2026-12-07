@echo off
setlocal EnableExtensions
title FINPULSE - Microservices ^& Ngrok Launcher
cd /d "%~dp0"

echo ======================================================================
echo   FINPULSE - KHOI CHAY HE THONG MICROSERVICES ^& NGROK TUNNEL
echo ======================================================================
echo.

:: 1. Kiem tra Docker Desktop
docker info >nul 2>&1
if errorlevel 1 (
    echo [LOI] Docker Desktop chua chay hoac chua san sang!
    echo Vui long mo Docker Desktop, doi Engine khoi dong xong roi bam lai start.bat.
    echo.
    pause
    exit /b 1
)

:: 2. Tu dong tao Backend\.env neu chua ton tai
if not exist "Backend\.env" (
    copy /y "Backend\.env.example" "Backend\.env" >nul
    echo [INFO] Da tu dong tao file Backend\.env tu Backend\.env.example.
)

:: 3. Kiem tra NGROK_AUTHTOKEN trong Backend\.env
powershell -NoProfile -Command "$c = Get-Content 'Backend\.env' -ErrorAction SilentlyContinue; if ($c | Where-Object { $_ -match '^NGROK_AUTHTOKEN=\S+' }) { exit 0 } else { exit 1 }"
if errorlevel 1 goto :ask_ngrok_token
goto :start_containers

:ask_ngrok_token
echo [CAU HINH NGROK CHINH CHU]
echo Chua tim thay NGROK_AUTHTOKEN trong Backend\.env.
echo Lay ma Authtoken mien phi tai: https://dashboard.ngrok.com/get-started/your-authtoken
echo.
set "USER_NGROK_TOKEN="
set /p "USER_NGROK_TOKEN=Dan NGROK_AUTHTOKEN vao day va nhan Enter: "
if not defined USER_NGROK_TOKEN (
    echo [CANH BAO] Ban chua nhap NGROK_AUTHTOKEN. He thong van chay cuc bo nhung ngrok se khong mo duoc link Internet.
    echo.
    goto :start_containers
)
powershell -NoProfile -Command "$p = Join-Path (Get-Location) 'Backend\.env'; $t = $env:USER_NGROK_TOKEN.Trim(); $lines = @(Get-Content $p); $found = $false; $out = foreach ($l in $lines) { if ($l -match '^NGROK_AUTHTOKEN=') { 'NGROK_AUTHTOKEN=' + $t; $found = $true } else { $l } }; if (-not $found) { $out += ('NGROK_AUTHTOKEN=' + $t) }; [System.IO.File]::WriteAllLines($p, $out)"
echo [OK] Da luu NGROK_AUTHTOKEN vao Backend\.env ^(tu lan sau bam start.bat la chay thang^)!
echo.

:start_containers
:: Kiem tra xem cong 3000 co dang bi chiem boi npm run dev (node.exe) ngoai Docker khong
for /f "usebackq delims=" %%P in (`powershell -NoProfile -Command "$conn = Get-NetTCPConnection -LocalPort 3000 -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1; if ($conn) { $proc = Get-Process -Id $conn.OwningProcess -ErrorAction SilentlyContinue; if ($proc -and $proc.ProcessName -notmatch 'docker|com\.docker') { Write-Output ($proc.ProcessName + ' (PID ' + $conn.OwningProcess + ')') } }"`) do (
    echo [CANH BAO] Cong 3000 dang bi chiem boi tien trinh: %%P ^(thuong la npm run dev dang bat o terminal khac^).
    set "KILL_PORT_3000="
    set /p "KILL_PORT_3000=Ban co muon tu dong tat tien trinh nay de Docker Frontend dung cong 3000 khong? [Y/n]: "
    if /i not "%KILL_PORT_3000%"=="n" (
        powershell -NoProfile -Command "Get-NetTCPConnection -LocalPort 3000 -State Listen -ErrorAction SilentlyContinue | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue }"
        echo [OK] Da giai phong cong 3000.
    )
    echo.
)

echo [1/3] Dang dung va khoi chay cum 15 Docker Containers...
pushd "Backend"
docker compose --profile tunnel up -d --build --remove-orphans
if errorlevel 1 (
    popd
    echo.
    echo [LOI] Khoi chay Docker Compose that bai. Vui long kiem tra thong bao loi phia tren.
    pause
    exit /b 1
)
popd

echo.
echo [2/3] Dang lay duong dan HTTPS cong khai tu container finpulse-ngrok...
set "NGROK_PUBLIC_URL="
for /f "usebackq delims=" %%U in (`powershell -NoProfile -Command "$url = ''; for ($i = 0; $i -lt 15; $i++) { try { $r = Invoke-RestMethod -Uri 'http://localhost:4040/api/tunnels' -TimeoutSec 2 -ErrorAction Stop; $t = $r.tunnels | Where-Object { $_.proto -eq 'https' } | Select-Object -First 1; if (-not $t) { $t = $r.tunnels | Select-Object -First 1 }; if ($t -and $t.public_url) { $url = $t.public_url; break } } catch {}; Start-Sleep -Seconds 1 }; Write-Output $url"`) do (
    set "NGROK_PUBLIC_URL=%%U"
)

echo.
echo ======================================================================
echo   [3/3] HE THONG FINPULSE DA KHOI CHAY THANH CONG!
echo ======================================================================
if defined NGROK_PUBLIC_URL (
    echo   * Public Internet ^(ngrok^) : %NGROK_PUBLIC_URL%
) else (
    echo   * Public Internet ^(ngrok^) : Chua san sang ^(kiem tra NGROK_AUTHTOKEN trong Backend\.env hoac xem http://localhost:4040^)
)
echo   * Ngrok Web Inspector     : http://localhost:4040
echo   * Web App ^(Frontend^)      : http://localhost:3000
echo   * API Gateway             : http://localhost:8000
echo   * Mailpit ^(Xem Email OTP^) : http://localhost:8025
echo   * MinIO Console           : http://localhost:9001  ^(minioadmin / miniopassword^)
echo   * Prometheus Targets      : http://localhost:9090/targets
echo   * Grafana Dashboard       : http://localhost:3001  ^(admin / admin^)
echo ======================================================================
echo.

start "" "http://localhost:3000"
pause
