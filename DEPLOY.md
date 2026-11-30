# Production Cloud Deployment Guide

This package is optimized to run 24/7 on Ubuntu Linux (e.g., Oracle Cloud Always Free 24 GB RAM instance, or any VPS) with full remote monitoring from your mobile phone.

---

### Step 1: One-Click Automated Server Setup
Once you have transferred this `playwright_clean` folder to your cloud server, open the terminal inside the folder and run:

```bash
bash setup.sh
```

**What this single command does automatically:**
* Updates Ubuntu package repositories.
* Installs all required Linux graphics, audio, and font libraries.
* Installs `Xvfb` (virtual display) and `noVNC` (mobile screen viewer).
* Creates the Python virtual environment (`venv`).
* Installs all Python dependencies from `requirements.txt`.
* Downloads the exact matching Chromium browser with Playwright.

---

### Step 2: Configure Telegram Alerts & noVNC (Optional but Recommended)
Edit `global_config.json` on the server so you get instant phone alerts when Twitter asks for a face check or captcha:

```json
{
  "block_videos": false,
  "telegram_bot_token": "YOUR_TELEGRAM_BOT_TOKEN",
  "telegram_chat_id": "YOUR_TELEGRAM_CHAT_ID",
  "novnc_url": "http://<YOUR_SERVER_IP>:6080/vnc.html?autoconnect=true"
}
```

* **Telegram Bot Token:** Obtained for free from `@BotFather` on Telegram.
* **Chat ID:** Obtained by messaging `@userinfobot` on Telegram.
* **noVNC URL:** Point this to your server's public IP address (or private Tailscale IP).

---

### Step 3: Launch Services & Dashboard

1. **Start the Virtual Display & Mobile Viewer:**
   ```bash
   ./start_server_services.sh
   ```

2. **Launch the Dashboard (Accessible from your phone):**
   ```bash
   source venv/bin/activate
   streamlit run app.py --server.address 0.0.0.0 --server.port 8501
   ```

3. **(Optional) Run Background Workers:**
   ```bash
   source venv/bin/activate
   python background_worker.py
   ```

---

### Mobile Workflow in Action:
1. The cloud bot runs unattended 24/7.
2. If Twitter triggers **"Confirm with Face"** or an **Arkose Puzzle**:
   * The bot pauses and sends an instant Telegram alert to your phone with a screenshot and the `novnc_url` link.
   * You tap the link on your phone to see the live cloud desktop.
   * You align your face in the oval or tap through the puzzle with your finger.
   * Once cleared, the bot automatically sends a confirmation message to Telegram and continues registration!
