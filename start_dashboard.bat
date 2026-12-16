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

echo Serving the dashboard on http://127.0.0.1:5500
echo (Keep this window open. Press Ctrl+C to stop.)
echo.
"%PY%" -m http.server 5500 --directory "%ROOT%\web"

:end
echo.
echo Dashboard server stopped.
pause
