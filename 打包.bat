@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo [PenWriter] venv missing, run the run script once first
    pause
    exit /b 1
)

".venv\Scripts\python.exe" -m pip install --upgrade pyinstaller
if errorlevel 1 goto FAIL

".venv\Scripts\pyinstaller.exe" --noconfirm --clean --windowed --name PenWriter ^
  --exclude-module PySide6.QtWebEngineCore --exclude-module PySide6.QtWebEngineWidgets ^
  --exclude-module PySide6.Qt3DCore --exclude-module PySide6.QtCharts ^
  --exclude-module PySide6.QtMultimedia --exclude-module PySide6.QtQuick ^
  app.py
if errorlevel 1 goto FAIL

echo.
echo [PenWriter] build done: dist\PenWriter\PenWriter.exe
pause
exit /b 0

:FAIL
echo [PenWriter] build failed, see log above
pause
exit /b 1