import os
import time
import json
import random
import re
from datetime import datetime, timezone, timedelta
from playwright.sync_api import sync_playwright

try:
    from ai_responder import generate_ai_reply, ensure_ollama_running
except ImportError:
    generate_ai_reply = None
    ensure_ollama_running = None

try:
    from stealth_config import STEALTH_USER_AGENT, STEALTH_ARGS, apply_stealth_to_context, get_safe_proxy_kwargs
except ImportError:
    STEALTH_USER_AGENT = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    STEALTH_ARGS = ["--disable-blink-features=AutomationControlled"]
    def apply_stealth_to_context(ctx): pass

try:
    from community_variator import format_promo_message
except ImportError:
    def format_promo_message(template, custom_link=None, clean=True):
        if not custom_link: return template
        target = custom_link if custom_link.startswith("http") else f"https://{custom_link}"
        url_pattern = r'(?:https?://[^\s]+)|(?:\b[a-zA-Z0-9.-]+\.(?:com|net|org|io|co|me|ly|gl|link|site|click|info|biz|tv|us|uk|ca|eu|dev|workers\.dev|tg|chat|bio)(?:/[^\s]*)?)'
        if re.search(url_pattern, template):
            return re.sub(url_pattern, lambda m: target, template, count=1)
        return f"{template.rstrip()}\n\n{target}"

try:
    from account_login import handle_x_chat_passcode
except ImportError:
    handle_x_chat_passcode = None

DEFAULT_PROMO_LINKS = [
    "t.me/amypuppies",
    "https://t.me/amypuppies",
    "https://telegram.me/amypuppies"
]

def log(msg):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)

def human_pause(min_s=1.0, max_s=3.0):
    time.sleep(random.uniform(min_s, max_s))

def human_typing(page, selector_or_locator, text, log_fn=None):
    """
    Simulates human typing dynamics into an input element or rich text editor.
    Emulates keystroke flight times, punctuation pauses, and falls back to
    insert_text or fill if special Unicode or layout shifts occur.
    """
    if not text:
        return

    try:
        if isinstance(selector_or_locator, str):
            locator = page.locator(selector_or_locator).first
        else:
            locator = selector_or_locator

        locator.focus()
        try:
            locator.click(force=True)
        except Exception:
            pass
        time.sleep(random.uniform(0.2, 0.5))

        # Clear existing text / draft if present
        try:
            val = ""
            try:
                val = locator.input_value()
            except Exception:
                val = locator.inner_text()
            if val and val.strip():
                locator.press("ControlOrMeta+a")
                locator.press("Backspace")
                time.sleep(random.uniform(0.1, 0.25))
        except Exception:
            pass

        for ch in text:
            try:
                if ch == "\n":
                    page.keyboard.press("Shift+Enter")
                else:
                    locator.press_sequentially(ch, delay=0)
            except Exception:
                try:
                    page.keyboard.insert_text(ch)
                except Exception:
                    pass

            # Keystroke rhythm / latency simulation
            if ch == "\n":
                time.sleep(random.uniform(0.15, 0.35))
            elif ch in (" ", "\t"):
                time.sleep(random.uniform(0.06, 0.16))
            elif ch in (".", "!", "?", ",", ";", ":"):
                time.sleep(random.uniform(0.12, 0.25))
            else:
                time.sleep(random.uniform(0.02, 0.055))
                if random.random() < 0.02:
                    time.sleep(random.uniform(0.15, 0.30))
    except Exception as e:
        if log_fn:
            log_fn(f"Human typing fallback triggered ({e}), applying atomic fill.")
        try:
            if isinstance(selector_or_locator, str):
                page.locator(selector_or_locator).first.fill(text)
            else:
                selector_or_locator.fill(text)
        except Exception:
            pass

def is_session_locked(user_data_dir):
    if not user_data_dir: return False
    lock_file = os.path.join(user_data_dir, "SingletonLock")
    if os.path.islink(lock_file) or os.path.exists(lock_file):
        try:
            target = os.readlink(lock_file)
            parts = target.split("-")
            if len(parts) >= 2:
                pid = int(parts[-1])
                os.kill(pid, 0)
                return True
        except (ProcessLookupError, ValueError, OSError):
            for fname in ["SingletonLock", "SingletonSocket", "SingletonCookie"]:
                fpath = os.path.join(user_data_dir, fname)
                if os.path.lexists(fpath):
                    try: os.remove(fpath)
                    except: pass
            return False
    return False

def process_auto_responder_bg(
    profile, 
    universal_msg, 
    check_priority=True, 
    check_hidden=True, 
    unlock_password="2004", 
    skip_older_than_hours=2.0,
    use_ollama=True,
    ollama_model="llama3.2:3b",
    promo_links=None,
    promo_link=None,
    system_prompt=None
):
    """Auto-replies to messages in Priority and Hidden tabs silently with AI or fallback, reshuffling promo links across chats."""
    import female_profile_vault
    if not female_profile_vault.is_amy_profile(profile):
        log(f"[{profile.get('id')}] Skipping auto-responder: profile is not an 'Amy' account.")
        return None

    user_data_dir = profile.get("user_data_dir")
    
    # Prepare reshuffled promo links pool
    if not promo_links:
        active_links = list(DEFAULT_PROMO_LINKS)
    elif isinstance(promo_links, str):
        active_links = [l.strip() for l in promo_links.splitlines() if l.strip()]
    elif isinstance(promo_links, list) and promo_links:
        active_links = [str(l).strip() for l in promo_links if str(l).strip()]
    else:
        active_links = list(DEFAULT_PROMO_LINKS)
        
    if promo_link and promo_link.strip() and promo_link.strip() not in active_links:
        active_links.insert(0, promo_link.strip())
        
    shuffled_links = list(active_links)
    random.shuffle(shuffled_links)
    link_cursor = 0
    
    with sync_playwright() as p:
        context = None
        if is_session_locked(user_data_dir):
            log(f"Browser locked for {profile['id']}")
            return
            
        try:
            launch_args = list(STEALTH_ARGS)
            launch_kwargs = {
                "user_data_dir": user_data_dir,
                "headless": False,
                "args": launch_args,
                "user_agent": STEALTH_USER_AGENT,
                "permissions": ["camera", "microphone"],
                "viewport": {"width": 1366, "height": 768}
            }
            if os.name == "nt":
                launch_kwargs["channel"] = "chrome"
            elif os.path.exists("/usr/bin/google-chrome-stable"):
                launch_kwargs["executable_path"] = "/usr/bin/google-chrome-stable"
            elif os.path.exists("/usr/bin/google-chrome"):
                launch_kwargs["executable_path"] = "/usr/bin/google-chrome"
            else:
                launch_kwargs["channel"] = "chrome"
                
            try:
                proxy_kw = get_safe_proxy_kwargs()
                launch_kwargs.update(proxy_kw)
                if "proxy" in proxy_kw:
                    log(f"[{profile['id']}] Routing browser via mobile proxy: {proxy_kw['proxy']['server']}")
            except Exception as pe:
                log(f"[{profile['id']}] Proxy check failed: {pe}")
                return
                
            try:
                context = p.chromium.launch_persistent_context(**launch_kwargs)
            except Exception as e_launch:
                if os.name == "nt" and launch_kwargs.get("channel") == "chrome":
                    try:
                        launch_kwargs["channel"] = "msedge"
                        context = p.chromium.launch_persistent_context(**launch_kwargs)
                    except Exception:
                        launch_kwargs.pop("channel", None)
                        context = p.chromium.launch_persistent_context(**launch_kwargs)
                else:
                    raise e_launch
            apply_stealth_to_context(context)
            page = context.new_page()
            try:
                if os.path.exists('global_config.json'):
                    with open('global_config.json', 'r') as __f:
                        if json.load(__f).get('block_videos', False):
                            def smart_route(route):
                                req = route.request
                                r_type = req.resource_type
                                url = req.url.lower()
                                if 'analytics' in url or 'ads-twitter.com' in url: return route.abort()
                                if r_type == 'media' and 'ton.twimg.com' not in url: return route.abort()
                                try: is_chat_page = 'messages' in page.url.lower()
                                except: is_chat_page = False
                                if r_type == 'image' and not is_chat_page:
                                    if 'pbs.twimg.com/media/' in url or 'video.twimg.com' in url or 'ext_tw_video_thumb' in url: return route.abort()
                                Carp = route.continue_()
                            page.route('**/*', smart_route)
            except: pass

            context.set_default_navigation_timeout(60000)
            
            # Ensure session cookies (auth_token & ct0) are injected for newly created profiles
            if profile.get("auth_token"):
                exp = int(time.time()) + 31536000
                try:
                    context.add_cookies([
                        {"name": "auth_token", "value": profile["auth_token"].strip(), "domain": ".x.com", "path": "/", "secure": True, "expires": exp},
                        {"name": "auth_token", "value": profile["auth_token"].strip(), "domain": ".twitter.com", "path": "/", "secure": True, "expires": exp}
                    ])
                    if profile.get("ct0"):
                        context.add_cookies([
                            {"name": "ct0", "value": profile["ct0"].strip(), "domain": ".x.com", "path": "/", "secure": True, "expires": exp},
                            {"name": "ct0", "value": profile["ct0"].strip(), "domain": ".twitter.com", "path": "/", "secure": True, "expires": exp}
                        ])
                except Exception as c_err:
                    log(f"[{profile['id']}] Cookie injection warning: {c_err}")
            
            # Scrape main inbox first to build a whitelist of already-accepted users
            log(f"[{profile['id']}] Scraping main inbox for already-accepted users...")
            page.goto("https://x.com/messages", wait_until="domcontentloaded", timeout=60000)
            human_pause(4.0, 6.0)

            # Solve any passcode / PIN challenge (onboarding or unlock) on main inbox
            if handle_x_chat_passcode:
                try:
                    handle_x_chat_passcode(page, profile.get("id"), passcode=unlock_password, log_fn=log)
                except Exception as pc_err:
                    log(f"[{profile['id']}] Passcode handler note: {pc_err}")
            
            # Check for initial "Create Passcode" / new chat PIN screen
            try:
                create_btn = page.locator("text=Create Passcode, button:has-text('Create Passcode')").first
                if create_btn.is_visible(timeout=15000):
                    log(f"[{profile['id']}] Found Create Passcode screen. Setting chat passcode to {unlock_password}...")
                    create_btn.click()
                    human_pause(2.0, 3.0)
                    
                    pin_input_sel = "input[type='password'], input[inputmode='numeric'], input[maxlength='1'], input[type='text']"
                    try:
                        page.locator(pin_input_sel).first.wait_for(state="visible", timeout=20000)
                    except Exception: pass
                    
                    init_inputs = page.locator(pin_input_sel).all()
                    if len(init_inputs) >= 4:
                        for i in range(4):
                            if i < len(unlock_password):
                                init_inputs[i].click()
                                init_inputs[i].fill(unlock_password[i])
                                human_pause(0.15, 0.25)
                        human_pause(1.5, 2.5)
                        
                        conf_inputs = page.locator(pin_input_sel).all()
                        if len(conf_inputs) >= 4:
                            for i in range(4):
                                if i < len(unlock_password):
                                    conf_inputs[i].click()
                                    conf_inputs[i].fill(unlock_password[i])
                                    human_pause(0.15, 0.25)
                            log(f"[{profile['id']}] Passcode confirmed. Waiting for encryption keypair to settle (up to 30s)...")
                            for _ in range(30):
                                time.sleep(1.0)
                                if "pin" not in page.url or page.locator("text='Rate limit exceeded'").first.is_visible(timeout=100):
                                    break
                            log(f"[{profile['id']}] Passcode {unlock_password} created and confirmed successfully.")
            except Exception as cpe:
                log(f"[{profile['id']}] Create passcode notice: {cpe}")
            
            try:
                pwd_input = page.locator('input[type="password"], input[name="pin"], input[placeholder*="password" i], input[placeholder*="pin" i]').first
                pwd_input.wait_for(state="visible", timeout=3000)
                log(f"[{profile['id']}] Found standard chat lock screen on main inbox. Entering password...")
                pwd_input.fill(unlock_password)
                human_pause(1.5, 3.0)
                page.keyboard.press("Enter")
                human_pause(3.0, 5.0)
            except Exception:
                try:
                    passcode_text = page.locator("text='Enter Passcode', text='Unlock your messages'").first
                    passcode_text.wait_for(state="visible", timeout=20000)
                    log(f"[{profile['id']}] Found Encrypted DM Passcode screen. Typing PIN...")
                    pin_input_sel = "div[data-testid='pin-code-input-container'] input, input[type='password'], input[inputmode='numeric'], input[maxlength='1']"
                    try:
                        page.locator(pin_input_sel).first.wait_for(state="attached", timeout=8000)
                    except: pass
                    pin_inputs = page.locator(pin_input_sel).all()
                    if len(pin_inputs) >= 4:
                        for i in range(4):
                            if i < len(unlock_password):
                                pin_inputs[i].click()
                                pin_inputs[i].fill(unlock_password[i])
                                human_pause(0.15, 0.25)
                    else:
                        box = passcode_text.bounding_box()
                        if box: page.mouse.click(box['x'] + box['width'] / 2, box['y'] + box['height'] + 60)
                        else: page.mouse.click(500, 500)
                        for char in unlock_password:
                            page.keyboard.press(char)
                            human_pause(0.15, 0.25)
                    human_pause(1.0, 2.0)
                    page.keyboard.press("Enter")
                    for _ in range(25):
                        time.sleep(1.0)
                        if "pin" not in page.url or page.locator("text='Message requests'").first.is_visible(timeout=500):
                            break
                except Exception: pass
            
            accepted_users_whitelist = set()
            try:
                page.wait_for_selector('[data-testid^="dm-conversation-item-"], [data-testid^="dm-message-request-item-"], [data-testid="conversation"]', timeout=25000)
                for _ in range(12):
                    main_convos = page.locator('[data-testid^="dm-conversation-item-"], [data-testid^="dm-message-request-item-"], [data-testid="conversation"]')
                    for i in range(main_convos.count()):
                        try:
                            tid = main_convos.nth(i).get_attribute("data-testid")
                            if tid:
                                name = tid.replace("dm-conversation-item-", "").replace("dm-message-request-item-", "")
                            else:
                                name = main_convos.nth(i).inner_text().split('\n')[0].strip()
                            accepted_users_whitelist.add(name)
                        except: pass
                    page.keyboard.press("PageDown")
                    human_pause(1.0, 2.0)
                log(f"[{profile['id']}] Whitelisted {len(accepted_users_whitelist)} users from main inbox.")
            except Exception as e:
                if page.locator('input[autocomplete="username"]').count() > 0 or \
                   page.get_by_text("Verify you are human").count() > 0 or \
                   page.get_by_text("Performing security verification").count() > 0 or \
                   page.locator('#cf-turnstile-response').count() > 0 or \
                   page.locator('text="This website uses a security service"').count() > 0 or \
                   page.get_by_text("Continue with Google").count() > 0:
                    log(f"[{profile['id']}] Account is logged out or blocked by Cloudflare! Aborting.")
                    shot_path = f"debug_inbox_{profile['id']}.png"
                    try: page.screenshot(path=shot_path)
                    except: shot_path = None
                    try:
                        from telegram_notifier import send_challenge_alert
                        send_challenge_alert("Cloudflare / Verification Needed", profile.get("username", profile.get("id")), screenshot_path=shot_path)
                    except Exception: pass
                    with open("login_needed.json", "w") as f:
                        json.dump({"id": profile['id'], "user_data_dir": profile['user_data_dir']}, f)
                    raise Exception("Account requires manual login or Cloudflare bypass.")
                
                log(f"[{profile['id']}] Main inbox is empty or loading took too long. Proceeding...")
                try: page.screenshot(path=f"debug_inbox_{profile['id']}.png")
                except: pass
                
            log(f"[{profile['id']}] Navigating to message requests...")
            page.goto("https://x.com/messages/requests", wait_until="domcontentloaded", timeout=60000)
            human_pause(4.0, 6.0)

            # Solve any passcode / PIN challenge on message requests
            if handle_x_chat_passcode:
                try:
                    handle_x_chat_passcode(page, profile.get("id"), passcode=unlock_password, log_fn=log)
                except Exception as pc_err:
                    log(f"[{profile['id']}] Passcode handler note: {pc_err}")
            
            try:
                pwd_input = page.locator('input[type="password"], input[name="pin"], input[placeholder*="password" i], input[placeholder*="pin" i]').first
                pwd_input.wait_for(state="visible", timeout=3000)
                log(f"[{profile['id']}] Found standard chat lock screen. Entering password...")
                pwd_input.fill(unlock_password)
                human_pause(1.5, 3.0)
                page.keyboard.press("Enter")
                human_pause(3.0, 5.0)
            except Exception:
                try:
                    passcode_text = page.locator("text='Enter Passcode', text='Unlock your messages'").first
                    passcode_text.wait_for(state="visible", timeout=20000)
                    log(f"[{profile['id']}] Found Encrypted DM Passcode screen. Typing PIN...")
                    pin_input_sel = "div[data-testid='pin-code-input-container'] input, input[type='password'], input[inputmode='numeric'], input[maxlength='1']"
                    try:
                        page.locator(pin_input_sel).first.wait_for(state="attached", timeout=8000)
                    except: pass
                    pin_inputs = page.locator(pin_input_sel).all()
                    if len(pin_inputs) >= 4:
                        for i in range(4):
                            if i < len(unlock_password):
                                pin_inputs[i].click()
                                pin_inputs[i].fill(unlock_password[i])
                                human_pause(0.15, 0.25)
                    else:
                        box = passcode_text.bounding_box()
                        if box: page.mouse.click(box['x'] + box['width'] / 2, box['y'] + box['height'] + 60)
                        else: page.mouse.click(500, 500)
                        for char in unlock_password:
                            page.keyboard.press(char)
                            human_pause(0.15, 0.25)
                    human_pause(1.0, 2.0)
                    page.keyboard.press("Enter")
                    for _ in range(25):
                        time.sleep(1.0)
                        if "pin" not in page.url or page.locator("text='Message requests'").first.is_visible(timeout=500):
                            break
                except Exception: pass
            
            tabs_to_check = []
            if check_priority: tabs_to_check.append("Priority")
            if check_hidden: tabs_to_check.append("Hidden")
            
            for tab_name in tabs_to_check:
                log(f"[{profile['id']}] Processing '{tab_name}' tab...")
                try:
                    if tab_name == "Priority":
                        # On /messages/requests, X opens the primary (Priority) list by default.
                        # Look for explicit tab if present, but do not block if absent.
                        p_sel = "[role='tab']:has-text('Priority'):visible, a:has-text('Priority'):visible, span:text-is('Priority'):visible"
                        try:
                            p_tab = page.locator(p_sel).first
                            if p_tab.is_visible(timeout=2000):
                                p_tab.click()
                                human_pause(1.5, 3.0)
                        except Exception:
                            pass
                    elif tab_name == "Hidden":
                        # Target visible 'Other' or 'Hidden' button/tab
                        h_sel = "button[data-testid='dm-message-requests-other-button']:visible, button:has-text('Other'):visible, [role='button']:has-text('Other'):visible, [role='tab']:has-text('Other'):visible, [role='tab']:has-text('Hidden'):visible, a:has-text('Other'):visible"
                        try:
                            h_tab = page.locator(h_sel).first
                            if h_tab.is_visible(timeout=3500):
                                h_tab.click()
                                human_pause(2.0, 4.0)
                            else:
                                log(f"[{profile['id']}] 'Other' requests tab not present on screen. Skipping hidden tab.")
                                continue
                        except Exception as e:
                            log(f"[{profile['id']}] Note accessing 'Other' requests tab: {e}")
                            continue

                    processed_users = set()
                    
                    try:
                        page.wait_for_selector(
                            '[data-testid^="dm-conversation-item-"], [data-testid^="dm-message-request-item-"], [data-testid="conversation"], [data-testid="dm-message-requests-empty"]',
                            timeout=8000
                        )
                    except Exception:
                        pass
                    
                    while True:
                        convos = page.locator('[data-testid^="dm-conversation-item-"], [data-testid^="dm-message-request-item-"], [data-testid="conversation"]')
                        convo_count = convos.count()
                        log(f"[{profile['id']}] Found {convo_count} request item(s) in '{tab_name}' tab.")
                        if convo_count == 0:
                            break
                        
                        target_convo = None
                        current_convo_name = None
                        
                        for i in range(convo_count):
                            convo = convos.nth(i)
                            convo_text = convo.inner_text()
                            
                            tid = convo.get_attribute("data-testid") or ""
                            if tid:
                                c_name = tid.replace("dm-conversation-item-", "").replace("dm-message-request-item-", "")
                            else:
                                c_name = convo_text.split('\n')[0].strip()
                            
                            is_too_old = False
                            time_match = re.search(r'\b(\d+)\s*(s|m|h|d|w|mo|y)\b', convo_text)
                            hours_ago = 0.0
                            if time_match:
                                val = int(time_match.group(1))
                                unit = time_match.group(2)
                                if unit == 's': hours_ago = float(val) / 3600.0
                                elif unit == 'm': hours_ago = float(val) / 60.0
                                elif unit == 'h': hours_ago = float(val)
                                elif unit == 'd': hours_ago = float(val * 24)
                                elif unit == 'w': hours_ago = float(val * 24 * 7)
                                elif unit == 'mo': hours_ago = float(val * 24 * 30)
                                elif unit == 'y': hours_ago = float(val * 24 * 365)
                                if hours_ago > skip_older_than_hours:
                                    is_too_old = True
                            
                            log(f"[{profile['id']}] Request item {i+1}/{convo_count} ({c_name}): raw_time={time_match.group(0) if time_match else 'none'} hours_ago={hours_ago:.2f} is_too_old={is_too_old}")
                            
                            if is_too_old:
                                continue
                            
                            current_convo_name = c_name
                            
                            if current_convo_name not in processed_users:
                                target_convo = convo
                                break
                        
                        if not target_convo:
                            break
                        
                        if current_convo_name in accepted_users_whitelist:
                            log(f"[{profile['id']}] User {current_convo_name} was already present in the main inbox. Skipping reply to prevent duplicates.")
                            processed_users.add(current_convo_name)
                            continue
                            
                        target_convo.click()
                        human_pause(3.0, 5.0)
                        
                        # Double-check: does an Accept button exist on this request?
                        has_accept = False
                        try:
                            accept_btn = page.locator('button:has-text("Accept"), div[role="button"]:has-text("Accept")').first
                            if accept_btn.is_visible(timeout=2000):
                                has_accept = True
                        except Exception: pass
                        
                        if not has_accept:
                            log(f"[{profile['id']}] Conversation is missing 'Accept' button. Skipping {current_convo_name}.")
                            processed_users.add(current_convo_name)
                            page.goto("https://x.com/messages/requests", wait_until="domcontentloaded", timeout=60000)
                            human_pause(3.0, 5.0)
                            if tab_name == "Hidden":
                                try:
                                    h_tab = page.locator(h_sel).first
                                    if h_tab.is_visible(timeout=3500):
                                        h_tab.click()
                                        human_pause(2.0, 4.0)
                                except Exception: pass
                            continue
                        
                        try:
                            accept_btn.click()
                            log(f"[{profile['id']}] Accepted request from {current_convo_name}")
                            human_pause(2.0, 4.0)
                        except Exception as e:
                            log(f"Could not click Accept: {e}")
                            
                        has_user_bubble = False
                        user_media_type = None
                        try:
                            time.sleep(1.2)
                            message_bubbles = page.locator('div[data-testid="messageEntry"], div[data-testid="tweetText"]')
                            for b_idx in range(message_bubbles.count()):
                                bubble = message_bubbles.nth(b_idx)
                                b_text = bubble.inner_text().strip()
                                if b_text and not b_text.startswith("You accepted") and not b_text.startswith("Seen"):
                                    has_user_bubble = True
                                    break
                                
                                # Check for image, sticker, video, or attachment in bubble
                                media_count = bubble.locator('img, video, [data-testid="tweetPhoto"], [data-testid="videoPlayer"], [data-testid="dm_media_attachment"], [aria-label*="Image" i], [aria-label*="Attachment" i], [aria-label*="Sticker" i], [aria-label*="GIF" i]').count()
                                if media_count > 0:
                                    has_user_bubble = True
                                    user_media_type = "photo/sticker/media"
                                    break
                        except Exception:
                            has_user_bubble = True
                            
                        # If still no bubble found, check if the thread itself has any image, video, sticker, or if preview had text
                        if not has_user_bubble:
                            try:
                                thread_media = page.locator('div[data-testid="conversation"] img, div[data-testid="messageEntry"] img, [data-testid="tweetPhoto"], [data-testid="videoPlayer"], [aria-label*="Image" i], [aria-label*="Sticker" i]').count()
                                if thread_media > 0:
                                    has_user_bubble = True
                                    user_media_type = "photo/sticker/media"
                                elif convo_text and len(convo_text.strip()) > 0:
                                    # Request item preview itself confirmed user sent a message
                                    has_user_bubble = True
                            except Exception:
                                has_user_bubble = True

                        if not has_user_bubble:
                            log(f"[{profile['id']}] Empty message thread for {current_convo_name}. Skipping reply.")
                            processed_users.add(current_convo_name)
                            page.goto("https://x.com/messages/requests", wait_until="domcontentloaded", timeout=60000)
                            human_pause(3.0, 5.0)
                            if tab_name == "Hidden":
                                try:
                                    h_tab = page.locator(h_sel).first
                                    if h_tab.is_visible(timeout=3500):
                                        h_tab.click()
                                        human_pause(2.0, 4.0)
                                except Exception: pass
                            continue
                        
                        # Verify we haven't already replied to this user
                        already_replied = False
                        try:
                            my_bubbles = page.locator('div[data-testid="messageEntry"][data-testid*="outgoing"], div[data-testid="tweetText"][data-testid*="outgoing"]')
                            if my_bubbles.count() > 0:
                                already_replied = True
                        except Exception: pass
                        
                        if not already_replied:
                            try:
                                all_textboxes = page.locator('textarea[data-testid="dm-composer-textarea"], div[role="textbox"][data-testid="dmComposerTextInput"], div[role="textbox"]')
                                visible_boxes = []
                                for i in range(all_textboxes.count()):
                                    box = all_textboxes.nth(i)
                                    if box.is_visible():
                                        visible_boxes.append(box)
                                
                                if visible_boxes:
                                    # Pick next reshuffled link for this chat
                                    assigned_link = shuffled_links[link_cursor % len(shuffled_links)]
                                    link_cursor += 1
                                    log(f"[{profile['id']}] Reshuffled link for {current_convo_name} -> {assigned_link}")
                                    
                                    reply_to_send = format_promo_message(universal_msg, assigned_link, clean=True)
                                    
                                    if use_ollama and generate_ai_reply:
                                        incoming_text = ""
                                        try:
                                            bubbles = page.locator('div[data-testid="messageEntry"], div[data-testid="tweetText"]').all_inner_texts()
                                            filtered_bubbles = [b.strip() for b in bubbles if b.strip() and not b.startswith("You accepted") and not b.startswith("Seen")]
                                            if filtered_bubbles:
                                                incoming_text = filtered_bubbles[-1]
                                        except Exception: pass
                                            
                                        if not incoming_text and user_media_type:
                                            incoming_text = f"[User sent a {user_media_type}]"
                                        elif not incoming_text and convo_text:
                                            incoming_text = convo_text
                                            
                                        log(f"[{profile['id']}] Generating Ollama AI reply for incoming message: '{incoming_text[:60]}...'")
                                        ai_reply = generate_ai_reply(
                                            incoming_msg=incoming_text,
                                            promo_link=assigned_link,
                                            model=ollama_model,
                                            custom_prompt=system_prompt
                                        )
                                        if ai_reply and ai_reply.strip():
                                            log(f"[{profile['id']}] AI Reply generated: '{ai_reply}'")
                                            reply_to_send = ai_reply.strip()
                                        else:
                                            log(f"[{profile['id']}] AI generation returned empty -> using universal fallback with link.")
                                            reply_to_send = format_promo_message(universal_msg, assigned_link, clean=True)

                                    editor = visible_boxes[-1]
                                    human_typing(page, editor, reply_to_send, log_fn=log)
                                    human_pause(0.5, 1.0)
                                    editor.press("Space")
                                    editor.press("Backspace")
                                    human_pause(1.5, 3.0)
                                    
                                    try:
                                        send_btn = page.locator('button[data-testid="dm-composer-send-button"], div[data-testid="dmComposerSendButton"], button[aria-label="Send"], div[aria-label="Send"]').last
                                        send_btn.wait_for(state="visible", timeout=8000)
                                        send_btn.click(timeout=8000)
                                    except:
                                        editor.press("Enter")
                                    log(f"[{profile['id']}] Successfully sent reply to {current_convo_name}")
                                    
                                    human_pause(4.0, 6.0)
                                    
                                    try:
                                        if page.get_by_text("Failed to send", ignore_case=True).is_visible(timeout=1000) or \
                                           page.get_by_text("Not sent", ignore_case=True).is_visible(timeout=1000):
                                            log(f"[{profile['id']}] Detected 'Failed to send' message! Rate limit or block likely.")
                                            return "FAILED_TO_SEND"
                                    except: pass
                            except Exception as e:
                                log(f"Error replying to {current_convo_name}: {e}")
                        else:
                            log(f"[{profile['id']}] Already replied to {current_convo_name}. Skipping.")
                        
                        processed_users.add(current_convo_name)
                        page.goto("https://x.com/messages/requests", wait_until="domcontentloaded", timeout=60000)
                        human_pause(3.0, 5.0)
                        
                        if tab_name == "Hidden":
                            try:
                                h_sel = "button[data-testid='dm-message-requests-other-button']:visible, button:has-text('Other'):visible, [role='button']:has-text('Other'):visible, [role='tab']:has-text('Other'):visible, [role='tab']:has-text('Hidden'):visible, a:has-text('Other'):visible"
                                h_tab = page.locator(h_sel).first
                                if h_tab.is_visible(timeout=3500):
                                    h_tab.click()
                                    human_pause(2.0, 4.0)
                            except Exception:
                                log(f"Could not re-select the 'Other' tab. Moving to next.")
                        
                except Exception as e:
                    log(f"Error processing tab {tab_name}: {e}")
                    
        except Exception as e:
            log(f"Auto-responder error: {e}")
        finally:
            try:
                if 'page' in locals() and not page.is_closed():
                    page.close()
            except: pass
            if context:
                try: context.close()
                except: pass

def check_auto_responder():
    if not os.path.exists("auto_responder_config.json"): return
    try:
        with open("auto_responder_config.json", "r") as f:
            content = f.read().strip()
            if not content: return
            cfg = json.loads(content)
    except Exception as e: 
        log(f"Could not read auto responder config: {e}")
        return
    
    if not cfg.get("is_active"): return
    
    max_checks = cfg.get("max_checks", 0)
    checks_completed = cfg.get("checks_completed", 0)
    if max_checks > 0 and checks_completed >= max_checks:
        cfg["is_active"] = False
        with open("auto_responder_config.json", "w") as f:
            json.dump(cfg, f, indent=4)
        log("Auto-responder reached max checks. Deactivating.")
        return
        
    last_checked_iso = cfg.get("last_checked_iso")
    interval = cfg.get("interval_minutes", 60)
    now = datetime.now()
    if last_checked_iso:
        last_checked = datetime.fromisoformat(last_checked_iso)
        if (now - last_checked).total_seconds() < interval * 60:
            return 
            
    log("Running scheduled auto-responder background check...")
    
    if cfg.get("use_ollama", True) and ensure_ollama_running:
        try:
            ensure_ollama_running(log_fn=log)
        except Exception as e:
            log(f"Auto-responder Ollama pre-flight check warning: {e}")
    
    try:
        with open("profiles.json", "r") as f:
            profiles = json.load(f)
    except: return
    
    run_all = cfg.get("run_all", False)
    sel_prof = cfg.get("selected_profile")
    raw_profiles = [p for p in profiles if p.get("status", "Active") == "Active"] if run_all else [p for p in profiles if p["id"] == sel_prof]

    import female_profile_vault
    profiles_to_run = [p for p in raw_profiles if female_profile_vault.is_amy_profile(p)]
    if not profiles_to_run:
        log("Auto-responder: No active 'Amy' profiles found to check. Skipping.")
        return
    
    import concurrent.futures
    failed = False
    
    def process_one(prof):
        try:
            return process_auto_responder_bg(
                prof, 
                cfg.get("universal_msg", ""), 
                cfg.get("check_priority", True), 
                cfg.get("check_hidden", True),
                cfg.get("unlock_password", "2004"),
                cfg.get("skip_older_than_hours", 21.0),
                use_ollama=cfg.get("use_ollama", True),
                ollama_model=cfg.get("ollama_model", "llama3.2:3b"),
                promo_links=cfg.get("promo_links", DEFAULT_PROMO_LINKS),
                promo_link=cfg.get("promo_link", DEFAULT_PROMO_LINKS[0]),
                system_prompt=cfg.get("system_prompt", None)
            )
        except Exception as e:
            log(f"Unhandled exception in process_auto_responder_bg for {prof.get('id')}: {e}")
            return None

    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as executor:
        results = list(executor.map(process_one, profiles_to_run))
        if "FAILED_TO_SEND" in results:
            failed = True
        
    try:
        with open("auto_responder_config.json", "r") as f:
            content = f.read().strip()
            if content:
                latest_cfg = json.loads(content)
                if failed:
                    log("Auto-responder encountered an issue during this run. Retrying at next scheduled interval...")
                    latest_cfg["last_checked_iso"] = now.isoformat()
                else:
                    latest_cfg["is_retry"] = False
                    latest_cfg["last_checked_iso"] = now.isoformat()
                    latest_cfg["checks_completed"] = checks_completed + 1
                    
                # Respect stop request if user turned off is_active while check was running
                if not latest_cfg.get("is_active", True):
                    log("Auto-responder was stopped by user during execution. Preserving inactive status.")
                    latest_cfg["is_active"] = False
                else:
                    max_c = latest_cfg.get("max_checks", 0)
                    cur_c = latest_cfg.get("checks_completed", 0)
                    if max_c > 0 and cur_c >= max_c:
                        latest_cfg["is_active"] = False
                        log("Auto-responder reached max checks. Deactivating.")
                    else:
                        latest_cfg["is_active"] = True

                with open("auto_responder_config.json", "w") as f:
                    json.dump(latest_cfg, f, indent=4)
    except Exception as e:
        log(f"Could not update auto responder config: {e}")
