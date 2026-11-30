@echo off
cd /d "%~dp0"
echo Starting Streamlit App on Windows...
if exist "venv\Scripts\streamlit.exe" (
    "venv\Scripts\streamlit.exe" run app.py
) else if exist "venv\Scripts\python.exe" (
    "venv\Scripts\python.exe" -m streamlit run app.py
) else (
    streamlit run app.py
)
pause
