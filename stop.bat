@echo off
setlocal EnableExtensions
title FINPULSE - Stop All Containers
cd /d "%~dp0"

echo ======================================================================
echo   FINPULSE - DUNG TOAN BO HE THONG DOCKER CONTAINERS
echo ======================================================================
echo.

pushd "Backend"
docker compose down --remove-orphans
popd

echo.
echo [OK] Da dung toan bo he thong va giai phong port.
pause
