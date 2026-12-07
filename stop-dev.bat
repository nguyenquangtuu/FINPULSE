@echo off
setlocal EnableExtensions
cd /d "%~dp0"

if /i not "%~1"=="--quiet" (
    echo ======================================================================
    echo   FINPULSE - DUNG CAC TIEN TRINH DEV THU CONG ^(PORT 3000, 8000..8007^)
    echo ======================================================================
)

powershell -NoProfile -Command "$ports = @(3000,8000,8001,8002,8003,8004,8005,8007); $pids = Get-NetTCPConnection -LocalPort $ports -State Listen -ErrorAction SilentlyContinue | Select-Object -ExpandProperty OwningProcess -Unique; foreach ($procId in $pids) { $p = Get-Process -Id $procId -ErrorAction SilentlyContinue; if ($p -and $p.ProcessName -notmatch 'docker|com\.docker|vpnkit') { Write-Host ('  -> Dung ' + $p.ProcessName + ' (PID ' + $procId + ')'); cmd /c ('taskkill /F /T /PID ' + $procId) >$null 2>&1 } }; Get-CimInstance Win32_Process -Filter \"Name='python.exe' OR Name='pythonw.exe'\" -ErrorAction SilentlyContinue | Where-Object { $_.CommandLine -match 'dev_runner\.py|cron-worker|app\.main' } | ForEach-Object { Write-Host ('  -> Dung python worker (PID ' + $_.ProcessId + ')'); cmd /c ('taskkill /F /T /PID ' + $_.ProcessId) >$null 2>&1 }"

if /i not "%~1"=="--quiet" (
    echo.
    echo [OK] Da dung toan bo cac service FE/BE chay thu cong ^(MySQL/MinIO/Mailpit trong Docker van giu nguyen^).
    pause
)
