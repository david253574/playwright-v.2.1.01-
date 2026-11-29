#!/bin/bash
# Automatically cleans up heavy Chrome caches for all accounts without touching login cookies or session data.
# This prevents Playwright from taking up massive disk space (e.g. 40GB+).

echo "Starting cache cleanup..."
find ./user_data -type d \( -name "Cache" -o -name "Code Cache" -o -name "GPUCache" -o -name "CacheStorage" \) -exec rm -rf {} +
echo "Cleanup complete!"
