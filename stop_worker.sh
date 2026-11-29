#!/bin/bash
echo "Stopping background worker..."
pkill -f background_worker.py 2>/dev/null || true
sleep 1
if pgrep -f background_worker.py > /dev/null 2>&1; then
    echo "Force killing background worker..."
    pkill -9 -f background_worker.py 2>/dev/null || true
fi

echo "Cleaning up orphaned Playwright Node processes..."
pkill -f "playwright/driver/node" 2>/dev/null || true

echo "Worker stopped."
