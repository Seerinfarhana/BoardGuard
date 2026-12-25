@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    python -m venv .venv
    if errorlevel 1 goto failed
)
".venv\Scripts\python.exe" -m pip install --upgrade pip
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto failed
echo Setup completed. Run start_windows.bat next.
pause
exit /b 0
:failed
echo Setup failed. Ensure Python 3.11 or 3.12 is installed and available on PATH.
pause
exit /b 1
