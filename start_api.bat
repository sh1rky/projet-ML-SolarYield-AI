@echo off
setlocal EnableExtensions
pushd "%~dp0"
set "ROOT=%~dp0"
if "%ROOT:~-1%"=="\" set "ROOT=%ROOT:~0,-1%"

set "PY=%ROOT%\offline\python\python.exe"
if not exist "%PY%" (
    echo Portable Python not found at:
    echo   %PY%
    echo Run setup.bat first.
    goto end
)

echo Starting SolarYield API on http://127.0.0.1:5000
echo (Keep this window open. Press Ctrl+C to stop.)
echo.
"%PY%" "%ROOT%\api\app.py"

:end
echo.
echo API stopped.
pause
