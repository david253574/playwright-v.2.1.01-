import os
import json
import logging
import requests

CONFIG_FILE = "global_config.json"

def get_telegram_config():
    """Retrieves Telegram and noVNC configuration from global_config.json."""
    config = {
        "bot_token": "",
        "chat_id": "",
        "novnc_url": ""
    }
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                config["bot_token"] = data.get("telegram_bot_token", "")
                config["chat_id"] = str(data.get("telegram_chat_id", ""))
                config["novnc_url"] = data.get("novnc_url", "")
        except Exception as e:
            logging.error(f"[TelegramNotifier] Error reading {CONFIG_FILE}: {e}")
    return config

def send_telegram_message(text: str) -> bool:
    """Sends a text notification message to the configured Telegram chat."""
    cfg = get_telegram_config()
    token = cfg.get("bot_token")
    chat_id = cfg.get("chat_id")
    
    if not token or not chat_id:
        return False
        
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": False
    }
    try:
        resp = requests.post(url, json=payload, timeout=10)
        return resp.status_code == 200
    except Exception as e:
        logging.error(f"[TelegramNotifier] Failed to send message: {e}")
        return False

def send_telegram_photo(photo_path: str, caption: str = "") -> bool:
    """Sends a photo with an optional caption to the configured Telegram chat."""
    cfg = get_telegram_config()
    token = cfg.get("bot_token")
    chat_id = cfg.get("chat_id")
    
    if not token or not chat_id or not os.path.exists(photo_path):
        return False
        
    url = f"https://api.telegram.org/bot{token}/sendPhoto"
    data = {
        "chat_id": chat_id,
        "caption": caption,
        "parse_mode": "HTML"
    }
    try:
        with open(photo_path, "rb") as photo_file:
            resp = requests.post(url, data=data, files={"photo": photo_file}, timeout=15)
            return resp.status_code == 200
    except Exception as e:
        logging.error(f"[TelegramNotifier] Failed to send photo: {e}")
        return False

def send_challenge_alert(challenge_type: str, account_name: str, screenshot_path: str = None) -> bool:
    """
    Dispatches a high-priority challenge alert (Face/Biometric or Captcha)
    including a clickable noVNC link and screen capture.
    """
    cfg = get_telegram_config()
    novnc_url = cfg.get("novnc_url", "").strip() or "http://100.80.233.86:6080/vnc.html?autoconnect=true"
    
    novnc_section = (
        f"\n\n👉 <b>Open Live Screen (Phone / Tailscale):</b>\n<a href='http://100.80.233.86:6080/vnc.html?autoconnect=true'>http://100.80.233.86:6080 (noVNC)</a>\n"
        f"👉 <b>Open Live Screen (Public Web):</b>\n<a href='http://138.2.177.229:6080/vnc.html?autoconnect=true'>http://138.2.177.229:6080 (noVNC)</a>"
    )
        
    caption = (
        f"🚨 <b>Security Challenge Detected!</b>\n"
        f"<b>Account:</b> <code>{account_name}</code>\n"
        f"<b>Challenge:</b> {challenge_type}"
        f"{novnc_section}\n\n"
        f"<i>Bot is paused waiting for you to complete verification...</i>"
    )
    
    # Try sending photo with caption if screenshot exists
    if screenshot_path and os.path.exists(screenshot_path):
        success = send_telegram_photo(screenshot_path, caption=caption)
        if success:
            return True
            
    # Fallback to plain text message
    return send_telegram_message(caption)

def send_challenge_resolved(challenge_type: str, account_name: str) -> bool:
    """Notifies that the challenge has been successfully passed."""
    message = (
        f"✅ <b>Challenge Cleared!</b>\n"
        f"<b>Account:</b> <code>{account_name}</code>\n"
        f"<b>Result:</b> {challenge_type} passed successfully.\n"
        f"<i>Resuming automated flow...</i>"
    )
    return send_telegram_message(message)
