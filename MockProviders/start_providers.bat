@echo off
setlocal
title FINPULSE External Mock Providers (9101-9104)
cd /d "%~dp0"

echo Khoi dong 4 Nha cung cap ao ben thu 3 (9101: EVN, 9102: SAWACO, 9103: FPT, 9104: OpenBank/Vi)...
python run_all.py
pause
