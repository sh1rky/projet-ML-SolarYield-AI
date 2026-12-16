@echo off
setlocal EnableExtensions
pushd "%~dp0"
set "ROOT=%~dp0"
if "%ROOT:~-1%"=="\" set "ROOT=%ROOT:~0,-1%"

set "PY=%ROOT%\offline\python\python.exe"

echo ==========================================
echo  SolarYield AI - diagnostics
echo ==========================================
echo Project folder : %ROOT%
echo.

echo [1] Portable Python
if exist "%PY%" (
    "%PY%" -c "import sys; print('   found :', sys.executable); print('   version:', sys.version)"
) else (
    echo    NOT FOUND - run setup.bat
)
echo.

echo [2] Libraries
if exist "%PY%" (
    "%PY%" -c "import importlib; mods=['numpy','pandas','sklearn','matplotlib','seaborn','joblib','flask','flask_cors']; [print('   %-12s'%m, 'OK' if importlib.util.find_spec(m) else 'MISSING') for m in mods]"
) else (
    echo    skipped (no Python)
)
echo.

echo [3] Model file
if exist "%ROOT%\models\solar_model.joblib" (
    echo    found: models\solar_model.joblib
    if exist "%PY%" "%PY%" -c "import joblib; a=joblib.load('models/solar_model.joblib'); print('   name :', a.get('model_name') if isinstance(a,dict) else type(a).__name__)"
) else (
    echo    MISSING - run: "%PY%" src\train_and_evaluate.py
)
echo.

echo [4] Ports in use (looking for 5000 and 5500)
netstat -ano | findstr ":5000 :5500" || echo    none found
echo.

echo [5] API health check
powershell -NoProfile -Command "try { $r = Invoke-WebRequest -Uri 'http://127.0.0.1:5000/health' -UseBasicParsing -TimeoutSec 3; Write-Host '   status:' $r.StatusCode; Write-Host $r.Content } catch { Write-Host '   API not reachable (start it with run.bat)' }"
echo.

echo [6] Windows version
ver
echo.
echo Diagnostics finished.
popd
pause
exit /b 0
