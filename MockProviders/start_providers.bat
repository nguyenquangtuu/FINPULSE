@echo off
setlocal EnableExtensions
title FINPULSE External Mock Providers (9101-9105)
cd /d "%~dp0"

echo ======================================================================
echo   KHOI DONG 5 NHA CUNG CAP AO BEN THU 3 (9101..9105)
echo   - 9101: Dien luc EVN       (HMAC-SHA256)
echo   - 9102: Cap nuoc SAWACO    (API-Key + XML)
echo   - 9103: Internet FPT       (OAuth2 Bearer)
echo   - 9104: OpenBank / Vi MoMo (Partner Key + Account Token)
echo   - 9105: Hoc phi TDTU       (Partner Secret)
echo ======================================================================
echo.

:: 1. Neu container finpulse-mock-providers da chay san qua start.bat (Docker) thi bao luon, tranh xung dot cong!
powershell -NoProfile -Command "try { $r1 = Invoke-WebRequest -Uri 'http://127.0.0.1:9101/health' -UseBasicParsing -TimeoutSec 2 -ErrorAction Stop; $r5 = Invoke-WebRequest -Uri 'http://127.0.0.1:9105/health' -UseBasicParsing -TimeoutSec 2 -ErrorAction Stop; if ($r1.StatusCode -eq 200 -and $r5.StatusCode -eq 200) { exit 0 } } catch {}; exit 1"
if not errorlevel 1 (
    echo [OK] 5 Nha cung cap ao dang chay san tren cong 9101..9105 ^(qua Docker / start.bat^)!
    echo   - EVN Lookup UI      : http://localhost:9101
    echo   - SAWACO Lookup UI   : http://localhost:9102
    echo   - FPT Telecom UI     : http://localhost:9103
    echo   - OpenBank / Vi UI   : http://localhost:9104
    echo   - TDTU Tuition UI    : http://localhost:9105
    echo.
    pause
    exit /b 0
)

:: 2. Kiem tra Python hien tai da co uvicorn & fastapi chua
set "PY_EXE="
python -c "import uvicorn, fastapi" >nul 2>&1
if not errorlevel 1 (
    set "PY_EXE=python"
    goto :run_server
)

:: 3. Kiem tra .venv rieng trong MockProviders\.venv
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -c "import uvicorn, fastapi" >nul 2>&1
    if not errorlevel 1 (
        set "PY_EXE=.venv\Scripts\python.exe"
        goto :run_server
    )
)

:: 4. Tu dong khoi tao .venv va cai fastapi + uvicorn (chi mat ~10s lan dau tien)
echo [INFO] Python mac dinh chua cai uvicorn/fastapi. Dang tu dong thiet lap moi truong ao MockProviders\.venv...
if not exist ".venv\Scripts\python.exe" (
    python -m venv .venv
    if errorlevel 1 (
        echo [LOI] Khong the tao Python venv. Vui long kiem tra cai dat Python tren may.
        pause
        exit /b 1
    )
)
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -q -r requirements.txt
if errorlevel 1 (
    echo [LOI] Cai dat fastapi/uvicorn that bai ^(kiem tra ket noi mang^).
    pause
    exit /b 1
)
set "PY_EXE=.venv\Scripts\python.exe"
echo [OK] Da cai dat xong fastapi ^& uvicorn vao MockProviders\.venv!
echo.

:run_server
"%PY_EXE%" run_all.py
pause
