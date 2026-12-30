@echo off
setlocal
set "PY=%~dp0.venv\Scripts\python.exe"
if not exist "%PY%" set "PY=python"
if "%~1"=="" (
  echo Drop a 5 MP R707 JPEG with embedded RAW onto this file.
  pause
  exit /b
)
"%PY%" "%~dp0filmi.py" %*
if errorlevel 1 pause
