@echo off
cd /d "%~dp0"
echo Starting background worker on Windows...
if exist "venv\Scripts\python.exe" (
    start /b "" "venv\Scripts\python.exe" -u background_worker.py > worker.log 2>&1
) else (
    start /b "" python -u background_worker.py > worker.log 2>&1
)
echo Background worker is running. Log output is being written to worker.log.
