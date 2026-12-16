@echo off
setlocal EnableExtensions EnableDelayedExpansion
pushd "%~dp0"
set "ROOT=%~dp0"
if "%ROOT:~-1%"=="\" set "ROOT=%ROOT:~0,-1%"

set "PY=%ROOT%\offline\python\python.exe"
set "APIURL=http://127.0.0.1:5000"
set "WEBURL=http://127.0.0.1:5500"

echo ==========================================
echo  SolarYield AI - starting the project
echo ==========================================
echo.

if exist "%PY%" goto python_ready
echo Portable Python not found. Running setup.bat first...
echo.
call "%ROOT%\setup.bat"
if not exist "%PY%" (
    echo [ERROR] Setup did not complete. Fix the errors above, then run run.bat again.
    goto fail
)

:python_ready
if exist "%ROOT%\models\solar_model.joblib" goto model_ok
echo [WARNING] models\solar_model.joblib is missing.
echo           The dashboard will say "Model unavailable" until you run:
echo             "%PY%" src\train_and_evaluate.py
echo.

:model_ok
echo Starting API server (port 5000)...
start "SolarYield API" cmd /k "start_api.bat"
timeout /t 4 /nobreak >nul

echo Starting dashboard server (port 5500)...
start "SolarYield Dashboard" cmd /k "start_dashboard.bat"
timeout /t 2 /nobreak >nul

echo Waiting for the API to answer...
set /a _tries=0
:wait_api
powershell -NoProfile -Command "try { $r = Invoke-WebRequest -Uri '%APIURL%/health' -UseBasicParsing -TimeoutSec 2; if ($r.StatusCode -eq 200) { exit 0 } else { exit 3 } } catch { if ($_.Exception.Response -and $_.Exception.Response.StatusCode.value__ -eq 503) { exit 3 } else { exit 1 } }" >nul 2>&1
set "RC=!errorlevel!"
if "!RC!"=="0" goto api_up
if "!RC!"=="3" goto api_degraded
set /a _tries+=1
if !_tries! lss 20 (
    timeout /t 1 /nobreak >nul
    goto wait_api
)

echo.
echo [PROBLEM] The API did not start on %APIURL%
echo Look at the window titled "SolarYield API" for the error message.
echo Common fixes:
echo   * Run setup.bat again and check it says "Setup complete".
echo   * Make sure nothing else is using port 5000.
echo   * Keep the project on a local disk such as C:\SolarYield, not a network/WSL path.
goto fail

:api_degraded
echo.
echo [PROBLEM] The API is running but the model is NOT loaded.
echo Run this once, then run run.bat again:
echo   "%PY%" src\train_and_evaluate.py
goto fail

:api_up
echo API is online: %APIURL%/health
echo Opening the dashboard in your browser...
start "" "%WEBURL%"
echo.
echo ==========================================
echo  Running. Two console windows are open:
echo    - SolarYield API        (%APIURL%)
echo    - SolarYield Dashboard  (%WEBURL%)
echo  Close both windows to stop the app.
echo ==========================================
popd
pause
exit /b 0

:fail
echo.
echo Startup did not finish successfully. Read the message above.
popd
pause
exit /b 1
