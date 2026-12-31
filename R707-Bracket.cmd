@echo off
setlocal
set "PY=%~dp0.venv\Scripts\python.exe"
if not exist "%PY%" set "PY=%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
if not exist "%PY%" set "PY=python"
if "%~1"=="" (
  echo Drop a Film v8 JPEG for settings or a Bracket On 5MP RAW + JPEG onto this file.
  pause
  exit /b
)
if exist "%~dp0..\HP-R707\dng_min" set "PYTHONPATH=%~dp0..\HP-R707\dng_min;%PYTHONPATH%"
"%PY%" -B "%~dp0bracket_v8.py" %*
pause
