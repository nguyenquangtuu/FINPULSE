@echo off
chcp 65001 >nul
title FINPULSE - Microservices Launcher

:MENU
cls
echo ====================================================
echo          FINPULSE - MICROSERVICES LAUNCHER
echo ====================================================
echo.
echo  [1] Build va Khoi dong he thong (Local: http://localhost:3000)
echo  [2] Build, Khoi dong + Mo ngrok (Internet)
echo  [3] Dung toan bo Docker containers
echo  [0] Thoat
echo.
set /p choice="Chon chuc nang (0-3): "

if "%choice%"=="1" goto START_LOCAL
if "%choice%"=="2" goto START_TUNNEL
if "%choice%"=="3" goto STOP_ALL
if "%choice%"=="0" exit /b 0
goto MENU

:START_LOCAL
echo.
echo [INFO] Dang build va khoi dong cac container Docker...
docker compose -f Backend/docker-compose.yml up --build -d
if errorlevel 1 (
    echo [LOI] Khong the khoi dong Docker. Hay kiem tra Docker Desktop da bat chua!
    pause
    goto MENU
)
echo.
echo [OK] He thong da san sang!
echo  - Frontend:    http://localhost:3000
echo  - API Gateway: http://localhost:8000
echo  - Grafana:     http://localhost:8000/monitoring/
echo  - Mailpit:     http://localhost:8025
echo.
pause
goto MENU

:START_TUNNEL
echo.
echo [INFO] Dang build va khoi dong cac container Docker...
docker compose -f Backend/docker-compose.yml up --build -d
if errorlevel 1 (
    echo [LOI] Khong the khoi dong Docker. Hay kiem tra Docker Desktop da bat chua!
    pause
    goto MENU
)

where ngrok >nul 2>nul
if errorlevel 1 (
    echo.
    echo [CANH BAO] May ban chua cai 'ngrok'.
    echo Hay cai nhanh bang lenh sau trong PowerShell:
    echo     winget install --id Ngrok.Ngrok
    echo Sau do mo lai start.bat va chon [2].
    echo.
    pause
    goto MENU
)

echo.
echo [INFO] Dang mo ngrok cho http://localhost:3000 ...
echo [LUU Y] Copy link https://xxx.ngrok-free.dev de demo.
echo [LUU Y] Nhan Ctrl+C de tat ngrok khi demo xong.
echo.
ngrok http 3000
pause
goto MENU

:STOP_ALL
echo.
echo [INFO] Dang dung toan bo containers...
docker compose -f Backend/docker-compose.yml down
echo [OK] Da dung he thong.
echo.
pause
goto MENU
