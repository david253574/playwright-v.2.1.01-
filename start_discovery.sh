#!/bin/bash
echo "Starting Discovery background worker..."
nohup venv/bin/python -u discovery_worker.py > discovery.log 2>&1 &
echo "Discovery Worker is now running in the background. Check discovery.log for output."
