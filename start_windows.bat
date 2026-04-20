@echo off
setlocal

cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
  echo Virtual environment not found. Running first-time setup...
  call "%~dp0setup_windows.bat"
  if errorlevel 1 (
    exit /b 1
  )
)

echo Checking dependencies...
call ".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 (
  echo Could not install or verify dependencies.
  pause
  exit /b 1
)

echo Launching EPUB Workbench at http://127.0.0.1:8000
start "" cmd /c "timeout /t 2 /nobreak >nul && start \"\" \"http://127.0.0.1:8000\""
call ".venv\Scripts\python.exe" app.py

if errorlevel 1 (
  echo The local server exited with an error.
  pause
)
