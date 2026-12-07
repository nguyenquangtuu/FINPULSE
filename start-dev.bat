@echo off
setlocal EnableExtensions
title FINPULSE - Local Dev Mode (Hot-Reload FE + BE)
cd /d "%~dp0"

echo ======================================================================
echo   FINPULSE - CHE DO DEV THU CONG (GIU PORT + HOT-RELOAD FE ^& BE)
echo ======================================================================
echo.

:: 1. Kiem tra Docker Desktop cho ha tang (MySQL, MinIO, Mailpit)
docker info >nul 2>&1
if errorlevel 1 (
    echo [LOI] Docker Desktop chua chay! Can Docker de chay MySQL:8552, MinIO:9000, Mailpit:1025.
    pause
    exit /b 1
)

if not exist "Backend\.env" (
    copy /y "Backend\.env.example" "Backend\.env" >nul
)

echo [1/3] Khoi dong ha tang (MySQL, Mailpit, MinIO) va tat cac container app FE/BE trong Docker...
pushd "Backend"
docker compose up -d mysql mailpit minio
docker compose stop frontend api-gateway auth-service finance-core-service category-service analytics-service attachment-service notification-service cron-worker ngrok
popd

echo.
echo [2/3] Giai phong cac port dev cu (3000, 8000..8007) neu con sot...
call "%~dp0stop-dev.bat" --quiet

echo.
echo [3/3] Khoi chay truc tiep FE (Vite HMR :3000) va BE (uvicorn --reload :8000..8007)...
echo.
python "Backend\scripts\dev_runner.py" %*
