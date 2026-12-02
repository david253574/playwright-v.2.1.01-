@echo off
cd /d "%~dp0"
echo Stopping background worker on Windows...
powershell -NoProfile -Command "Get-CimInstance Win32_Process | Where-Object { ($_.Name -like 'python*' -or $_.Name -eq 'py.exe') -and $_.CommandLine -like '*background_worker.py*' -and $_.ProcessId -ne $PID } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }"
echo Background worker stopped.
