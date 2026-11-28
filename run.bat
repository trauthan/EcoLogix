@echo off
rem EcoLogix: double-click to set up (first time) and start the portal.
setlocal
cd /d "%~dp0"
title EcoLogix

rem --- 1. Find Python 3.10 or newer --------------------------------------
set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY (where python >nul 2>nul && set "PY=python")
if not defined PY goto :no_python
%PY% -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>nul || goto :no_python

rem --- 2. Python packages (installed into .venv the first time) ----------
if not exist ".venv\Scripts\python.exe" (
    echo Setting up EcoLogix for the first time. This takes a few minutes...
    %PY% -m venv .venv || goto :fail
)
echo Checking Python packages...
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -q -r requirements.txt || goto :fail

rem --- 3. Database (created only if it does not exist yet) ---------------
".venv\Scripts\python.exe" setup_db.py || goto :fail

rem --- 4. Start the app and open the browser ------------------------------
echo.
echo EcoLogix is starting at http://localhost:8501
echo Keep this window open while you use the app. Close it to stop EcoLogix.
echo.
start "" /min powershell -NoProfile -WindowStyle Hidden -Command "Start-Sleep -Seconds 5; Start-Process 'http://localhost:8501'"
".venv\Scripts\python.exe" -m streamlit run app.py --server.headless true --browser.gatherUsageStats false
goto :eof

:no_python
echo Python 3.10 or newer is not installed.
echo Install it from https://www.python.org/downloads/ and tick "Add python.exe to PATH" during setup.
echo Then double-click run.bat again.
pause
exit /b 1

:fail
echo.
echo EcoLogix could not start. Read the message above, fix it, then double-click run.bat again.
pause
exit /b 1
