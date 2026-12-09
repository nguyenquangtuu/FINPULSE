@echo off
setlocal
title TDTU iBanking Tuition SOA System (:3100 / Gateway :8877)
cd /d "%~dp0"

if /i "%~1"=="stop" (
    docker compose -p tdtu-tuition down --remove-orphans
    echo [OK] Da dung he thong TDTU Tuition SOA.
    exit /b 0
)

echo ======================================================================
echo   KHOI CHAY HE THONG TDTU TUITION iBANKING SOA (SONG SONG FINPULSE)
echo   - Web UI TDTU iBanking : http://localhost:3100
echo   - TDTU API Gateway     : http://localhost:8877
echo   - TDTU Mailpit OTP UI  : http://localhost:18025
echo   - Partner Auth Headers : X-Partner-Id: FINPULSE_PARTNER
echo                            X-Partner-Secret: tdtu_tuition_partner_secret_2026
echo ======================================================================
docker compose -p tdtu-tuition up -d --build
pause
