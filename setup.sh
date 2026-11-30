#!/usr/bin/env bash
# ==============================================================================
# One-Click Cloud Server Automated Setup Script
# Works on: Ubuntu 20.04 / 22.04 / 24.04 (Oracle Cloud, AWS, DigitalOcean, etc.)
# ==============================================================================

set -e

echo "===================================================================="
echo "🚀 Starting Autonomous Cloud Server Installation..."
echo "===================================================================="

# Ensure script is run in the project directory
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# 1. Update package list & install system tools
echo ""
echo "📦 [1/5] Installing core Linux system packages and graphics libraries..."
sudo apt update -y
sudo apt install -y \
    python3-pip \
    python3-venv \
    xvfb \
    x11vnc \
    novnc \
    websockify \
    v4l2loopback-dkms \
    ffmpeg \
    fonts-liberation

# Configure local OS firewall for Streamlit (8501) and noVNC (6080)
echo ""
echo "🛡️ Configuring local OS firewall for ports 8501 (Streamlit) and 6080 (noVNC)..."
sudo iptables -I INPUT 5 -p tcp --dport 8501 -j ACCEPT 2>/dev/null || sudo iptables -I INPUT 1 -p tcp --dport 8501 -j ACCEPT
sudo iptables -I INPUT 5 -p tcp --dport 6080 -j ACCEPT 2>/dev/null || sudo iptables -I INPUT 1 -p tcp --dport 6080 -j ACCEPT
if command -v netfilter-persistent > /dev/null 2>&1; then
    sudo netfilter-persistent save > /dev/null 2>&1 || true
fi

# 2. Setup Python Virtual Environment
echo ""
echo "🐍 [2/5] Creating Python virtual environment (venv)..."
if [ ! -d "venv" ]; then
    python3 -m venv venv
    echo "Virtual environment created."
else
    echo "Virtual environment already exists."
fi

# 3. Activate venv & install Python dependencies
echo ""
echo "📥 [3/5] Installing Python dependencies from requirements.txt..."
source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt

# 4. Install Chromium browser & matching browser dependencies
echo ""
echo "🌐 [4/5] Downloading and configuring Playwright Chromium browser..."
playwright install --with-deps chromium

# Also install patchright browser if patchright CLI is available
if command -v patchright > /dev/null 2>&1; then
    patchright install chromium || true
fi

# 5. Enable executable permissions for helper scripts
echo ""
echo "⚙️ [5/5] Finalizing permissions..."
chmod +x start_server_services.sh 2>/dev/null || true

echo ""
echo "===================================================================="
echo "🎉 SETUP COMPLETE! Your cloud server is fully configured."
echo "===================================================================="
echo ""
echo "Next steps to launch:"
echo " 1. (Optional) Set your Telegram Bot token in global_config.json"
echo " 2. Start the display & web viewer:"
echo "       ./start_server_services.sh"
echo " 3. Launch your dashboard:"
echo "       source venv/bin/activate"
echo "       streamlit run app.py --server.address 0.0.0.0 --server.port 8501"
echo ""
echo "===================================================================="
