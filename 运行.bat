@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\pythonw.exe" (
    echo [PenWriter] virtual environment not found, creating...
    set "PY=python"
    where py >nul 2>nul && set "PY=py -3"
    %PY% -m venv .venv
    if errorlevel 1 goto FAIL
    ".venv\Scripts\python.exe" -m pip install --upgrade pip
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
    if errorlevel 1 goto FAIL
)

start "PenWriter" ".venv\Scripts\pythonw.exe" "%~dp0app.py"
exit /b 0

:FAIL
echo [PenWriter] setup failed - need Python 3.10+ in PATH (or install it first)
pause
exit /b 1