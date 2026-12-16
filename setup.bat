@echo off
setlocal EnableExtensions EnableDelayedExpansion
pushd "%~dp0"
set "ROOT=%~dp0"
if "%ROOT:~-1%"=="\" set "ROOT=%ROOT:~0,-1%"

set "OFFLINE=%ROOT%\offline"
set "PYDIR=%OFFLINE%\python"
set "PY=%PYDIR%\python.exe"
set "WHEELS=%OFFLINE%\wheels"
set "REQ=%OFFLINE%\requirements-windows.txt"
set "EMBED=%OFFLINE%\python-3.14.10-embed-amd64.zip"
set "PIP_WHEEL=%WHEELS%\pip-26.3-py3-none-any.whl"
set "SITE_PKGS=%PYDIR%\Lib\site-packages"
set "LOG=%OFFLINE%\setup.log"

echo ==========================================
echo  SolarYield AI - Offline setup (Windows)
echo ==========================================
echo  Project: %ROOT%
echo.

if not exist "%EMBED%" (
    echo [ERROR] Missing portable Python zip:
    echo         %EMBED%
    goto fail
)
if not exist "%REQ%" (
    echo [ERROR] Missing requirements file:
    echo         %REQ%
    goto fail
)
if not exist "%WHEELS%" (
    echo [ERROR] Missing wheels folder:
    echo         %WHEELS%
    goto fail
)
if not exist "%PIP_WHEEL%" (
    echo [ERROR] Missing pip wheel:
    echo         %PIP_WHEEL%
    goto fail
)

if exist "%PY%" goto have_python
echo [1/4] Extracting portable Python 3.14...
powershell -NoProfile -ExecutionPolicy Bypass -Command "try { Expand-Archive -LiteralPath $env:EMBED -DestinationPath $env:PYDIR -Force -ErrorAction Stop } catch { Write-Host $_.Exception.Message; exit 1 }"
if errorlevel 1 (
    echo [ERROR] Could not extract portable Python.
    goto fail
)
goto configure

:have_python
echo [1/4] Portable Python already present.

:configure
if not exist "%PY%" (
    echo [ERROR] python.exe was not found after extraction:
    echo         %PY%
    goto fail
)
echo [2/4] Configuring Python environment...
> "%PYDIR%\python314._pth" (
    echo python314.zip
    echo .
    echo Lib\site-packages
    echo import site
)
if not exist "%SITE_PKGS%" mkdir "%SITE_PKGS%"

"%PY%" -c "import sys; print(sys.version)" 2>"%LOG%"
if errorlevel 1 (
    echo [ERROR] Portable Python failed to run.
    type "%LOG%"
    goto fail
)

echo [3/4] Bootstrapping pip from bundled wheel...
"%PY%" -c "import os, zipfile; zipfile.ZipFile(os.environ['PIP_WHEEL']).extractall(os.environ['SITE_PKGS'])"
if errorlevel 1 (
    echo [ERROR] Failed to bootstrap pip.
    goto fail
)
"%PY%" -m pip --version >>"%LOG%" 2>&1
if errorlevel 1 (
    echo [ERROR] pip is not runnable inside the bundled Python.
    type "%LOG%"
    goto fail
)

echo [4/4] Installing project libraries offline (no internet needed)...
"%PY%" -m pip install --disable-pip-version-check --no-index --find-links="%WHEELS%" -r "%REQ%" >>"%LOG%" 2>&1
if errorlevel 1 (
    echo [ERROR] Library installation failed. Details:
    echo ------------------------------------------
    type "%LOG%"
    echo ------------------------------------------
    goto fail
)

echo.
echo Verifying installation...
"%PY%" -c "import flask, flask_cors, joblib, matplotlib, numpy, pandas, seaborn, sklearn; print('All libraries OK')"
if errorlevel 1 (
    echo [ERROR] Verification failed - imports do not work.
    goto fail
)

if exist "%ROOT%\models\solar_model.joblib" goto model_ok
echo Model file not found - run src\train_and_evaluate.py later if needed.
goto finish

:model_ok
"%PY%" -c "import joblib; a=joblib.load('models/solar_model.joblib'); print('Model OK:', a.get('model_name') if isinstance(a, dict) else type(a).__name__)"

:finish
echo.
echo ==========================================
echo  Setup complete.
echo  Next: double-click run.bat to start the app.
echo ==========================================
popd
pause
exit /b 0

:fail
echo.
echo ==========================================
echo  Setup FAILED. See the messages above.
echo  Log file: %LOG%
echo ==========================================
popd
pause
exit /b 1
