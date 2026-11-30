#!/usr/bin/env bash
cd "$(dirname "$0")"
pkill -f 'streamlit run' || true
sleep 1
nohup ./venv/bin/streamlit run app.py --server.headless true --server.address 0.0.0.0 --server.port 8501 > streamlit.log 2>&1 < /dev/null &
sleep 2
echo "Streamlit dashboard started (PID: $!)."
