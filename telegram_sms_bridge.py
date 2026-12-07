"""
telegram_sms_bridge.py
Runs in Termux on Android (or on a laptop/VPS) on http://127.0.0.1:8765.
Uses Telethon to request US X/Twitter numbers from @DelphoraSMSBot
and poll for incoming 6-digit verification codes.

Setup in Termux:
    pkg install python -y
    pip install telethon
    python telegram_sms_bridge.py
"""

import asyncio
import getpass
import json
import os
import re
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from telethon import TelegramClient
from telethon.errors import SessionPasswordNeededError

API_ID = int(os.environ.get("TG_API_ID", "0"))
API_HASH = os.environ.get("TG_API_HASH", "")
SESSION_NAME = os.environ.get("TG_SESSION", "tg_sms_session")
BOT_USERNAME = os.environ.get("TG_BOT_USERNAME", "DelphoraSMSBot")
HOST = os.environ.get("BRIDGE_HOST", "127.0.0.1")
PORT = int(os.environ.get("BRIDGE_PORT", "8765"))

# In-memory map of active rentals: rental_id -> {phone, purchase_msg_id, created_at}
RENTALS = {}
RENTALS_LOCK = threading.Lock()

TG_CLIENT = None
TG_LOOP = None


async def _find_and_click_button(client, msg, keywords, timeout=15):
    """Waits for msg to have an inline button matching any keyword and clicks it."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        refreshed = await client.get_messages(BOT_USERNAME, ids=msg.id)
        if refreshed and refreshed.reply_markup and getattr(refreshed.reply_markup, "rows", None):
            for r_idx, row in enumerate(refreshed.reply_markup.rows):
                for c_idx, btn in enumerate(row.buttons):
                    btn_text = (btn.text or "").lower()
                    if any(k.lower() in btn_text for k in keywords):
                        await refreshed.click(r_idx, c_idx)
                        return refreshed
        await asyncio.sleep(0.7)
    raise TimeoutError(f"Button matching {keywords} not found within {timeout}s")


async def _tg_request_number(country_keywords=("usa", "united states"), provider_keywords=("herosms",)):
    """Drives @DelphoraSMSBot: /start -> SMS Code -> X / Twitter -> USA -> HeroSMS."""
    client = TG_CLIENT
    bot_entity = await client.get_entity(BOT_USERNAME)

    # Record latest message ID before starting so we only inspect new replies
    prev_msgs = await client.get_messages(bot_entity, limit=1)
    last_seen_id = prev_msgs[0].id if prev_msgs else 0

    await client.send_message(bot_entity, "/start")

    # Wait for Main Menu message
    menu_msg = None
    deadline = time.time() + 15
    while time.time() < deadline:
        msgs = await client.get_messages(bot_entity, limit=5)
        for m in msgs:
            if m.id > last_seen_id and not m.out and m.reply_markup:
                menu_msg = m
                break
        if menu_msg:
            break
        await asyncio.sleep(0.6)
    if not menu_msg:
        raise TimeoutError("Did not receive Main Menu from @DelphoraSMSBot")

    # 1. Click "SMS Code"
    await _find_and_click_button(client, menu_msg, ["sms code"])
    await asyncio.sleep(1.0)

    # 2. Click "X / Twitter"
    await _find_and_click_button(client, menu_msg, ["x / twitter", "twitter"])
    await asyncio.sleep(1.0)

    # 3. Click "USA"
    await _find_and_click_button(client, menu_msg, list(country_keywords))
    await asyncio.sleep(1.0)

    # 4. Click provider ("HeroSMS")
    await _find_and_click_button(client, menu_msg, list(provider_keywords))

    # 5. Wait for new purchase confirmation message ("Phone Number: 16055224453")
    purchase_deadline = time.time() + 25
    while time.time() < purchase_deadline:
        msgs = await client.get_messages(bot_entity, limit=6)
        for m in msgs:
            raw_txt = m.raw_text or ""
            if m.id > menu_msg.id and not m.out and raw_txt:
                if "phone number:" in raw_txt.lower() or "purchased" in raw_txt.lower():
                    pm = re.search(r"Phone\s*Number:\s*[^\d\n]*(\d{10,15})", raw_txt, re.IGNORECASE)
                    if pm:
                        raw_num = pm.group(1)
                        us10 = raw_num[-10:] if len(raw_num) >= 10 else raw_num
                        rental_id = f"tg_{m.id}_{int(time.time())}"
                        with RENTALS_LOCK:
                            RENTALS[rental_id] = {
                                "phone": us10,
                                "raw_phone": raw_num,
                                "purchase_msg_id": m.id,
                                "created_at": time.time(),
                            }
                        print(f"[TG-Bridge] Purchased +1 {us10} (msg_id={m.id}, rental={rental_id})", flush=True)
                        return {"rental": {"id": rental_id, "phoneNumber": us10}}
        await asyncio.sleep(0.8)

    raise TimeoutError("Timed out waiting for purchased phone number from @DelphoraSMSBot")


async def _tg_poll_code(rental_id):
    """Checks recent @DelphoraSMSBot messages for 'Code Received!' matching rental phone."""
    with RENTALS_LOCK:
        info = RENTALS.get(rental_id)
    if not info:
        return {"rental": {"id": rental_id, "smsCode": None}}

    us10 = info["phone"]
    purchase_msg_id = info["purchase_msg_id"]
    bot_entity = await TG_CLIENT.get_entity(BOT_USERNAME)
    msgs = await TG_CLIENT.get_messages(bot_entity, limit=15)

    for m in msgs:
        txt = m.raw_text or ""
        if m.id <= purchase_msg_id or m.out or not txt:
            continue
        if "code received" in txt.lower() or "code:" in txt.lower():
            num_match = re.search(r"Number:\s*[^\d\n]*(\d{10,15})", txt, re.IGNORECASE)
            code_match = re.search(r"Code:\s*[^\d\n]*(\d{4,8})", txt, re.IGNORECASE)
            if code_match:
                if not num_match or num_match.group(1).endswith(us10):
                    code = code_match.group(1).strip()
                    print(f"[TG-Bridge] Code received for +1 {us10}: {code}", flush=True)
                    return {"rental": {"id": rental_id, "smsCode": code}}

    return {"rental": {"id": rental_id, "smsCode": None}}


async def _tg_cancel_rental(rental_id):
    """Clicks 'Request Refund' on the purchase message if available."""
    with RENTALS_LOCK:
        info = RENTALS.get(rental_id)
    if not info:
        return {"ok": True}
    try:
        msg = await TG_CLIENT.get_messages(BOT_USERNAME, ids=info["purchase_msg_id"])
        if msg:
            await _find_and_click_button(TG_CLIENT, msg, ["refund", "cancel"], timeout=5)
            print(f"[TG-Bridge] Requested refund for rental {rental_id}", flush=True)
    except Exception as e:
        print(f"[TG-Bridge] Refund click note: {e}", flush=True)
    return {"ok": True}


def _run_coro(coro, timeout=45):
    fut = asyncio.run_coroutine_threadsafe(coro, TG_LOOP)
    return fut.result(timeout=timeout)


class BridgeHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        return  # Keep Termux output clean

    def _send_json(self, status, obj):
        body = json.dumps(obj).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self._send_json(204, {})

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/health":
            return self._send_json(200, {"ok": True, "bot": BOT_USERNAME})

        m = re.match(r"^/tg/rentals/([^/]+)/status$", path)
        if m:
            rental_id = m.group(1)
            try:
                res = _run_coro(_tg_poll_code(rental_id), timeout=20)
                return self._send_json(200, res)
            except Exception as e:
                return self._send_json(500, {"error": str(e)})

        return self._send_json(404, {"error": "Not found"})

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path
        length = int(self.headers.get("Content-Length") or 0)
        raw_body = self.rfile.read(length).decode("utf-8", errors="ignore") if length > 0 else "{}"
        try:
            body = json.loads(raw_body) if raw_body.strip() else {}
        except Exception:
            body = {}

        if path == "/log":
            msg = body.get("message", "")
            lvl = body.get("level", "info")
            if msg:
                print(f"[XAM {lvl}] {msg}", flush=True)
            return self._send_json(200, {"ok": True})

        if path == "/tg/rentals":
            try:
                res = _run_coro(_tg_request_number(), timeout=55)
                return self._send_json(200, res)
            except Exception as e:
                print(f"[TG-Bridge] Request number error: {e}", flush=True)
                return self._send_json(500, {"error": str(e)})

        m_cancel = re.match(r"^/tg/rentals/([^/]+)/cancel$", path)
        if m_cancel:
            rental_id = m_cancel.group(1)
            try:
                res = _run_coro(_tg_cancel_rental(rental_id), timeout=15)
                return self._send_json(200, res)
            except Exception as e:
                return self._send_json(500, {"error": str(e)})

        m_fin = re.match(r"^/tg/rentals/([^/]+)/finish$", path)
        if m_fin:
            return self._send_json(200, {"ok": True})

        return self._send_json(404, {"error": "Not found"})


async def _qr_login_if_needed(client):
    await client.connect()
    if await client.is_user_authorized():
        return

    import qrcode
    qr_login = await client.qr_login()
    qr_png_path = os.path.abspath("tg_login_qr.png")
    opened_png = False

    while True:
        qr = qrcode.QRCode(border=1)
        qr.add_data(qr_login.url)
        qr.make(fit=True)
        print("\nScan this QR code in Telegram -> Settings -> Devices -> Link Desktop Device:\n", flush=True)
        qr.print_ascii(invert=True)
        try:
            img = qr.make_image(fill_color="black", back_color="white")
            img.save(qr_png_path)
            if not opened_png and sys.platform == "win32":
                os.startfile(qr_png_path)
                opened_png = True
                print(f"\nOpened QR image: {qr_png_path}", flush=True)
        except Exception:
            pass

        try:
            await qr_login.wait(timeout=30)
            break
        except asyncio.TimeoutError:
            print("QR code expired, refreshing...", flush=True)
            await qr_login.recreate()
        except SessionPasswordNeededError:
            pwd = getpass.getpass("Two-Step Verification enabled. Enter Telegram 2FA password: ")
            await client.sign_in(password=pwd)
            break

    if os.path.exists(qr_png_path):
        try:
            os.remove(qr_png_path)
        except Exception:
            pass


def main():
    global TG_CLIENT, TG_LOOP
    if not API_ID or not API_HASH:
        raise RuntimeError("TG_API_ID and TG_API_HASH environment variables must be set (get them from https://my.telegram.org).")
    use_qr = ("--qr" in sys.argv) or (os.environ.get("TG_QR_LOGIN") == "1")
    TG_LOOP = asyncio.new_event_loop()
    asyncio.set_event_loop(TG_LOOP)

    TG_CLIENT = TelegramClient(SESSION_NAME, API_ID, API_HASH, loop=TG_LOOP)
    print(f"Connecting to Telegram (session: {SESSION_NAME}.session)...", flush=True)
    if use_qr:
        TG_LOOP.run_until_complete(_qr_login_if_needed(TG_CLIENT))
    else:
        TG_CLIENT.start()
    print(f"Telegram connected! Watching @{BOT_USERNAME}", flush=True)

    server = ThreadingHTTPServer((HOST, PORT), BridgeHandler)
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    print(f"Telegram SMS Bridge listening on http://{HOST}:{PORT}", flush=True)

    try:
        TG_LOOP.run_forever()
    except KeyboardInterrupt:
        print("Shutting down bridge...", flush=True)
        server.shutdown()


if __name__ == "__main__":
    main()
