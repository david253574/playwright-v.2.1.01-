@echo off
cd /d "%~dp0"
echo Stopping existing background worker...
call "%~dp0stop_worker.bat" >nul 2>&1
ping 127.0.0.1 -n 2 >nul
echo Starting background worker on Windows...
set "PY_EXE=%~dp0venv\Scripts\python.exe"
if not exist "%PY_EXE%" set "PY_EXE=python"
powershell -NoProfile -Command "Start-Process -FilePath '%PY_EXE%' -ArgumentList '-u', 'background_worker.py' -WorkingDirectory '%~dp0' -RedirectStandardOutput '%~dp0worker.log' -RedirectStandardError '%~dp0worker.err.log' -WindowStyle Hidden"
echo Background worker is running. Log output is being written to worker.log.
