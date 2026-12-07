import os
import time
import subprocess

# Ensure virtual display :99 is active and route all browser rendering to it (Linux only)
if os.name != "nt":
    try:
        res = subprocess.run(["pgrep", "-f", "Xvfb :99"], capture_output=True, text=True)
        if not res.stdout.strip():
            subprocess.Popen(["Xvfb", ":99", "-screen", "0", "1920x1080x24", "-ac", "+extension", "GLX", "+render", "-noreset"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            time.sleep(1)
    except Exception: pass
    os.environ["DISPLAY"] = ":99"

import re
import url_tracker
import community_variator
import json
import concurrent.futures
import threading

history_lock = threading.Lock()
UNWANTED_COMMUNITIES = {"show more", "suggested", "the design sphere", "apple", "speed gang", "yrg community", "r3ntismo.", "come here cream"}
import random
from datetime import datetime
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError
from playwright_stealth import Stealth
from auto_responder_bg import check_auto_responder

def safe_launch_persistent_context(p, **launch_kw):
    """Launches persistent context with resilient fallback across Windows and Linux."""
    if os.name == "nt":
        if "channel" not in launch_kw and "executable_path" not in launch_kw:
            launch_kw["channel"] = "chrome"
    else:
        if "channel" not in launch_kw and "executable_path" not in launch_kw:
            if os.path.exists("/usr/bin/google-chrome-stable"):
                launch_kw["executable_path"] = "/usr/bin/google-chrome-stable"
            elif os.path.exists("/usr/bin/google-chrome"):
                launch_kw["executable_path"] = "/usr/bin/google-chrome"
            else:
                launch_kw["channel"] = "chrome"

    try:
        return p.chromium.launch_persistent_context(**launch_kw)
    except Exception as e_launch:
        if os.name == "nt" and launch_kw.get("channel") == "chrome":
            try:
                kw_edge = dict(launch_kw)
                kw_edge["channel"] = "msedge"
                return p.chromium.launch_persistent_context(**kw_edge)
            except Exception:
                kw_def = dict(launch_kw)
                kw_def.pop("channel", None)
                kw_def.pop("executable_path", None)
                return p.chromium.launch_persistent_context(**kw_def)
        elif launch_kw.get("channel") or launch_kw.get("executable_path"):
            kw_def = dict(launch_kw)
            kw_def.pop("channel", None)
            kw_def.pop("executable_path", None)
            return p.chromium.launch_persistent_context(**kw_def)
        raise e_launch

def log(msg):
    line = f"[{datetime.now().strftime('%H:%M:%S')}] {msg}"
    print(line, flush=True)

def can_post_to_community(p_id, comm_url, max_daily_posts):
    if max_daily_posts <= 0: return True
    if comm_url and "communities/" in str(comm_url):
        comm_url = f"/i/communities/{str(comm_url).split('communities/')[-1].split('?')[0].strip('/')}"
    history_file = "daily_post_history.json"
    history = {}
    if os.path.exists(history_file):
        try:
            with open(history_file, "r") as f:
                history = json.load(f)
        except: pass
    
    from datetime import timedelta
    now = datetime.now()
    cutoff = now - timedelta(days=1)
    
    if p_id not in history: return True
    timestamps = history[p_id].get(comm_url, [])
    valid_count = sum(1 for ts in timestamps if datetime.fromisoformat(ts) > cutoff)
    return valid_count < max_daily_posts

def is_community_on_cooldown(p_id, comm_url, cooldown_hours=0.5):
    # Cooldown restriction disabled per user request
    return False

def record_community_post(p_id, comm_url):
    if comm_url and "communities/" in str(comm_url):
        comm_url = f"/i/communities/{str(comm_url).split('communities/')[-1].split('?')[0].strip('/')}"
    history_file = "daily_post_history.json"
    with history_lock:
        history = {}
        if os.path.exists(history_file):
            try:
                with open(history_file, "r") as f:
                    history = json.load(f)
            except: pass
        
        if p_id not in history: history[p_id] = {}
        if comm_url not in history[p_id]: history[p_id][comm_url] = []
        
        history[p_id][comm_url].append(datetime.now().isoformat())
        with open(history_file, "w") as f:
            json.dump(history, f)

def set_worker_active_job(job_id, scheduled_dt):
    try:
        with open("worker_state.json", "w") as wf:
            json.dump({
                "active_job_id": job_id,
                "scheduled_datetime": scheduled_dt,
                "started_at": datetime.now().isoformat()
            }, wf, indent=4)
    except Exception:
        pass

def clear_worker_active_job():
    try:
        if os.path.exists("worker_state.json"):
            os.remove("worker_state.json")
    except Exception:
        pass

def is_session_locked(user_data_dir):
    lock_file = os.path.join(user_data_dir, "SingletonLock")
    if os.path.lexists(lock_file):
        try:
            target = os.readlink(lock_file)
            parts = target.rsplit('-', 1)
            if len(parts) == 2:
                pid = int(parts[1])
                try:
                    os.kill(pid, 0)
                    return True # Process is still alive and locked
                except OSError:
                    # Process is dead, safe to remove lock
                    pass
            # If we reach here, process is dead or we couldn't parse PID
            try:
                os.remove(lock_file)
                cookie_file = os.path.join(user_data_dir, "SingletonCookie")
                if os.path.lexists(cookie_file):
                    os.remove(cookie_file)
            except: pass
            return False
        except Exception as e:
            log(f"Warning: Could not parse lock file, forcing removal: {e}")
            try:
                os.remove(lock_file)
            except: pass
            return False
    return False


def human_typing(page, selector, text):
    element = page.locator(selector).first
    element.focus()
    element.click(force=True)
    time.sleep(random.uniform(0.5, 1.5))
    for char in text:
        try:
            page.keyboard.press(char)
        except Exception:
            # Fallback for unrecognized characters (like smart quotes)
            page.keyboard.insert_text(char)
            
        if char in [" ", ",", ".", "!", "?", "\n"]:
            time.sleep(random.uniform(0.2, 0.6))
        else:
            time.sleep(random.uniform(0.03, 0.15))

def is_url_in_text(expected_url, text):
    """
    Checks if an expected URL or its domain/path is present in text.
    Twitter often strips https:// or shortens URLs in composer display.
    """
    if not expected_url:
        return True
    if not text:
        return False
    if expected_url in text:
        return True
    no_proto = re.sub(r'^https?://', '', expected_url).rstrip('/')
    if no_proto and no_proto in text:
        return True
    try:
        from urllib.parse import urlparse
        p = urlparse(expected_url)
        domain_path = f"{p.netloc}{p.path}".rstrip('/')
        if domain_path and domain_path in text:
            return True
        if p.netloc and p.netloc in text:
            return True
    except Exception:
        pass
    return False

def type_into_composer(page, composer, text, log_fn=print):
    """
    Robustly types text into Twitter's Draft.js / Lexical composer.
    Ensures:
    1. Resolves the actual editable element inside the composer container if needed.
    2. Any existing draft text is safely cleared via ControlOrMeta+a -> Backspace.
    3. Multiline text is split and inserted line-by-line using page.keyboard.insert_text()
       with Shift+Enter so Draft.js properly creates paragraph blocks without mangling.
    4. Triggers React/Draft.js synthetic state update via Space + Backspace.
    5. Dismisses any typeahead/mention/hashtag dropdown popup (Escape).
    6. Verifies text was entered, with fallback to document.execCommand if needed.
    """
    if not text:
        return

    # 1. Resolve actual editable element if composer is a wrapper
    editable = composer
    try:
        inner_box = composer.locator('div[role="textbox"][contenteditable="true"], div[role="textbox"], div[contenteditable="true"], .public-DraftEditor-content').first
        if inner_box.count() > 0 and inner_box.is_visible(timeout=500):
            editable = inner_box
    except Exception:
        pass

    try:
        editable.scroll_into_view_if_needed(timeout=2000)
    except Exception:
        pass

    try:
        editable.click(force=True)
    except Exception:
        try:
            composer.click(force=True)
        except Exception:
            pass
    time.sleep(0.3)

    # 2. Clear any previous content or placeholder safely
    try:
        page.keyboard.press("ControlOrMeta+a")
        time.sleep(0.1)
        page.keyboard.press("Backspace")
        time.sleep(0.2)
    except Exception:
        pass

    # 3. Insert text line by line using keyboard insert_text
    lines = text.split("\n")
    for i, line in enumerate(lines):
        if line:
            page.keyboard.insert_text(line)
        if i < len(lines) - 1:
            page.keyboard.press("Shift+Enter")
            time.sleep(0.08)

    # 4. Trigger Draft.js state change handler to sync React state
    try:
        page.keyboard.press("Space")
        page.keyboard.press("Backspace")
        time.sleep(0.4)
    except Exception:
        pass

    # 5. Dismiss any autocomplete/typeahead dropdowns (e.g. #hashtags, @mentions)
    try:
        typeahead = page.locator('div[data-testid="typeaheadDropdown"], div[role="listbox"]')
        if typeahead.count() > 0 and typeahead.first.is_visible():
            page.keyboard.press("Escape")
            time.sleep(0.2)
    except Exception:
        pass

    # 6. Fallback verification
    try:
        current_val = editable.inner_text().strip()
        if not current_val and text.strip():
            log_fn("Draft editor text empty after typing, applying fallback insert...")
            try:
                editable.fill(text)
            except Exception:
                page.evaluate("""([el, val]) => {
                    el.focus();
                    document.execCommand('selectAll', false, null);
                    document.execCommand('insertText', false, val);
                }""", [editable.element_handle(), text])
            time.sleep(0.5)
    except Exception as check_err:
        log_fn(f"Note during composer verification: {check_err}")

def pin_current_tweet(page, profile_id, posted_tweet_id=None, published_post_url=None, log_fn=print):
    """
    Pins the specified or current tweet to the user's profile timeline,
    and saves the URL into pinned_posts.json for reference and self-quoting.
    """
    try:
        log_fn(f"[{profile_id}] Initiating 'Pin to your profile' on tweet...")
        # Ensure we are on the tweet status page
        if "/status/" not in page.url:
            target_url = published_post_url or (f"https://x.com/i/status/{posted_tweet_id}" if posted_tweet_id else None)
            if target_url:
                log_fn(f"[{profile_id}] Navigating to tweet status URL: {target_url}")
                page.goto(target_url, wait_until="domcontentloaded", timeout=30000)
                time.sleep(2.5)

        # Scroll to top of status page
        page.evaluate("window.scrollTo(0, 0)")
        time.sleep(1.2)

        # Locate caret / More menu button on the tweet
        caret = page.locator('article[data-testid="tweet"] button[data-testid="caret"], article[data-testid="tweet"] div[data-testid="caret"], button[aria-label="More"]').first
        if not caret.is_visible(timeout=5000):
            caret = page.locator('button[data-testid="caret"], div[data-testid="caret"]').first

        if caret.is_visible(timeout=5000):
            caret.click(force=True)
            time.sleep(1.0)

            pin_btn = page.locator('div[role="menuitem"]:has-text("Pin to your profile"), div[role="menuitem"]:has-text("Pin to profile"), [data-testid="pin"]').first
            if pin_btn.is_visible(timeout=4000):
                pin_btn.click(force=True)
                time.sleep(1.2)

                confirm_btn = page.locator('button[data-testid="confirmationSheetConfirm"], div[role="dialog"] button:has-text("Pin")').first
                if confirm_btn.is_visible(timeout=4000):
                    confirm_btn.click(force=True)
                    time.sleep(2.0)
                    log_fn(f"[{profile_id}] SUCCESS: Post pinned to profile timeline!")
                else:
                    log_fn(f"[{profile_id}] Confirmation dialog button not found.")
            else:
                log_fn(f"[{profile_id}] 'Pin to your profile' not in menu (post may already be pinned).")
        else:
            log_fn(f"[{profile_id}] Tweet caret button not found.")

        # Record pinned post URL in pinned_posts.json
        final_url = published_post_url or page.url
        if "/status/" in final_url:
            pinned_file = "pinned_posts.json"
            pinned_data = {}
            if os.path.exists(pinned_file):
                try:
                    with open(pinned_file, "r") as pf:
                        pinned_data = json.load(pf)
                except Exception:
                    pinned_data = {}
            pinned_data[profile_id] = final_url
            with open(pinned_file, "w") as pf:
                json.dump(pinned_data, pf, indent=4)
            log_fn(f"[{profile_id}] Saved pinned URL in pinned_posts.json: {final_url}")
            return True
    except Exception as e:
        log_fn(f"[{profile_id}] Note during tweet pin: {e}")
    return False

def _restore_profile_cookies(context, profile, user_data_dir):
    """Restores state.json cookies plus auth_token/ct0 from the profile record into context."""
    try:
        if user_data_dir:
            state_path = os.path.join(user_data_dir, "state.json")
            if os.path.exists(state_path):
                with open(state_path, "r", encoding="utf-8") as sf:
                    s_data = json.load(sf)
                    if isinstance(s_data, dict) and s_data.get("cookies"):
                        from import_account import normalize_cookies_for_playwright
                        norm_cookies, _, _ = normalize_cookies_for_playwright(s_data["cookies"])
                        if norm_cookies:
                            context.add_cookies(norm_cookies)
    except Exception as state_err:
        log(f"[{profile.get('id', 'unknown')}] state.json cookie restore note: {state_err}")

    exp = int(time.time()) + 31536000
    cookie_list = []
    if profile.get("auth_token") and str(profile["auth_token"]).strip():
        tok = str(profile["auth_token"]).strip()
        cookie_list.extend([
            {"name": "auth_token", "value": tok, "domain": ".x.com", "path": "/", "secure": True, "expires": exp},
            {"name": "auth_token", "value": tok, "domain": ".twitter.com", "path": "/", "secure": True, "expires": exp},
        ])
    if profile.get("ct0") and str(profile["ct0"]).strip():
        ct0_val = str(profile["ct0"]).strip()
        cookie_list.extend([
            {"name": "ct0", "value": ct0_val, "domain": ".x.com", "path": "/", "secure": True, "expires": exp},
            {"name": "ct0", "value": ct0_val, "domain": ".twitter.com", "path": "/", "secure": True, "expires": exp},
        ])
    if cookie_list:
        try:
            context.add_cookies(cookie_list)
        except Exception as c_err:
            log(f"[{profile.get('id', 'unknown')}] Cookie injection warning: {c_err}")

def process_profile(profile, user_tweet_text, uploaded_media_path=None, selected_group_url=None, comment_text=None, return_post_url=False, target_community_name=None, dismiss_quote_card=False, pin_to_profile=False, clean_links=False):
    user_data_dir = profile.get("user_data_dir")
    published_post_url = None
    posted_tweet_id = None
    
    with sync_playwright() as p:
        context = None
        if is_session_locked(user_data_dir):
            log(f"Browser locked for {profile['id']}")
            return False
            
        try:
            launch_kw = {
                "user_data_dir": user_data_dir,
                "headless": False,
                "args": [
                    "--disable-blink-features=AutomationControlled", "--enable-unsafe-webgpu", "--ignore-gpu-blocklist", "--enable-features=Vulkan", "--use-angle=swiftshader", "--use-vulkan=swiftshader", "--use-gl=swiftshader",
                    "--disable-infobars",
                    "--disable-features=Translate",
                    "--disable-sync"
                ],
                "viewport": {"width": random.choice([1366, 1440, 1920, 1536]), "height": random.choice([768, 900, 1080, 864])},
                "ignore_default_args": ["--enable-automation"],
                "permissions": ["camera", "microphone"],
                "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            }
            context = safe_launch_persistent_context(p, **launch_kw)
            context.add_init_script("Object.defineProperty(navigator, 'webdriver', { get: () => undefined }); Object.defineProperty(navigator, 'gpu', { get: () => undefined }); Object.defineProperty(navigator, 'platform', { get: () => 'Win32' }); Object.defineProperty(navigator, 'deviceMemory', { get: () => 8 }); Object.defineProperty(navigator, 'hardwareConcurrency', { get: () => 8 });")
            _restore_profile_cookies(context, profile, user_data_dir)
            page = context.new_page()
            try:
                if os.path.exists('global_config.json'):
                    with open('global_config.json', 'r', encoding='utf-8') as __f:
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
                                route.continue_()
                            page.route('**/*', smart_route)
            except Exception:
                pass

            pass  # Stealth removed to fix Prelude crash
            context.set_default_navigation_timeout(60000)
            
            if selected_group_url and "communities/" in selected_group_url:
                comm_id = selected_group_url.split("communities/")[-1].split("?")[0].strip("/")
                selected_group_url = f"/i/communities/{comm_id}"
            
            if selected_group_url and selected_group_url.startswith("/i/communities/"):
                page_loaded = False
                for attempt in range(3):
                    try:
                        time.sleep(random.uniform(1.0, 5.0)) # Stagger network requests
                        log(f"[{profile['id']}] Navigating to community (Attempt {attempt+1}/3)...")
                        
                        if attempt > 0:
                            page.reload(wait_until="domcontentloaded", timeout=60000)
                        else:
                            page.goto(f"https://x.com{selected_group_url}", wait_until="domcontentloaded", timeout=60000, referer="https://x.com/home")
                        
                        # Explicitly Wait for the X Logo to Disappear
                        try:
                            page.wait_for_selector('div[aria-label^="Loading"]', state='hidden', timeout=30000)
                            # Wait for title to update from default 'X' or notification count '(n) X'
                            page.wait_for_function('() => !/^(\\(\\d+\\+?\\)\\s*)?X$/.test(document.title.trim())', timeout=20000)
                        except:
                            pass
                            
                        # Check for Cloudflare challenge, giving time to auto-resolve
                        time.sleep(2.0)
                        temp_title = page.title()
                        clean_temp_title = re.sub(r'^\(\d+\+?\)\s*', '', temp_title).strip()
                        if "Just a moment" in clean_temp_title or "Attention Required" in clean_temp_title:
                            log(f"[{profile['id']}] Cloudflare challenge detected, waiting up to 15s for automatic resolution...")
                            for _ in range(7):
                                time.sleep(2.0)
                                temp_title = page.title()
                                clean_temp_title = re.sub(r'^\(\d+\+?\)\s*', '', temp_title).strip()
                                if "Just a moment" not in clean_temp_title and "Attention Required" not in clean_temp_title:
                                    log(f"[{profile['id']}] Cloudflare challenge cleared! Page title: '{temp_title}'")
                                    break
                        if "Just a moment" in clean_temp_title or "Attention Required" in clean_temp_title:
                            raise Exception(f"Page stuck on Cloudflare challenge (Title: '{temp_title}')")
                            
                        # Ensure DOM content is attached and ready
                        try:
                            page.locator('main, [data-testid="primaryColumn"], div[data-testid="tweetTextarea_0"], div[role="main"]').first.wait_for(state="attached", timeout=10000)
                        except Exception:
                            pass
                            
                        page_loaded = True
                        break
                    except Exception as e:
                        log(f"[{profile['id']}] Connection error during navigation: {e}")
                        time.sleep(random.uniform(2.0, 4.0))
                
                if not page_loaded:
                    log(f"[{profile['id']}] Failed to load community page after 3 attempts. Aborting.")
                    return False
            else:
                log(f"Invalid community URL: {selected_group_url}")
                return False
            
            time.sleep(random.uniform(3.0, 5.0))
            
            # --- CAPTCHA / HUMAN VERIFICATION CHECK ---
            try:
                # X sometimes redirects to a confirmation page with this text
                if page.locator('text="Let\'s confirm you are a human"').count() > 0 or \
                   page.locator('text="Scan code with a phone camera to continue"').count() > 0 or \
                   page.locator('text="Performing security verification"').count() > 0 or \
                   page.locator('#cf-turnstile-response').count() > 0 or \
                   page.locator('text="This website uses a security service"').count() > 0 or \
                   page.locator('text="Verify you are human"').count() > 0 or \
                   page.locator('text="Confirm you are a human"').count() > 0:
                    log(f"[{profile['id']}] HUMAN VERIFICATION DETECTED!")
                    page.screenshot(path="captcha_alert.png")
                    
                    # Write status file for Streamlit to pick up
                    with open("bot_status.json", "w") as f:
                        json.dump({
                            "status": "captcha_waiting", 
                            "profile": profile['id'],
                            "username": profile.get('username', 'Unknown')
                        }, f)
                    
                    log(f"[{profile['id']}] Pausing for 3 minutes. Please check the UI to scan the QR code...")
                    time.sleep(180) # Wait 3 minutes
                    
                    # Clean up the UI alert
                    if os.path.exists("captcha_alert.png"): os.remove("captcha_alert.png")
                    if os.path.exists("bot_status.json"): os.remove("bot_status.json")
                    
                    # Check if resolved
                    if page.locator('text="Scan code with a phone camera"').count() > 0:
                        log(f"[{profile['id']}] Verification not completed in time. Aborting.")
                        return False
                    else:
                        log(f"[{profile['id']}] Verification successful! Continuing...")
                        page.goto(f"https://x.com{selected_group_url}", wait_until="domcontentloaded", timeout=60000)
                        time.sleep(random.uniform(3.0, 5.0))
            except Exception as e:
                log(f"Error checking captcha: {e}")
            # Check for 18+ sensitive content interstitials, rules, and welcome overlays
            try:
                for dismiss_text in [
                    "View", "Show content", "Show", "Continue", "Proceed", "I understand", "Agree",
                    "Agree and join", "Accept", "Check it out", "Got it", "Yes", "Join community"
                ]:
                    d_btn = page.get_by_role("button", name=dismiss_text, exact=False).first
                    if d_btn.count() > 0 and d_btn.is_visible(timeout=400):
                        d_btn.click(force=True)
                        time.sleep(0.8)
            except Exception: pass

            # 1. Automatically join the community if not a member!
            try:
                already_joined = page.get_by_role("button", name="Joined", exact=False).filter(visible=True).count() > 0
                if not already_joined:
                    join_candidates = page.locator('button:has-text("Join")').all()
                    for b in join_candidates:
                        try:
                            if not b.is_visible(): continue
                            txt = b.inner_text().strip().lower()
                            if "joined" in txt or "pending" in txt or "leave" in txt:
                                continue
                            if txt in ["join", "join community"] or txt.startswith("join "):
                                log(f"[{profile['id']}] Account is not a member. Clicking Join...")
                                time.sleep(random.uniform(0.8, 1.8))
                                b.click(position={"x": random.randint(5, 20), "y": random.randint(5, 15)})
                                time.sleep(random.uniform(2.0, 3.0))

                                agree_btn = page.get_by_role("button", name="Agree and join", exact=False)
                                if agree_btn.count() > 0 and agree_btn.first.is_visible():
                                    agree_btn.first.click()
                                    time.sleep(2)
                                log(f"[{profile['id']}] Reloading community page after joining to sync membership state...")
                                page.reload(wait_until="domcontentloaded", timeout=60000)
                                time.sleep(random.uniform(2.0, 3.0))
                                break
                        except Exception: pass
            except Exception: pass
            
                        # Simulate human mouse movement and scroll
            try:
                page.mouse.move(random.randint(100, 500), random.randint(100, 500), steps=10)
                time.sleep(random.uniform(0.5, 1.5))
                page.mouse.wheel(0, random.randint(200, 500))
                time.sleep(random.uniform(0.5, 1.5))
                page.mouse.wheel(0, -random.randint(100, 300))
            except: pass
            
            log(f"[{profile['id']}] Waiting for community page to stabilize...")
            try:
                page.wait_for_function('() => !/^(\\(\\d+\\+?\\)\\s*)?X$/.test(document.title.trim())', timeout=20000)
            except: pass
            time.sleep(random.uniform(3.0, 5.0))
            
            if target_community_name:
                community_name = target_community_name
            else:
                # Extract community name from page title to force it later
                full_title = page.title()
                raw_name = full_title.split(' / X')[0].replace(' Community', '').strip()
                community_name = re.sub(r'^\(\d+\+?\)\s*', '', raw_name)
                
                # Fallback: if title is still "X", check if there's a community header on the page!
                if community_name == "X" or community_name == "Just a moment..." or not community_name:
                    try:
                        heading = page.locator('div[data-testid="TopNavBar"] h2, h2[role="heading"]').first
                        if heading.is_visible(timeout=5000):
                            h_text = heading.inner_text().strip()
                            if h_text and h_text.lower() != "home" and h_text.lower() != "x":
                                community_name = h_text
                                log(f"[{profile['id']}] Recovered community name from heading: '{community_name}'")
                    except Exception: pass

                if community_name == "X" or community_name == "Just a moment..." or not community_name:
                    log(f"[{profile['id']}] CRITICAL ERROR: Page failed to render community (Title is '{full_title}', URL: '{page.url}'). X.com blocked the request or it crashed. Aborting post.")
                    return False
                
            log(f"[{profile['id']}] Identified community as: {community_name}")
            
            log(f"[{profile['id']}] Triggering compose modal...")
            # Check if any popup / confirmation dialog / 18+ rules banner is blocking and dismiss it
            try:
                for dismiss_text in [
                    "View", "Show content", "Show", "Continue", "Proceed", "I understand", "Agree",
                    "Agree and join", "Accept", "Check it out", "Got it", "Yes", "Join community"
                ]:
                    d_btn = page.get_by_role("button", name=dismiss_text, exact=False).first
                    if d_btn.count() > 0 and d_btn.is_visible(timeout=400):
                        d_btn.click(force=True)
                        time.sleep(0.8)
            except Exception: pass

            compose_btn_selectors = [
                'a[data-testid="SideNav_NewTweet_Button"]',
                'button[data-testid="SideNav_NewTweet_Button"]',
                'a[href="/compose/post"]',
                'div[data-testid="SideNav_NewTweet_Button"]',
                'a[data-testid="FloatingActionButton"]',
                'div[data-testid="FloatingActionButton"]',
                'a[aria-label="Post"]',
                'button[aria-label="Post"]',
                'a[aria-label*="Post" i]',
                'button[aria-label*="Post" i]',
                'div[role="button"][aria-label*="Post" i]'
            ]

            inline_ph_selector = (
                'main div[data-testid="tweetTextarea_0_placeholder"], '
                'div[data-testid="tweetTextarea_0_placeholder"], '
                'main div[role="button"]:has-text("Create a post"), '
                'main div[role="button"]:has-text("What is happening")'
            )
            compose_dlg_selector = (
                'div[role="dialog"]:has(div[data-testid="tweetTextarea_0"]), '
                'div[role="dialog"]:has(button[data-testid="tweetButton"]), '
                'div[role="dialog"]:has(div[aria-label*="audience" i]), '
                'div[role="dialog"]:has(button[aria-label*="audience" i]), '
                'div[role="dialog"]:has([data-testid="audience_selector"])'
            )
            editor_box_selector = 'div[data-testid="tweetTextarea_0"], div[role="textbox"][contenteditable="true"]'

            def _click_inline_placeholder():
                for sel in [
                    'main div[data-testid="tweetTextarea_0_placeholder"]',
                    'div[data-testid="tweetTextarea_0_placeholder"]',
                    'main div[role="button"]:has-text("Create a post")',
                    'main div[role="button"]:has-text("What is happening")',
                ]:
                    try:
                        ph = page.locator(sel).last
                        if ph.count() > 0 and ph.is_visible(timeout=600):
                            ph.click(force=True)
                            time.sleep(1.0)
                            return True
                    except Exception:
                        pass
                return False

            def _trigger_compose_surface():
                # 1. If tweet editor or compose modal is already open, do not re-trigger/toggle it
                try:
                    if page.locator(compose_dlg_selector).first.is_visible(timeout=600):
                        return True
                    if page.locator(editor_box_selector).first.is_visible(timeout=600):
                        return True
                except Exception:
                    pass

                # 2. Try inline composer placeholder on the community page
                if _click_inline_placeholder():
                    try:
                        if page.locator(editor_box_selector).first.is_visible(timeout=1200):
                            return True
                    except Exception:
                        pass

                # 3. Try clicking sidebar / floating compose button
                for sel in compose_btn_selectors:
                    try:
                        c_btn = page.locator(sel).first
                        if c_btn.count() > 0 and c_btn.is_visible(timeout=500):
                            c_btn.click(force=True, timeout=2500)
                            time.sleep(1.8)
                            if page.locator(compose_dlg_selector).first.is_visible(timeout=2000) or page.locator(editor_box_selector).first.is_visible(timeout=1000):
                                return True
                    except Exception:
                        pass

                # 4. Fallback hotkey 'n' only if no dialog/editor is currently open
                try:
                    if not page.locator(compose_dlg_selector).first.is_visible(timeout=400) and not page.locator(editor_box_selector).first.is_visible(timeout=400):
                        page.keyboard.press('n')
                        time.sleep(1.8)
                except Exception:
                    pass

                try:
                    return (
                        page.locator(compose_dlg_selector).first.is_visible(timeout=1500)
                        or page.locator(editor_box_selector).first.is_visible(timeout=1000)
                    )
                except Exception:
                    return False

            for trigger_attempt in range(3):
                if _trigger_compose_surface():
                    break
                time.sleep(1.0)
            
            # FORCE the audience to be the community if it defaulted to Everyone
            try:
                audience_btn_selector = (
                    'div[aria-label*="audience" i], button[aria-label*="audience" i], '
                    'div[role="button"][aria-label*="audience" i], [data-testid="audience_selector"], '
                    'button:has-text("Everyone"), div[role="button"]:has-text("Everyone")'
                )
                item_selector = '[role="menuitem"], [role="menuitemradio"], [role="option"], [data-testid="Dropdown"] div[role="button"], div[role="menu"] div[role="button"], [data-testid="Dropdown"] [role="button"]'
                audience_set_successfully = False
                clean_target = community_name.lower().replace(" community", "").strip() if community_name else ""
                base_name = re.sub(r'^\(\d+\+?\)\s*|\s*\(\d+\+?\)\s*$', '', community_name).strip() if community_name else ""
                clean_base = base_name.lower()
                
                for attempt in range(3):
                    # Wait briefly if compose modal is still animating open
                    modal_dlg = page.locator(compose_dlg_selector).first
                    in_dlg = False
                    try:
                        if modal_dlg.is_visible(timeout=1200):
                            in_dlg = True
                    except Exception:
                        pass

                    # If an unrelated non-compose "Discard post?" dialog appeared, clear it before checking inline/modal
                    if not in_dlg:
                        try:
                            discard_dlg = page.locator('div[role="dialog"]:has(button:has-text("Discard"))').first
                            if discard_dlg.is_visible(timeout=300):
                                discard_dlg.locator('button:has-text("Discard"), div[role="button"]:has-text("Discard")').first.click(force=True)
                                time.sleep(0.8)
                        except Exception:
                            pass

                    # If not in a compose dialog, check if an inline community composer is visible and bound
                    if not in_dlg:
                        is_comm_page = ("/communities/" in page.url and "/suggested" not in page.url) or (selected_group_url and selected_group_url in page.url and "/suggested" not in selected_group_url)
                        has_inline = False
                        try:
                            inline_ed = page.locator(editor_box_selector).first
                            if inline_ed.count() > 0 and inline_ed.is_visible(timeout=800) and page.locator(compose_dlg_selector).count() == 0:
                                has_inline = True
                            elif is_comm_page and _click_inline_placeholder():
                                if inline_ed.count() > 0 and inline_ed.is_visible(timeout=1500):
                                    has_inline = True
                        except Exception:
                            has_inline = False

                        if is_comm_page and has_inline:
                            # Ensure no "Everyone" audience selector sits on the inline composer
                            inline_aud_everyone = False
                            try:
                                main_aud = page.locator('main').locator(audience_btn_selector).first
                                if main_aud.is_visible(timeout=400) and main_aud.inner_text().strip().lower() == "everyone":
                                    inline_aud_everyone = True
                            except Exception:
                                pass
                            if not inline_aud_everyone:
                                log(f"[{profile['id']}] Composing directly via community feed inline composer for '{community_name}'. Audience is intrinsically bound to community.")
                                audience_set_successfully = True
                                break

                    if in_dlg:
                        audience_btn = modal_dlg.locator(audience_btn_selector).first
                    else:
                        audience_btn = page.locator(audience_btn_selector).last
                    try:
                        btn_vis = audience_btn.is_visible(timeout=4000)
                    except Exception:
                        btn_vis = False
                        
                    if btn_vis:
                        current_audience = audience_btn.inner_text().strip()
                        clean_curr = current_audience.lower().replace(" community", "").strip()
                        if clean_target and clean_curr != "everyone" and (clean_target in clean_curr or clean_curr in clean_target or clean_base in clean_curr):
                            log(f"[{profile['id']}] Audience is safely verified as: {current_audience}")
                            audience_set_successfully = True
                            break
                            
                        log(f"[{profile['id']}] Audience is '{current_audience}', but we want '{community_name}'. Attempt {attempt+1}/3 to force community selection...")
                        
                        # 1. Click audience button to open dropdown
                        try:
                            audience_btn.click(timeout=5000)
                        except Exception:
                            audience_btn.click(force=True, timeout=5000)
                        time.sleep(1.0)
                        
                        # 2. Wait for dropdown items to appear
                        menu_appeared = False
                        try:
                            page.locator(item_selector).first.wait_for(state="visible", timeout=4000)
                            menu_appeared = True
                        except Exception: pass
                        
                        # 3. ONLY if menu items did NOT appear, try fallback bounding box click
                        if not menu_appeared:
                            try:
                                box = audience_btn.bounding_box()
                                if box:
                                    page.mouse.click(box["x"] + box["width"]/2, box["y"] + box["height"]/2)
                                    time.sleep(1.0)
                                    page.locator(item_selector).first.wait_for(state="visible", timeout=4000)
                                    menu_appeared = True
                            except Exception: pass
                        
                        # 4. Multi-tier candidate search in open dropdown
                        candidates = []
                        if community_name: candidates.append(community_name)
                        if base_name and base_name != community_name: candidates.append(base_name)
                        if clean_target and clean_target not in candidates: candidates.append(clean_target)
                        
                        target_item = None
                        for cand in candidates:
                            cand_loc = page.locator(item_selector).filter(has_text=re.compile(re.escape(cand), re.IGNORECASE)).first
                            try:
                                if cand_loc.is_visible(timeout=1000):
                                    target_item = cand_loc
                                    break
                            except Exception: pass
                            
                        if not target_item:
                            all_items = page.locator(item_selector).all()
                            for it in all_items:
                                try:
                                    if not it.is_visible(): continue
                                    it_txt = it.inner_text().strip().lower()
                                    if it_txt and (clean_target in it_txt or clean_base in it_txt or it_txt in clean_target):
                                        target_item = it
                                        break
                                except Exception: pass
                                
                        if target_item:
                            try:
                                target_item.wait_for(state="visible", timeout=5000)
                                target_item.click(force=True)
                                time.sleep(random.uniform(1.2, 2.0))
                                
                                # Re-verify button text
                                updated_aud = ""
                                try:
                                    if in_dlg:
                                        check_btn = modal_dlg.locator(audience_btn_selector).first
                                    else:
                                        check_btn = page.locator(audience_btn_selector).last
                                    if check_btn.is_visible(timeout=3000):
                                        updated_aud = check_btn.inner_text().strip()
                                except Exception: pass
                                
                                clean_upd = updated_aud.lower().replace(" community", "").strip()
                                if clean_target and clean_upd != "everyone" and (clean_target in clean_upd or clean_upd in clean_target or clean_base in clean_upd):
                                    log(f"[{profile['id']}] Audience is safely verified as: {updated_aud}")
                                    audience_set_successfully = True
                                    break
                                elif updated_aud:
                                    log(f"[{profile['id']}] Clicked '{community_name}', but audience button still reads: '{updated_aud}'")
                                else:
                                    log(f"[{profile['id']}] Selected '{community_name}' from dropdown.")
                                    audience_set_successfully = True
                                    break
                            except Exception as click_err:
                                log(f"[{profile['id']}] Error clicking menu item for '{community_name}': {click_err}")
                        else:
                            log(f"[{profile['id']}] Could not find '{community_name}' in audience dropdown! (Attempt {attempt+1})")
                            # Close only the dropdown menu (not the compose modal) by clicking the audience button or menu backdrop
                            try:
                                if menu_appeared and page.locator(item_selector).first.is_visible(timeout=400):
                                    audience_btn.click(force=True)
                                    time.sleep(0.5)
                            except Exception:
                                pass
                    else:
                        log(f"[{profile['id']}] Audience button not visible on attempt {attempt+1}/3. Re-checking compose surface...")
                        _trigger_compose_surface()
                        time.sleep(1.5)

                if selected_group_url and not audience_set_successfully:
                    log(f"[{profile['id']}] FAILED to securely set audience to community '{community_name or selected_group_url}' after 3 attempts. Aborting post for safety to prevent posting to main feed.")
                    try:
                        if page.locator(compose_dlg_selector).count() > 0:
                            page.keyboard.press('Escape')
                            time.sleep(0.5)
                            discard_btn = page.locator('button:has-text("Discard"), div[role="button"]:has-text("Discard")').first
                            if discard_btn.is_visible(timeout=500):
                                discard_btn.click(force=True)
                    except Exception: pass
                    return False

            except Exception as e:
                log(f"[{profile['id']}] Audience verification crashed: {e}. Aborting post for safety.")
                try:
                    if page.locator(compose_dlg_selector).count() > 0:
                        page.keyboard.press('Escape')
                except Exception: pass
                return False
                    
            # --- TRACKING & POST CONSTRUCTION ---
            expected_url = ""
            config = url_tracker.get_tracking_config()

            # --- AI CAPTION GENERATION ---
            # If caption is empty or is a placeholder, auto-generate one via Ollama
            if not user_tweet_text or not user_tweet_text.strip():
                try:
                    from ai_responder import generate_ai_caption
                    ai_caption = generate_ai_caption()
                    if ai_caption:
                        log(f"[{profile['id']}] No caption supplied — AI generated: {repr(ai_caption)}")
                        user_tweet_text = ai_caption
                    else:
                        log(f"[{profile['id']}] AI caption returned empty, leaving caption blank.")
                except Exception as caption_err:
                    log(f"[{profile['id']}] AI caption error: {caption_err}")

            if not clean_links:
                if config["enabled"]:
                    if config.get("base_url"):
                        expected_url = url_tracker.build_tracked_url(config["base_url"])
                    user_tweet_text = url_tracker.append_url_to_text(user_tweet_text, expected_url)
            
            user_tweet_text = community_variator.resolve_name_placeholders(user_tweet_text, profile)
                
            log(f"[{profile['id']}] Directing text payload: {repr(user_tweet_text)}...")
            if len(user_tweet_text) > 280:
                log(f"[{profile['id']}] Warning: Post text length ({len(user_tweet_text)}) exceeds 280 characters.")

            # Handle any community rule agreements, age-gates, or popup obstructions before waiting for editor
            try:
                for rule_btn_sel in [
                    'button:has-text("Agree and join")',
                    'button:has-text("Agree")',
                    'button:has-text("Accept")',
                    'button:has-text("Got it")',
                    'button:has-text("Understand")',
                    'button:has-text("Join")',
                    'div[role="button"]:has-text("Agree and join")',
                    'div[role="button"]:has-text("Agree")',
                    'div[role="button"]:has-text("Accept")',
                    'div[role="button"]:has-text("Join")'
                ]:
                    rule_btn = page.locator(rule_btn_sel).first
                    if rule_btn.count() > 0 and rule_btn.is_visible(timeout=500):
                        log(f"[{profile['id']}] Detected community agreement gate, clicking: '{rule_btn_sel}'...")
                        rule_btn.click(force=True)
                        time.sleep(1.0)
                        break
            except Exception: pass

            # --- COMPOSER INTERACTION ---
            editor_selectors = [
                'textarea[placeholder*="happening"]',
                'textarea[aria-label*="happening"]',
                'textarea[data-input-modality]',
                'div[data-testid="tweetTextarea_0"] div[role="textbox"]',
                'div[data-testid="tweetTextarea_0"] [contenteditable="true"]',
                'div[data-testid="tweetTextarea_0"]', 
                'div[role="textbox"][contenteditable="true"]',
                'div[role="textbox"]',
                '.public-DraftEditor-content',
                'div[data-testid="tweetTextarea_0RichTextField"]',
                'div[data-testid="tweetTextarea_0RichTextInputContainer"]'
            ]
            combined_editor = ", ".join(editor_selectors)
            try:
                # If editor is not visible yet, actively attempt to reveal it before waiting
                ed_check = page.locator(combined_editor).first
                if ed_check.count() == 0 or not ed_check.is_visible(timeout=1500):
                    log(f"[{profile['id']}] Editor not immediately visible, actively activating composer...")
                    _trigger_compose_surface()

                page.wait_for_selector(combined_editor, state="visible", timeout=15000)
                
                # Check whether we are composing in an overlay dialog or the inline feed composer
                modal_dialog = page.locator(compose_dlg_selector).first
                is_modal = False
                try:
                    if modal_dialog.is_visible(timeout=2000):
                        is_modal = True
                except Exception:
                    is_modal = False

                if is_modal:
                    composer = modal_dialog.locator('textarea[placeholder*="happening"], textarea, div[data-testid="tweetTextarea_0"] div[role="textbox"], div[data-testid="tweetTextarea_0"] [contenteditable="true"], div[data-testid="tweetTextarea_0"], div[role="textbox"]').first
                else:
                    composer = page.locator('textarea[placeholder*="happening"], textarea, div[data-testid="tweetTextarea_0"] div[role="textbox"], div[data-testid="tweetTextarea_0"] [contenteditable="true"], div[data-testid="tweetTextarea_0"], div[role="textbox"]').first

                if composer.count() == 0:
                    composer = page.locator(combined_editor).first
                    
                # Type into composer safely using keyboard insert_text + Shift+Enter
                type_into_composer(page, composer, user_tweet_text, log_fn=log)
                
                is_video = bool(uploaded_media_path and str(uploaded_media_path).lower().endswith((".mp4", ".mov", ".webm", ".mkv")))
                if uploaded_media_path and os.path.exists(uploaded_media_path):
                    media_type_label = "video" if is_video else "image"
                    log(f"[{profile['id']}] Uploading {media_type_label} media: {uploaded_media_path}")
                    file_input_selectors = 'input[data-testid="fileInput"], input[type="file"][accept*="image"], input[type="file"][accept*="video"], input[type="file"]'
                    if is_modal and modal_dialog.locator(file_input_selectors).count() > 0:
                        file_input = modal_dialog.locator(file_input_selectors).first
                    else:
                        file_input = page.locator(file_input_selectors).last
                    if file_input.count() > 0:
                        try:
                            file_input.set_input_files(uploaded_media_path, timeout=12000)
                        except Exception as file_err:
                            log(f"[{profile['id']}] Primary file_input set failed ({file_err}), attempting fallback...")
                            page.set_input_files(file_input_selectors, uploaded_media_path, timeout=10000)
                        # Wait for media preview / attachment to confirm upload completed
                        try:
                            preview_wait_ms = 45000 if is_video else 15000
                            media_preview = page.locator('div[data-testid="attachments"], button[aria-label="Remove media"], [data-testid="mediaPreview"]')
                            media_preview.first.wait_for(state="visible", timeout=preview_wait_ms)
                            log(f"[{profile['id']}] {media_type_label.capitalize()} preview verified.")
                        except Exception:
                            log(f"[{profile['id']}] Media preview wait timed out, continuing...")
                        
                        # If video, wait for transcode/upload progress bar to finish
                        if is_video:
                            try:
                                prog_bar = page.locator('div[role="progressbar"], div[data-testid="mediaProgressBar"]')
                                if prog_bar.count() > 0 and prog_bar.first.is_visible():
                                    log(f"[{profile['id']}] Waiting for video processing progress bar...")
                                    prog_bar.first.wait_for(state="detached", timeout=35000)
                            except Exception:
                                pass
                        page.wait_for_timeout(3000 if not is_video else 5000)
                    else:
                        log(f"[{profile['id']}] Warning: Media input field not found.")
                
                entered_text = composer.inner_text()
                if expected_url and not is_url_in_text(expected_url, entered_text):
                    has_card = page.locator('div[data-testid="card.wrapper"], div[data-testid="card.layoutSmall.detail"], div[data-testid="card.layoutLarge.detail"]').count() > 0
                    if not has_card:
                        log(f"[{profile['id']}] Notice: Expected URL not found directly in composer text. Appending URL...")
                        try:
                            page.keyboard.press("End")
                            page.keyboard.press("Enter")
                            page.keyboard.insert_text(expected_url)
                            page.keyboard.press("Space")
                            time.sleep(0.5)
                        except Exception as app_err:
                            log(f"[{profile['id']}] URL append note: {app_err}")
                    else:
                        log(f"[{profile['id']}] Verified: Link card preview attached.")
                    
            except Exception as e:
                log(f"Composer interaction failed: {e}")
                return False

            # --- CONFIGURABLE DELAY & VALIDATION ---
            delay_ms = min(config.get("posting_delay_ms", 4000), 15000)
            log(f"[{profile['id']}] Waiting {delay_ms}ms for preview processing...")
            page.wait_for_timeout(delay_ms)
            
            final_text = composer.inner_text()
            if expected_url and not is_url_in_text(expected_url, final_text):
                has_card = page.locator('div[data-testid="card.wrapper"]').count() > 0
                if has_card:
                    log(f"[{profile['id']}] Verified: URL rendered as rich card preview.")
                else:
                    log(f"[{profile['id']}] Notice: Composer text format adjusted by Twitter, proceeding with post.")

            if dismiss_quote_card:
                log(f"[{profile['id']}] Checking for quote card preview to dismiss...")
                try:
                    for _ in range(3):
                        dismiss_btn = page.locator('button[aria-label*="Dismiss"], button[aria-label*="Remove card"], button[aria-label*="Remove link preview"], div[role="button"][aria-label*="Dismiss"], div[role="button"][aria-label*="Remove card"], [data-testid="card.remove"], [data-testid="removeCard"], div[data-testid="card.wrapper"] button').first
                        if dismiss_btn.count() > 0 and dismiss_btn.is_visible():
                            dismiss_btn.click(force=True)
                            log(f"[{profile['id']}] Dismissed quote card preview. Publishing as direct clickable link.")
                            time.sleep(1.0)
                            break
                        time.sleep(0.5)
                except Exception as d_err:
                    log(f"[{profile['id']}] Card dismiss note: {d_err}")

            log(f"[{profile['id']}] Submitting post...")
            posted_tweet_id = None
            published_post_url = None
            post_timeout_ms = config.get("post_timeout_ms", 15000)
            if 'is_video' in locals() and is_video:
                post_timeout_ms = max(post_timeout_ms, 45000)
            
            def _log_uncertain():
                from datetime import datetime, timezone
                try:
                    history_file = "uncertain_posts.json"
                    with open(history_file, "a+") as f:
                        try:
                            import fcntl
                            fcntl.flock(f, fcntl.LOCK_EX)
                        except Exception:
                            try:
                                import msvcrt
                                f.seek(0)
                                msvcrt.locking(f.fileno(), msvcrt.LK_LOCK, 1)
                            except Exception: pass
                        f.seek(0)
                        file_content = f.read()
                        history = json.loads(file_content) if file_content.strip() else []
                        history.append({"profile": profile['id'], "time": datetime.now(timezone.utc).isoformat(), "text": user_tweet_text})
                        f.seek(0)
                        f.truncate()
                        json.dump(history, f)
                        f.flush()
                        os.fsync(f.fileno())
                        try:
                            import fcntl
                            fcntl.flock(f, fcntl.LOCK_UN)
                        except Exception:
                            try:
                                import msvcrt
                                f.seek(0)
                                msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
                            except Exception: pass
                except Exception: pass

            response_text = None
            
            # Re-locate the post button within the active composer context
            post_button_selectors = 'button[data-testid="tweetButton"], button[data-testid="tweetButtonInline"], div[data-testid="tweetButton"], button:has-text("Post"), button[data-slot="xds-button"]:has-text("Post")'
            if is_modal:
                post_btn = modal_dialog.locator(post_button_selectors).first
            else:
                post_btn = page.locator('button[data-testid="tweetButtonInline"], button[data-testid="tweetButton"], button:has-text("Post")').first
            if post_btn.count() == 0:
                post_btn = page.locator(post_button_selectors).last

            # Wait for the button to be active/enabled (wait longer for videos requiring transcode/upload)
            max_btn_wait = 45 if ('is_video' in locals() and is_video) else 12
            for wait_s in range(max_btn_wait):
                try:
                    is_dis = post_btn.is_disabled()
                    aria_dis = post_btn.get_attribute("aria-disabled")
                    if not is_dis and aria_dis != "true":
                        break
                    if ('is_video' in locals() and is_video) and wait_s % 5 == 0 and wait_s > 0:
                        log(f"[{profile['id']}] Waiting for video processing/button enablement... ({wait_s}s)")
                except Exception: pass
                time.sleep(1)

            # Attempt 1: Click the Post button
            try:
                with page.expect_response(lambda response: "CreateTweet" in response.url, timeout=post_timeout_ms) as response_info:
                    post_btn.click(position={"x": random.randint(10, 40), "y": random.randint(5, 15)}, force=True)
                response_text = response_info.value.text()
            except Exception as click_err:
                log(f"[{profile['id']}] Click submission did not intercept CreateTweet ({click_err}). Retrying via Control+Enter hotkey...")
                # Attempt 2: Focus the composer and press Control+Enter
                try:
                    composer.focus()
                    with page.expect_response(lambda response: "CreateTweet" in response.url, timeout=post_timeout_ms) as response_info:
                        page.keyboard.press("Control+Enter")
                    response_text = response_info.value.text()
                except Exception as hotkey_err:
                    log(f"[{profile['id']}] Hotkey submission also timed out: {hotkey_err}")

            if response_text:
                log(f"[{profile['id']}] Intercepted CreateTweet response (first 200 chars): {response_text[:200]}")
                try:
                    data = json.loads(response_text)
                    if "errors" in data and not data.get("data", {}).get("create_tweet"):
                        err_items = data.get("errors", [])
                        err_msg = err_items[0].get("message", "API Error") if err_items else "Unknown error"
                        err_code = err_items[0].get("code", "") if err_items else ""
                        log(f"[{profile['id']}] CreateTweet rejected by X: {err_msg} (code: {err_code})")
                        if str(err_code) == "37" or "notsuspended" in err_msg.lower() or "suspended" in err_msg.lower():
                            log(f"[{profile['id']}] Account confirmed SUSPENDED by X API (code 37). Auto-flagging as Suspended.")
                            try:
                                with open("profiles.json", "r") as pf:
                                    all_p = json.load(pf)
                                for p_item in all_p:
                                    if p_item.get("id") == profile.get("id"):
                                        p_item["status"] = "Suspended"
                                with open("profiles.json", "w") as pf:
                                    json.dump(all_p, pf, indent=4)
                            except Exception as pe:
                                log(f"[{profile['id']}] Note updating profile status: {pe}")
                        raise Exception(f"CreateTweet error: {err_msg} ({err_code})")
                        
                    tweet_result = data.get("data", {}).get("create_tweet", {}).get("tweet_results", {}).get("result", {})
                    if tweet_result.get("__typename") == "TweetWithVisibilityResults":
                        tweet_result = tweet_result.get("tweet", {})
                    posted_tweet_id = tweet_result.get("rest_id") or tweet_result.get("legacy", {}).get("id_str")
                except Exception as parse_e:
                    if "CreateTweet error:" in str(parse_e):
                        raise parse_e
                    posted_tweet_id = None
                
                if not posted_tweet_id:
                    m = re.search(r'"legacy"\s*:\s*\{.*?"id_str"\s*:\s*"(\d+)"', response_text)
                    if m:
                        posted_tweet_id = m.group(1)
                    else:
                        m_ids = re.findall(r'"rest_id"\s*:\s*"(\d+)"', response_text)
                        if m_ids:
                            posted_tweet_id = m_ids[-1]

            if not posted_tweet_id:
                time.sleep(2)
                try:
                    toast_link = page.locator('div[data-testid="toast"] a[href*="/status/"]').first
                    if toast_link.is_visible(timeout=5000):
                        t_href = toast_link.get_attribute("href")
                        if t_href:
                            published_post_url = f"https://x.com{t_href}" if t_href.startswith("/") else t_href
                            m = re.search(r'/status/(\d+)', published_post_url)
                            if m: posted_tweet_id = m.group(1)
                            log(f"[{profile['id']}] Recovered tweet from toast notification: {published_post_url}")
                except Exception: pass

            if not posted_tweet_id and not published_post_url:
                # Fallback: check destination feed (community feed if target_url, or user profile)
                try:
                    twitter_handle = profile.get("username", "").strip()
                    if target_url:
                        check_url = f"https://x.com{target_url}" if target_url.startswith("/") else target_url
                    else:
                        check_url = f"https://x.com/{twitter_handle}" if twitter_handle else None
                    if check_url:
                        page.goto(check_url, wait_until="domcontentloaded")
                        time.sleep(3)
                        recent_tweet = page.locator('article[data-testid="tweet"] a[href*="/status/"]').first
                        if recent_tweet.count() > 0:
                            r_href = recent_tweet.get_attribute("href")
                            if r_href:
                                published_post_url = f"https://x.com{r_href}" if r_href.startswith("/") else r_href
                                m = re.search(r'/status/(\d+)', published_post_url)
                                if m: posted_tweet_id = m.group(1)
                                log(f"[{profile['id']}] Recovered tweet from feed: {published_post_url}")
                except Exception: pass

            if not posted_tweet_id and not published_post_url:
                log(f"[{profile['id']}] Submission timed out. Outcome is uncertain. Post may have been published.")
                _log_uncertain()
                return "UNCERTAIN"
                    
            time.sleep(random.uniform(4.0, 6.5))
            log(f"[{profile['id']}] Content published! (Intercepted ID: {posted_tweet_id or 'Unknown'})")
            
            published_post_url = None
            if posted_tweet_id:
                uname = profile.get("username", "").strip()
                if uname:
                    published_post_url = f"https://x.com/{uname}/status/{posted_tweet_id}"
                else:
                    published_post_url = f"https://x.com/i/status/{posted_tweet_id}"
            else:
                try:
                    toast_link = page.locator('div[data-testid="toast"] a[href*="/status/"]').first
                    if toast_link.is_visible(timeout=5000):
                        t_href = toast_link.get_attribute("href")
                        if t_href:
                            published_post_url = f"https://x.com{t_href}" if t_href.startswith("/") else t_href
                except Exception:
                    pass

            if comment_text:
                all_comments = [c.strip() for c in re.split(r'---+|--', comment_text) if c.strip()]
                comments_to_post = all_comments[:7] if all_comments else []
                    
                if comments_to_post:
                    log(f"[{profile['id']}] Waiting for post to appear to add {len(comments_to_post)} comment(s)...")
                    
                    expected_post_url = None
                    
                    try:
                        try:
                            try:
                                page.locator('button:has-text("Got it"), button:has-text("Got It")').first.click(timeout=3000)
                                time.sleep(1)
                            except:
                                pass
                            
                            toast_link = page.locator('div[data-testid="toast"] a[href*="/status/"]').first
                            toast_link.wait_for(state="visible", timeout=8000)
                            
                            # Grab URL from toast
                            toast_href = toast_link.get_attribute("href")
                            if toast_href:
                                expected_post_url = toast_href
                                
                            toast_link.click(force=True)
                            
                        except Exception:
                            log(f"[{profile['id']}] Toast not found.")
                            
                            # Fallback 1: Use the intercepted network ID!
                            if posted_tweet_id:
                                log(f"[{profile['id']}] Using intercepted Tweet ID to navigate directly...")
                                try:
                                    twitter_handle = page.locator('a[data-testid="AppTabBar_Profile_Link"]').first.get_attribute('href')
                                    expected_post_url = f"{twitter_handle}/status/{posted_tweet_id}"
                                except Exception as profile_e:
                                    log(f"Failed to get handle: {profile_e}")
                                    expected_post_url = f"/x/status/{posted_tweet_id}"
                                page.goto(f"https://x.com{expected_post_url}", referer="https://x.com/home", wait_until="domcontentloaded")
                                
                            # Fallback 2: The original profile scraping method
                            else:
                                log(f"[{profile['id']}] Navigating to Profile as a last resort...")
                                try:
                                    page.wait_for_timeout(2000)
                                    profile_tab = page.locator('a[data-testid="AppTabBar_Profile_Link"]').first
                                    profile_href = profile_tab.get_attribute('href')

                                    if "compose/post" in page.url or page.locator('div[data-testid="tweetTextarea_0"]').count() > 0:
                                        log(f"[{profile['id']}] Post seems to have failed (compose modal still open). Skipping comments.")
                                        page.keyboard.press("Escape")
                                        page.wait_for_timeout(1000)
                                        page.keyboard.press("Escape")
                                        raise Exception("Post failed to send. Modal was still open.")

                                    profile_tab.click(force=True)
                                    
                                    page.wait_for_url(f"**{profile_href}**", timeout=10000)
                                    page.wait_for_selector('article[data-testid="tweet"]', state="visible", timeout=15000)
                                    page.wait_for_timeout(3000) 
                                    
                                    first_tweet = page.locator(f'article[data-testid="tweet"] a[href*="{profile_href}/status/"]').first
                                    
                                    if first_tweet.count() == 0:
                                        page.reload(wait_until="domcontentloaded")
                                        page.wait_for_selector('article[data-testid="tweet"]', state="visible", timeout=15000)
                                        page.wait_for_timeout(3000)
                                        first_tweet = page.locator(f'article[data-testid="tweet"] a[href*="{profile_href}/status/"]').first
                                    
                                    first_tweet.wait_for(state="visible", timeout=10000)
                                    expected_post_url = first_tweet.get_attribute("href")
                                    first_tweet.click(force=True)
                                    
                                except Exception as inner_e:
                                    log(f"[{profile['id']}] Could not locate our post in profile feed: {inner_e}")
                                    raise Exception("Aborting comment: could not navigate to post status page.")
                        
                        # --- THE ULTIMATE FIX: Wait for the URL to actually change! ---
                        try:
                            if posted_tweet_id:
                                page.wait_for_url(f"**/{posted_tweet_id}**", timeout=15000)
                            elif expected_post_url:
                                page.wait_for_url(f"**{expected_post_url}**", timeout=15000)
                            else:
                                page.wait_for_url("**/status/**", timeout=15000)
                        except Exception:
                            log(f"[{profile['id']}] Warning: URL wait timed out. Checking current URL...")
                            
                        # Quick check for 404 error text
                        if "this page doesn" in page.content().lower() or page.locator('text="Hmm...this page doesn’t exist."').count() > 0:
                            raise Exception(f"Post not found (404 page). The extracted Tweet ID {posted_tweet_id} was incorrect. Aborting comment.")
                            
                        if "/status/" not in page.url:
                            raise Exception(f"Failed to navigate to the post. Current URL: {page.url}. Aborting comment to prevent main feed spam.")
                            
                        time.sleep(random.uniform(2.0, 4.0))
                        
                        # Scroll down to reveal the reply box (Twitter lazy-loads it below the fold)
                        page.evaluate("window.scrollTo(0, 600)")
                        time.sleep(2)
                        
                        reply_editor_selectors = [
                            'div[data-testid="tweetTextarea_0"] div[role="textbox"]',
                            'div[data-testid="tweetTextarea_0"] [contenteditable="true"]',
                            'div[role="textbox"]',
                            'div[contenteditable="true"]',
                            '.public-DraftEditor-content'
                        ]
                        
                        for idx, c_text in enumerate(comments_to_post):
                            # --- FAILSAFE URL CHECK ---
                            if "/status/" not in page.url:
                                log(f"[{profile['id']}] Alert: Navigated away from post status page to {page.url}! Aborting remaining comments to prevent main feed spam.")
                                break
                                
                            # Dismiss any open dialogs / upsell modals from previous reply
                            try:
                                page.keyboard.press("Escape")
                                time.sleep(0.5)
                                maybe_later = page.locator('button:has-text("Maybe later"), button[aria-label="Close"]').first
                                if maybe_later.count() > 0 and maybe_later.is_visible():
                                    maybe_later.click()
                                    time.sleep(0.5)
                            except Exception:
                                pass
                                
                            # Locate the actual editable textbox
                            reply_area = page.locator(", ".join(reply_editor_selectors)).first
                            try:
                                reply_area.wait_for(state="visible", timeout=10000)
                            except Exception:
                                page.evaluate("window.scrollTo(0, 1000)")
                                time.sleep(1.5)
                                reply_area = page.locator(", ".join(reply_editor_selectors)).first
                                reply_area.wait_for(state="visible", timeout=8000)
                                
                            reply_area.click()
                            time.sleep(0.5)
                            
                            # Insert text into the editor and ensure React state syncs
                            page.keyboard.insert_text(c_text)
                            page.keyboard.press("Space")
                            page.keyboard.press("Backspace")
                            time.sleep(1.0)
                            
                            reply_btn = page.locator('button[data-testid="tweetButtonInline"]').first
                            def _is_btn_clickable(btn):
                                try:
                                    return not btn.is_disabled() and btn.get_attribute("aria-disabled") != "true"
                                except Exception:
                                    return False

                            btn_ready = False
                            for _ in range(10):
                                if _is_btn_clickable(reply_btn):
                                    btn_ready = True
                                    break
                                time.sleep(0.5)
                                
                            comment_success = False
                            try:
                                with page.expect_response(lambda r: "CreateTweet" in r.url, timeout=12000) as resp:
                                    if btn_ready:
                                        try:
                                            reply_btn.click(timeout=4000, position={"x": random.randint(10, 30), "y": random.randint(5, 15)})
                                        except Exception:
                                            reply_btn.click(force=True, timeout=3000)
                                    else:
                                        reply_area.focus()
                                        page.keyboard.press("Control+Enter")
                                        
                                if resp.value.status == 200:
                                    comment_success = True
                                    log(f"[{profile['id']}] Comment {idx+1}/{len(comments_to_post)} published successfully.")
                            except Exception as c_err:
                                log(f"[{profile['id']}] Comment {idx+1} network wait error: {c_err}")
                                
                            time.sleep(random.uniform(2.5, 4.0))
                            # Dismiss any post-reply upsell modal
                            try:
                                page.keyboard.press("Escape")
                            except Exception:
                                pass
                    except Exception as e:
                        try: page.screenshot(path=f"debug_comments_{profile['id']}.png")
                        except: pass
                        log(f"[{profile['id']}] Could not add comments: {e} (Screenshot saved to debug_comments_{profile['id']}.png)")

            if not published_post_url and "/status/" in page.url:
                published_post_url = page.url

            if pin_to_profile:
                try:
                    pin_current_tweet(page, profile['id'], posted_tweet_id=posted_tweet_id, published_post_url=published_post_url, log_fn=log)
                except Exception as pin_e:
                    log(f"[{profile['id']}] Error during pin attempt: {pin_e}")

            time.sleep(random.uniform(3.0, 5.0))
            if return_post_url:
                return published_post_url or False
            return True if (posted_tweet_id or published_post_url) else False
            
        except Exception as e:
            log(f"Browser launch error: {e}")
            return False
        finally:
            try:
                if 'page' in locals() and not page.is_closed():
                    page.close()
            except: pass
            if context: 
                try: context.close()
                except: pass

def record_lead_post_to_pool(lead_post_url, lead_id, max_pool=7):
    """
    Maintains a rolling pool of up to max_pool active lead posts (FIFO).
    Deduplicates URLs and synchronizes with latest_lead_post.json.
    """
    pool_file = "lead_posts_pool.json"
    latest_file = "latest_lead_post.json"
    try:
        pool = []
        if os.path.exists(pool_file):
            try:
                with open(pool_file, "r") as pf:
                    loaded = json.load(pf)
                    if isinstance(loaded, list):
                        pool = loaded
            except Exception:
                pool = []
        elif os.path.exists(latest_file):
            try:
                with open(latest_file, "r") as lf:
                    old_latest = json.load(lf)
                    if isinstance(old_latest, dict) and old_latest.get("post_url"):
                        pool = [old_latest]
            except Exception:
                pool = []

        new_entry = {
            "post_url": lead_post_url,
            "lead_account": lead_id,
            "timestamp": datetime.now().isoformat()
        }

        # Deduplicate: remove if already exists, insert fresh at index 0
        pool = [p for p in pool if isinstance(p, dict) and p.get("post_url") != lead_post_url]
        pool.insert(0, new_entry)
        pool = pool[:max_pool]

        with open(pool_file, "w") as pf:
            json.dump(pool, pf, indent=4)
        log(f"Updated lead_posts_pool.json ({len(pool)}/{max_pool} active posts). Newest: {lead_post_url}")

        with open(latest_file, "w") as lf:
            json.dump(new_entry, lf, indent=4)
    except Exception as e:
        log(f"Warning updating lead post pool: {e}")

def get_lead_posts_pool():
    """Returns list of active lead post dicts from lead_posts_pool.json, falling back to latest_lead_post.json."""
    pool_file = "lead_posts_pool.json"
    latest_file = "latest_lead_post.json"
    pool = []
    if os.path.exists(pool_file):
        try:
            with open(pool_file, "r") as pf:
                loaded = json.load(pf)
                if isinstance(loaded, list):
                    pool = [p for p in loaded if isinstance(p, dict) and p.get("post_url", "").startswith("http")]
        except Exception: pass
    if not pool and os.path.exists(latest_file):
        try:
            with open(latest_file, "r") as lf:
                loaded = json.load(lf)
                if isinstance(loaded, dict) and loaded.get("post_url", "").startswith("http"):
                    pool = [loaded]
        except Exception: pass
    return pool

def engage_with_lead_post(profile, lead_url, action_type="repost_like", reply_text=None):
    """
    Safely engages with the lead post natively on X.
    action_type: 'repost_like' (Repost + Like + Bookmark), 'bookmark_like' (Bookmark + Like), or 'reply_like' (Reply + Like)
    """
    user_data_dir = profile.get("user_data_dir")
    with sync_playwright() as p:
        if is_session_locked(user_data_dir):
            log(f"[{profile['id']}] Browser locked, skipping native engagement.")
            return False
            
        context = None
        try:
            launch_kw = {
                "user_data_dir": user_data_dir,
                "headless": False,
                "args": [
                    "--disable-blink-features=AutomationControlled", "--enable-unsafe-webgpu", "--ignore-gpu-blocklist", "--enable-features=Vulkan", "--use-angle=swiftshader", "--use-vulkan=swiftshader", "--use-gl=swiftshader",
                    "--disable-infobars",
                    "--disable-features=Translate",
                    "--disable-sync"
                ],
                "viewport": {"width": random.choice([1366, 1440, 1920, 1536]), "height": random.choice([768, 900, 1080, 864])},
                "ignore_default_args": ["--enable-automation"],
                "permissions": ["camera", "microphone"],
                "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            }
            context = safe_launch_persistent_context(p, **launch_kw)
            context.add_init_script("Object.defineProperty(navigator, 'webdriver', { get: () => undefined }); Object.defineProperty(navigator, 'gpu', { get: () => undefined }); Object.defineProperty(navigator, 'platform', { get: () => 'Win32' }); Object.defineProperty(navigator, 'deviceMemory', { get: () => 8 }); Object.defineProperty(navigator, 'hardwareConcurrency', { get: () => 8 });")
            
            _restore_profile_cookies(context, profile, user_data_dir)
                
            page = context.new_page()
            try:
                if os.path.exists('global_config.json'):
                    with open('global_config.json', 'r', encoding='utf-8') as __f:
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
                                route.continue_()
                            page.route('**/*', smart_route)
            except Exception:
                pass
            context.set_default_navigation_timeout(45000)
            
            log(f"[{profile['id']}] Navigating to lead post for native engagement...")
            page.goto(lead_url, wait_until="domcontentloaded", timeout=45000)
            time.sleep(random.uniform(3.0, 5.0))
            
            # Dismiss any sensitivity warning, adult content, or rule modals
            try:
                for btn_text in ["View", "Show", "Accept", "I understand", "Got it", "Agree", "Dismiss"]:
                    w_btn = page.locator(f'button:has-text("{btn_text}")').first
                    if w_btn.is_visible(timeout=800):
                        w_btn.click(force=True)
                        time.sleep(1.0)
            except Exception: pass
            
            try:
                page.wait_for_selector('article[data-testid="tweet"]', timeout=20000)
            except Exception:
                log(f"[{profile['id']}] Warning: Tweet container not detected, attempting actions anyway...")

            # Human scroll
            try:
                page.mouse.wheel(0, random.randint(150, 350))
                time.sleep(random.uniform(1.0, 2.0))
            except Exception: pass
            
            main_tweet = page.locator('article[data-testid="tweet"]').first

            # 1. Like the lead post
            try:
                if main_tweet.locator('button[data-testid="unlike"]').count() > 0:
                    log(f"[{profile['id']}] Lead Post is already liked.")
                else:
                    like_btn = main_tweet.locator('button[data-testid="like"]').first
                    if like_btn.is_visible(timeout=3000):
                        like_btn.click(force=True)
                        log(f"[{profile['id']}] Liked Lead Post.")
                        time.sleep(random.uniform(1.2, 2.2))
            except Exception as le:
                log(f"[{profile['id']}] Like action skipped: {le}")

            # 2. Bookmark (if repost_like or bookmark_like)
            if action_type in ("repost_like", "bookmark_like"):
                try:
                    if main_tweet.locator('button[data-testid="removeBookmark"]').count() > 0:
                        log(f"[{profile['id']}] Lead Post is already bookmarked.")
                    else:
                        bm_btn = main_tweet.locator('button[data-testid="bookmark"]').first
                        if bm_btn.is_visible(timeout=3000):
                            bm_btn.click(force=True)
                            log(f"[{profile['id']}] Bookmarked Lead Post.")
                            time.sleep(random.uniform(1.0, 2.0))
                except Exception: pass

                # 3. Repost (Retweet)
                if action_type == "repost_like":
                    try:
                        if main_tweet.locator('button[data-testid="unretweet"]').count() > 0:
                            log(f"[{profile['id']}] Lead Post is already reposted.")
                        else:
                            rt_btn = main_tweet.locator('button[data-testid="retweet"]').first
                            if rt_btn.is_visible(timeout=3000):
                                rt_btn.click(force=True)
                                time.sleep(random.uniform(1.0, 1.8))
                                confirm = page.locator('div[data-testid="retweetConfirm"], [role="menuitem"]:has-text("Repost"), [role="menuitem"]:has-text("Retweet")').first
                                if confirm.is_visible(timeout=3000):
                                    confirm.click(force=True)
                                    log(f"[{profile['id']}] Successfully Reposted (retweeted) Lead Post.")
                                    time.sleep(random.uniform(2.0, 3.5))
                    except Exception as r_err:
                        log(f"[{profile['id']}] Repost action skipped: {r_err}")

            # 4. Reply (Comment)
            elif action_type == "reply_like":
                clean_reply = ""
                if reply_text:
                    clean_reply = re.sub(r'https?://\S+', '', reply_text).replace('{link}', '').replace('{url}', '').strip()
                if not clean_reply:
                    if os.path.exists("booster_reply_comments.json"):
                        try:
                            with open("booster_reply_comments.json", "r") as rf:
                                loaded_reps = json.load(rf)
                                if loaded_reps: clean_reply = random.choice(loaded_reps)
                        except Exception: pass
                if not clean_reply:
                    clean_reply = random.choice([
                        "her link is actually insane lol definitely check it",
                        "the stuff on her link is crazy, totally worth checking",
                        "check the link in her post, trust me",
                        "wait i just clicked the link... you guys are not ready",
                        "so glad i checked her link out, she's amazing",
                        "if you're scrolling by don't miss the link in her post"
                    ])
                try:
                    page.evaluate("window.scrollTo(0, 350)")
                    time.sleep(1.0)
                    reply_box = page.locator('div[data-testid="tweetTextarea_0"]').first
                    if not reply_box.is_visible(timeout=2500):
                        rep_btn = main_tweet.locator('button[data-testid="reply"]').first
                        if rep_btn.is_visible(timeout=2500):
                            rep_btn.click(force=True)
                            time.sleep(random.uniform(1.0, 1.8))
                        reply_box = page.locator('div[data-testid="tweetTextarea_0"]').first

                    if reply_box.is_visible(timeout=5000):
                        type_into_composer(page, reply_box, clean_reply, log_fn=log)
                        time.sleep(random.uniform(1.5, 2.5))
                        reply_btn = page.locator('button[data-testid="tweetButtonInline"], button[data-testid="tweetButton"]').first
                        if reply_btn.is_visible(timeout=3000):
                            reply_btn.click(force=True)
                            log(f"[{profile['id']}] Replied to Lead Post: {repr(clean_reply)}")
                            time.sleep(random.uniform(2.0, 3.5))
                except Exception as c_err:
                    log(f"[{profile['id']}] Reply action skipped: {c_err}")

            return True
        except Exception as e:
            log(f"[{profile['id']}] Native engagement encountered error: {e}")
            return False
        finally:
            if context:
                try: context.close()
                except: pass

def run_worker():
    global UNWANTED_COMMUNITIES
    log("Started background worker...")
    while True:
        try:
            # Check for background auto-responder tasks first
            check_auto_responder()

            # Check for background Threads scheduled tasks
            try:
                import threads_scheduler
                threads_scheduler.check_and_execute_due_threads(log_func=log)
            except Exception as th_err:
                log(f"[Threads Background Error]: {th_err}")

            # Check for newly created accounts pushed from phone via Vercel + Supabase relay
            try:
                import relay_syncer
                relay_syncer.sync_from_relay(log_fn=log)
            except Exception as rs_err:
                log(f"[RelaySync Error]: {rs_err}")
            
            queue = []
            if os.path.exists("scheduled_queue.json"):
                try:
                    with open("scheduled_queue.json", "r") as f:
                        content = f.read().strip()
                        if not content: raise Exception("File temporarily empty")
                        queue = json.loads(content)
                except Exception as read_err:
                    log(f"Warning: Could not read queue file right now (might be actively writing): {read_err}")
                    time.sleep(random.uniform(4.0, 6.5))
                    continue
                
                # Auto-sync active accounts from profiles.json into pending jobs
                try:
                    import queue_syncer
                    queue_syncer.sync_accounts_to_queued_jobs()
                except Exception:
                    pass

                now = datetime.now()
                executed_job_ids = []
                for job in queue:
                    job_time = datetime.fromisoformat(job["scheduled_datetime"])
                    if datetime.now() >= job_time:
                        executed_job_ids.append(job["id"])
                        log(f"Executing job {job['id']} scheduled for {job['scheduled_datetime']}")
                        set_worker_active_job(job["id"], job.get("scheduled_datetime"))
                        
                        # Load data
                        profiles_data = []
                        if os.path.exists("profiles.json"):
                            with open("profiles.json", "r") as f:
                                profiles_data = json.load(f)
                        
                        communities_cache = {}
                        if os.path.exists("communities_cache.json"):
                            with open("communities_cache.json", "r") as f:
                                communities_cache = json.load(f)
                        
                        active_drafts = job.get("active_drafts", {})
                        active_comments = job.get("active_comments", {})
                        pool_selections = job.get("pool_selections", {})
                        bulk_json_drafts = job.get("bulk_json_drafts", [])
                        uploaded_images = job.get("uploaded_images", {})
                        
                        # Get accounts to post to
                        keys_to_process = list(active_drafts.keys()) + (list(communities_cache.keys()) if bulk_json_drafts else [])
                        # Deduplicate while preserving order
                        unique_keys = []
                        for k in keys_to_process:
                            if k not in unique_keys:
                                unique_keys.append(k)

                        if job.get("platform") == "threads" or job.get("job_type") == "threads_post":
                            log(f"--- [Threads Job {job['id']}] Executing Meta Threads post via stealth engine ---")
                            try:
                                import threads_scheduler
                                th_ok, th_msg = threads_scheduler.execute_thread_job_sync(job)
                                log(f"[Threads Job {job['id']}] Result: {th_ok} - {th_msg}")
                            except Exception as th_err:
                                log(f"[Threads Job {job['id']}] Error: {th_err}")
                        elif job.get("job_type") == "lead_booster":
                            lead_id = job.get("lead_account")
                            booster_ids = list(job.get("booster_accounts", []))
                            if not booster_ids:
                                booster_ids = [k for k in unique_keys if k != lead_id]
                            # Auto-enroll any active accounts from profiles_data not in booster_ids
                            for prof in profiles_data:
                                p_id = prof.get("id")
                                p_status = prof.get("status", "Active")
                                if p_id and p_status not in ["Disabled", "Suspended"] and p_id != lead_id:
                                    if p_id not in booster_ids:
                                        booster_ids.append(p_id)
                                        log(f"[Lead + Booster Job {job['id']}] Auto-enrolled newly added account '{p_id}'.")
                                
                            booster_captions = job.get("booster_captions", [])
                            if not booster_captions and os.path.exists("booster_vault_drafts.json"):
                                try:
                                    with open("booster_vault_drafts.json", "r") as bf:
                                        booster_captions = json.load(bf)
                                except Exception:
                                    pass
                            if not booster_captions:
                                booster_captions = ["Check this out:", "Do not miss this!", "Go check this out:"]
                                
                            log(f"--- [Lead + Booster Job {job['id']}] Phase 1: Initiating Lead Account: {lead_id} ---")
                            lead_prof = next((p for p in profiles_data if p["id"] == lead_id), None)
                            lead_post_url = None
                            
                            if lead_prof:
                                lead_pool = pool_selections.get(lead_id, [])
                                lead_comms = communities_cache.get(lead_id, {})
                                lead_target_url = None
                                comm_name_used = "Default"
                                if lead_pool:
                                    clean_pool = [c for c in lead_pool if c.strip().lower() not in UNWANTED_COMMUNITIES] or lead_pool
                                    eligible_lead = [c for c in clean_pool if not is_community_on_cooldown(lead_id, lead_comms.get(c, {}).get("url") if isinstance(lead_comms.get(c), dict) else lead_comms.get(c), cooldown_hours=0.5)]
                                    if not eligible_lead:
                                        log(f"Lead Account {lead_id}: All selected communities on 30m cooldown, using random selection.")
                                        comm_name_used = random.choice(clean_pool)
                                    else:
                                        comm_name_used = random.choice(eligible_lead)
                                    lead_target_url = lead_comms.get(comm_name_used, {}).get("url") if isinstance(lead_comms.get(comm_name_used), dict) else lead_comms.get(comm_name_used)
                                    if lead_target_url and "suggested" in lead_target_url:
                                        lead_target_url = None
                                        
                                lead_draft = active_drafts.get(lead_id, "")
                                lead_comment = active_comments.get(lead_id, "")
                                lead_img = uploaded_images.get(lead_id)
                                
                                log(f"Posting Lead Promo for {lead_id} to '{comm_name_used}'...")
                                lead_result = process_profile(lead_prof, lead_draft, lead_img, lead_target_url, lead_comment, return_post_url=True, target_community_name=comm_name_used)
                                
                                if lead_result and isinstance(lead_result, str) and lead_result.startswith("http"):
                                    lead_post_url = lead_result
                                    if lead_target_url:
                                        record_community_post(lead_id, lead_target_url)
                                    log(f"Lead post SUCCESS! Captured Post Link: {lead_post_url}")
                                    try:
                                        pool_cap = job.get("pool_cap", 7)
                                        record_lead_post_to_pool(lead_post_url, lead_id, max_pool=pool_cap)
                                    except Exception as lf_err:
                                        log(f"Warning saving lead post to pool: {lf_err}")
                                elif lead_result is True or lead_result == "UNCERTAIN":
                                    log(f"Lead post published, but specific URL could not be resolved. Skipping boosters for safety.")
                                else:
                                    log(f"Lead post FAILED for {lead_id}. Aborting booster accounts for safety.")
                            else:
                                log(f"Profile configuration for Lead Account {lead_id} not found. Aborting job.")
                                
                            if lead_post_url:
                                log(f"--- [Lead + Booster Job {job['id']}] Phase 2: Launching {len(booster_ids)} Booster Accounts for {lead_post_url} ---")
                                time.sleep(random.uniform(8.0, 15.0))
                                
                                def process_booster(b_item):
                                    b_idx, b_id = b_item
                                    if b_idx > 0:
                                        stagger_delay = min(b_idx * random.uniform(5.0, 10.0), 30.0)
                                        time.sleep(stagger_delay)
                                        
                                    log(f"Initiating Booster Profile: {b_id}")
                                    b_prof = next((p for p in profiles_data if p["id"] == b_id), None)
                                    if not b_prof: return
                                    
                                    b_pool = pool_selections.get(b_id, [])
                                    if not b_pool:
                                        log(f"No communities selected for booster {b_id}.")
                                        return
                                        
                                    b_comms = communities_cache.get(b_id, {})
                                    
                                    # Filter communities by 30-minute cooldown window
                                    eligible_comms = []
                                    for c_name in b_pool:
                                        if c_name.strip().lower() in UNWANTED_COMMUNITIES:
                                            continue
                                        u = b_comms.get(c_name, {}).get("url") if isinstance(b_comms.get(c_name), dict) else b_comms.get(c_name)
                                        if u and not is_community_on_cooldown(b_id, u, cooldown_hours=0.5):
                                            eligible_comms.append(c_name)
                                            
                                    if not eligible_comms:
                                        log(f"Booster {b_id}: All {len(b_pool)} communities on 30-minute cooldown. Skipping to protect account.")
                                        return
                                        
                                    b_to_post = random.sample(eligible_comms, min(1, len(eligible_comms)))
                                    
                                    raw_caption = random.choice(booster_captions)
                                    if isinstance(raw_caption, dict):
                                        caption_text = raw_caption.get("caption") or raw_caption.get("message", "")
                                        b_comment = raw_caption.get("comments", "")
                                    else:
                                        caption_text = str(raw_caption)
                                        b_comment = ""
                                        
                                    clean_lead_url = lead_post_url.split("?")[0].strip()
                                    if "{link}" in caption_text:
                                        booster_text = caption_text.replace("{link}", clean_lead_url)
                                    elif "{url}" in caption_text:
                                        booster_text = caption_text.replace("{url}", clean_lead_url)
                                    else:
                                        booster_text = f"{caption_text.strip()}\n\n{clean_lead_url}" if caption_text.strip() else clean_lead_url
                                        
                                    for b_comm in b_to_post:
                                        b_target_url = b_comms.get(b_comm, {}).get("url") if isinstance(b_comms.get(b_comm), dict) else b_comms.get(b_comm)
                                        if not b_target_url or "suggested" in b_target_url: continue
                                        
                                        log(f"Booster {b_id} quoting Lead Post into '{b_comm}' (visual card enabled)...")
                                        if not b_comment:
                                            b_comment = job.get("active_comments", {}).get(b_id, "")
                                        if not b_comment:
                                            import string
                                            b_comment = "---".join("".join(random.choices(string.ascii_lowercase, k=5)) for _ in range(14))
                                        b_success = process_profile(b_prof, booster_text, None, b_target_url, b_comment, target_community_name=b_comm, dismiss_quote_card=False)
                                        if b_success:
                                            record_community_post(b_id, b_target_url)
                                        else:
                                            log(f"Booster quote post failed for {b_id} on '{b_comm}'.")
                                            
                                        b_wait = random.randint(15, 30)
                                        log(f"Booster Pacing: Waiting {b_wait}s before next post...")
                                        time.sleep(b_wait)
                                        
                                with concurrent.futures.ThreadPoolExecutor(max_workers=3) as b_executor:
                                    b_executor.map(process_booster, enumerate(booster_ids))
                        elif job.get("job_type") == "lead_post":
                            lead_id = job.get("lead_account")
                            log(f"--- [Lead Post Job {job['id']}] Executing Lead Account: {lead_id} ---")
                            lead_prof = next((p for p in profiles_data if p["id"] == lead_id), None)
                            if lead_prof:
                                lead_pool = pool_selections.get(lead_id, [])
                                lead_comms = communities_cache.get(lead_id, {})
                                lead_target_url = None
                                comm_name_used = "Default"
                                if lead_pool:
                                    clean_pool = [c for c in lead_pool if c.strip().lower() not in UNWANTED_COMMUNITIES] or lead_pool
                                    eligible_lead = [c for c in clean_pool if not is_community_on_cooldown(lead_id, lead_comms.get(c, {}).get("url") if isinstance(lead_comms.get(c), dict) else lead_comms.get(c), cooldown_hours=0.5)]
                                    if not eligible_lead:
                                        log(f"Lead Account {lead_id}: All selected communities on 30m cooldown, using random selection.")
                                        comm_name_used = random.choice(clean_pool)
                                    else:
                                        comm_name_used = random.choice(eligible_lead)
                                    lead_target_url = lead_comms.get(comm_name_used, {}).get("url") if isinstance(lead_comms.get(comm_name_used), dict) else lead_comms.get(comm_name_used)
                                    if lead_target_url and "suggested" in lead_target_url:
                                        lead_target_url = None
                                        
                                lead_draft = active_drafts.get(lead_id, "")
                                lead_comment = active_comments.get(lead_id, "")
                                if not lead_comment:
                                    import string
                                    lead_comment = "---".join("".join(random.choices(string.ascii_lowercase, k=5)) for _ in range(14))
                                lead_img = uploaded_images.get(lead_id)
                                
                                log(f"Posting Lead Promo for {lead_id} to '{comm_name_used}'...")
                                lead_result = process_profile(lead_prof, lead_draft, lead_img, lead_target_url, lead_comment, return_post_url=True, target_community_name=comm_name_used)
                                
                                if lead_result and isinstance(lead_result, str) and lead_result.startswith("http"):
                                    lead_post_url = lead_result
                                    if lead_target_url:
                                        record_community_post(lead_id, lead_target_url)
                                    log(f"Lead post SUCCESS! Captured Post Link: {lead_post_url}")
                                    try:
                                        pool_cap = job.get("pool_cap", 7)
                                        record_lead_post_to_pool(lead_post_url, lead_id, max_pool=pool_cap)
                                    except Exception as lf_err:
                                        log(f"Warning saving lead post to pool: {lf_err}")
                                else:
                                    log(f"Lead post FAILED or did not return URL for {lead_id}.")
                            else:
                                log(f"Profile configuration for Lead Account {lead_id} not found.")

                        elif job.get("job_type") == "booster_post":
                            booster_ids = list(job.get("booster_accounts", []))
                            lead_acct = job.get("lead_account")
                            if not booster_ids:
                                booster_ids = [k for k in unique_keys if k != lead_acct]
                                
                            # Filter out any accounts that were deleted or marked Disabled/Suspended
                            active_map = {p["id"]: p for p in profiles_data if p.get("status") not in ["Disabled", "Suspended"]}
                            booster_ids = [
                                b for b in booster_ids 
                                if b in active_map and b != lead_acct
                            ]
                                
                            # Auto-enroll any active accounts from profiles_data not yet in booster_ids
                            for prof in profiles_data:
                                p_id = prof.get("id")
                                p_status = prof.get("status", "Active")
                                if p_id and p_status not in ["Disabled", "Suspended"] and p_id != lead_acct:
                                    if p_id not in booster_ids:
                                        booster_ids.append(p_id)
                                        log(f"[Booster Job {job['id']}] Auto-enrolled newly added account '{p_id}' into this run.")
                                        if p_id in communities_cache and p_id not in pool_selections:
                                            pool_selections[p_id] = list(communities_cache[p_id].keys())
                                        if "active_comments" in job and p_id not in job["active_comments"]:
                                            import string
                                            job["active_comments"][p_id] = "---".join("".join(random.choices(string.ascii_lowercase, k=5)) for _ in range(14))
                                
                            booster_captions = job.get("booster_captions", [])
                            if not booster_captions and os.path.exists("booster_vault_drafts.json"):
                                try:
                                    with open("booster_vault_drafts.json", "r") as bf:
                                        booster_captions = json.load(bf)
                                except Exception: pass
                            if not booster_captions:
                                booster_captions = ["Check this out:", "Do not miss this!", "Go check this out:"]
                                
                            booster_reply_pool = []
                            if os.path.exists("booster_reply_comments.json"):
                                try:
                                    with open("booster_reply_comments.json", "r") as rf:
                                        booster_reply_pool = json.load(rf)
                                except Exception: pass
                                
                            lead_pool = get_lead_posts_pool()
                            if not lead_pool:
                                log(f"--- [Booster Job {job['id']}] No valid active Lead Posts found in pool! Skipping this booster run. ---")
                            else:
                                newest_lead_url = lead_pool[0]["post_url"]
                                older_lead_posts = lead_pool[1:]
                                pool_summary = f"{len(lead_pool)} active posts in pool"
                                log(f"--- [Booster Job {job['id']}] Executing {len(booster_ids)} Boosters across Rolling Lead Pool ({pool_summary}) ---")
                                for p_idx, p_item in enumerate(lead_pool):
                                    tag = "Newest" if p_idx == 0 else f"Age Rank #{p_idx+1}"
                                    log(f"  - Post #{p_idx+1} [{tag}]: {p_item.get('post_url')}")
                                
                                # --- RELAY WAVE ROTATION & ROLLING POOL ENGAGEMENT ---
                                wave_index = job.get("wave_index", 0)
                                if not wave_index and "_boost_" in job.get("id", ""):
                                    try:
                                        wave_index = int(job["id"].split("_boost_")[-1])
                                    except Exception:
                                        wave_index = 0
                                        
                                num_b = len(booster_ids)
                                quote_cfg = job.get("quote_limit")
                                if quote_cfg and str(quote_cfg).isdigit() and int(quote_cfg) > 0:
                                    quote_limit = min(int(quote_cfg), num_b)
                                else:
                                    # Auto-Scale: Dynamically scales to 40% of active boosters as accounts increase
                                    quote_limit = max(1, int(round(num_b * 0.40)))
                                
                                # Dynamic Repost Limit: Scales to 25% of active boosters
                                repost_limit = max(1, int(round(num_b * 0.25)))
                                
                                # Shift/rotate accounts by (wave_index * quote_limit) so accounts rotate roles across waves!
                                shift = (wave_index * quote_limit) % num_b if num_b > 0 else 0
                                rotated_boosters = booster_ids[shift:] + booster_ids[:shift]
                                
                                # Track communities quoted across waves for the newest lead post
                                lead_comm_history_file = "lead_comm_history.json"
                                lead_comm_history = {}
                                if os.path.exists(lead_comm_history_file):
                                    try:
                                        with open(lead_comm_history_file, "r") as lcf:
                                            lead_comm_history = json.load(lcf)
                                    except Exception: pass
                                already_quoted_for_this_lead = set(lead_comm_history.get(newest_lead_url, []))
                                
                                booster_roles = {}
                                booster_targets = {}
                                booster_labels = {}
                                quote_target_comms = {}
                                used_communities = set()
                                
                                for idx, b_id in enumerate(rotated_boosters):
                                    if idx < quote_limit:
                                        # Tier 1: Quote Cards into distinct communities on the Newest Post
                                        booster_roles[b_id] = "quote"
                                        booster_targets[b_id] = newest_lead_url
                                        booster_labels[b_id] = "Post #1 [Newest]"
                                    elif idx < quote_limit + repost_limit:
                                        # Tier 2: Primary Signal Boosters (Repost + Like + Bookmark) on the Newest Post
                                        booster_roles[b_id] = "repost_like"
                                        booster_targets[b_id] = newest_lead_url
                                        booster_labels[b_id] = "Post #1 [Newest]"
                                    else:
                                        # Tier 3: Evergreen Drip across the Rolling Pool of older posts
                                        if older_lead_posts:
                                            older_offset = (wave_index + idx) % len(older_lead_posts)
                                            target_obj = older_lead_posts[older_offset]
                                            booster_targets[b_id] = target_obj["post_url"]
                                            booster_labels[b_id] = f"Post #{older_offset + 2} [Older]"
                                            booster_roles[b_id] = "bookmark_like" if (idx % 2 == 0) else "reply_like"
                                        else:
                                            booster_roles[b_id] = "reply_like"
                                            booster_targets[b_id] = newest_lead_url
                                            booster_labels[b_id] = "Post #1 [Newest]"

                                # Pre-assign isolated communities for quote boosters
                                for q_id in [b for b, r in booster_roles.items() if r == "quote"]:
                                    q_pool = pool_selections.get(q_id, [])
                                    q_comms = communities_cache.get(q_id, {})
                                    q_eligible = []
                                    for c_name in q_pool:
                                        if c_name.strip().lower() in UNWANTED_COMMUNITIES:
                                            continue
                                        u = q_comms.get(c_name, {}).get("url") if isinstance(q_comms.get(c_name), dict) else q_comms.get(c_name)
                                        if u and "communities/" in str(u):
                                            u = f"/i/communities/{str(u).split('communities/')[-1].split('?')[0].strip('/')}"
                                        if not u or "suggested" in str(u).lower() or not str(u).startswith("/i/communities/"):
                                            continue
                                        if not is_community_on_cooldown(q_id, u, cooldown_hours=0.5):
                                            q_eligible.append((c_name, u))
                                    # Prioritize communities not yet used in this wave AND not yet quoted for newest post
                                    avail = [item for item in q_eligible if item[0] not in used_communities and item[0] not in already_quoted_for_this_lead]
                                    if not avail:
                                        avail = [item for item in q_eligible if item[0] not in used_communities] or q_eligible
                                    if avail:
                                        chosen_name, chosen_url = random.choice(avail)
                                        used_communities.add(chosen_name)
                                        quote_target_comms[q_id] = (chosen_name, chosen_url)
                                
                                log(f"Rolling Pool Engagement Plan (Wave {wave_index+1}): {[f'{b} -> {booster_roles[b]} on {booster_labels[b]}' for b in rotated_boosters]}")

                                def process_booster_item(b_item):
                                    b_idx, b_id = b_item
                                    role = booster_roles.get(b_id, "repost_like")
                                    target_url = booster_targets.get(b_id, newest_lead_url)
                                    target_label = booster_labels.get(b_id, "Post #1")
                                    
                                    if b_idx > 0:
                                        stagger_delay = min(b_idx * random.uniform(8.0, 16.0), 60.0)
                                        time.sleep(stagger_delay)
                                        
                                    log(f"Initiating Booster Profile: {b_id} (Role: {role} on {target_label})")
                                    b_prof = next((p for p in profiles_data if p["id"] == b_id), None)
                                    if not b_prof or b_prof.get("status") in ["Disabled", "Suspended"]: return
                                    
                                    raw_caption = random.choice(booster_captions)
                                    if isinstance(raw_caption, dict):
                                        caption_text = raw_caption.get("caption") or raw_caption.get("message", "")
                                        b_comment = raw_caption.get("comments", "")
                                    else:
                                        caption_text = str(raw_caption)
                                        b_comment = ""
                                        
                                    # Tier 1: Quote Card into isolated Community
                                    if role == "quote":
                                        target_info = quote_target_comms.get(b_id)
                                        if not target_info:
                                            log(f"Booster {b_id}: No eligible community off cooldown. Switching to Repost + Like fallback on {target_label}.")
                                            engage_with_lead_post(b_prof, target_url, action_type="repost_like")
                                            return
                                            
                                        b_comm_name, b_target_url = target_info
                                        clean_lead_url = target_url.split("?")[0].strip()
                                        if "{link}" in caption_text:
                                            booster_text = caption_text.replace("{link}", clean_lead_url)
                                        elif "{url}" in caption_text:
                                            booster_text = caption_text.replace("{url}", clean_lead_url)
                                        else:
                                            booster_text = f"{caption_text.strip()}\n\n{clean_lead_url}" if caption_text.strip() else clean_lead_url
                                            
                                        if not b_comment:
                                            b_comment = job.get("active_comments", {}).get(b_id, "")
                                        if not b_comment:
                                            import string
                                            b_comment = "---".join("".join(random.choices(string.ascii_lowercase, k=5)) for _ in range(14))
                                            
                                        log(f"Booster {b_id} quoting {target_label} into '{b_comm_name}' (visual card enabled)...")
                                        b_success = process_profile(b_prof, booster_text, None, b_target_url, b_comment, target_community_name=b_comm_name, dismiss_quote_card=False)
                                        if b_success:
                                            record_community_post(b_id, b_target_url)
                                            try:
                                                with history_lock:
                                                    cur_hist = {}
                                                    if os.path.exists(lead_comm_history_file):
                                                        try:
                                                            with open(lead_comm_history_file, "r") as lcf: cur_hist = json.load(lcf)
                                                        except Exception: pass
                                                    if target_url not in cur_hist: cur_hist[target_url] = []
                                                    if b_comm_name not in cur_hist[target_url]:
                                                        cur_hist[target_url].append(b_comm_name)
                                                    with open(lead_comm_history_file, "w") as lcf:
                                                        json.dump(cur_hist, lcf, indent=4)
                                            except Exception: pass
                                        else:
                                            log(f"Booster quote post failed for {b_id} on '{b_comm_name}'.")

                                    # Tier 2: Native Repost (Retweet) + Like + Bookmark
                                    elif role == "repost_like":
                                        log(f"Booster {b_id} executing native Repost + Like on {target_label}...")
                                        engage_with_lead_post(b_prof, target_url, action_type="repost_like")

                                    # Tier 3 (Evergreen): Native Bookmark + Like
                                    elif role == "bookmark_like":
                                        log(f"Booster {b_id} executing native Bookmark + Like on {target_label}...")
                                        engage_with_lead_post(b_prof, target_url, action_type="bookmark_like")

                                    # Tier 3 (Evergreen): Native Reply (Comment) + Like
                                    elif role == "reply_like":
                                        reply_msg = random.choice(booster_reply_pool) if booster_reply_pool else caption_text
                                        log(f"Booster {b_id} executing native Reply + Like on {target_label}...")
                                        engage_with_lead_post(b_prof, target_url, action_type="reply_like", reply_text=reply_msg)
                                        
                                    b_wait = random.randint(15, 30)
                                    log(f"Booster Pacing: Waiting {b_wait}s before next post...")
                                    time.sleep(b_wait)
                                    
                                with concurrent.futures.ThreadPoolExecutor(max_workers=3) as b_executor:
                                    b_executor.map(process_booster_item, enumerate(booster_ids))
                        elif job.get("job_type") == "self_quote_pinned":
                            pinned_file = "pinned_posts.json"
                            pinned_map = {}
                            if os.path.exists(pinned_file):
                                try:
                                    with open(pinned_file, "r") as pf: pinned_map = json.load(pf)
                                except Exception: pass
                            
                            active_target_keys = [k for k in unique_keys if k in active_drafts or k in pinned_map]
                            log(f"--- [Self-Quote Pinned Job {job['id']}] Quoting pinned posts into communities for {len(active_target_keys)} accounts ---")
                            
                            quote_captions = job.get("booster_captions", [])
                            if not quote_captions and os.path.exists("booster_vault_drafts.json"):
                                try:
                                    with open("booster_vault_drafts.json", "r") as bf: quote_captions = json.load(bf)
                                except Exception: pass
                            if not quote_captions:
                                quote_captions = ["check this out: {link}", "leaving this here: {link}", "look at this: {link}"]
                                
                            def process_self_quote(item):
                                try:
                                    idx, p_id = item
                                    pinned_url = pinned_map.get(p_id)
                                    if not pinned_url:
                                        log(f"Account {p_id} has no recorded pinned post URL in pinned_posts.json. Skipping self-quote.")
                                        return
                                        
                                    if idx > 0:
                                        time.sleep(min(idx * random.uniform(6.0, 12.0), 30.0))
                                        
                                    prof_data = next((p for p in profiles_data if p["id"] == p_id), None)
                                    if not prof_data:
                                        log(f"Account {p_id}: Profile not found in profiles.json. Skipping.")
                                        return
                                    if prof_data.get("status") in ["Disabled", "Suspended"]:
                                        log(f"Account {p_id}: Profile is {prof_data.get('status')}. Skipping self-quote.")
                                        return
                                    
                                    pool = pool_selections.get(p_id, [])
                                    profile_comms = communities_cache.get(p_id, {})
                                    eligible = []
                                    for c in pool:
                                        if c.strip().lower() in UNWANTED_COMMUNITIES: continue
                                        u = profile_comms.get(c, {}).get("url") if isinstance(profile_comms.get(c), dict) else profile_comms.get(c)
                                        if u and not is_community_on_cooldown(p_id, u, cooldown_hours=0.5):
                                            eligible.append((c, u))
                                            
                                    if not eligible:
                                        log(f"Account {p_id}: No valid communities available in pool. Skipping self-quote.")
                                        return
                                        
                                    targets = eligible[:2] if len(eligible) >= 2 else eligible
                                    chosen_captions = random.sample(quote_captions, min(len(quote_captions), len(targets))) if quote_captions else []
                                    for t_idx, (c_name, c_url) in enumerate(targets):
                                        raw_caption = chosen_captions[t_idx % len(chosen_captions)] if chosen_captions else "Check my pinned post!"
                                        if isinstance(raw_caption, dict):
                                            caption = raw_caption.get("caption") or raw_caption.get("message", "")
                                        else:
                                            caption = str(raw_caption)
                                        clean_p_url = pinned_url.split("?")[0].strip()
                                        if "{link}" in caption:
                                            quote_text = caption.replace("{link}", clean_p_url)
                                        elif "{url}" in caption:
                                            quote_text = caption.replace("{url}", clean_p_url)
                                        else:
                                            quote_text = f"{caption.strip()}\n\n{clean_p_url}"
                                            
                                        import string
                                        cmt = "---".join("".join(random.choices(string.ascii_lowercase, k=5)) for _ in range(7))
                                        log(f"Account {p_id} quoting pinned post into '{c_name}'...")
                                        q_ok = process_profile(prof_data, quote_text, None, c_url, comment_text=cmt, target_community_name=c_name, dismiss_quote_card=False)
                                        if q_ok:
                                            record_community_post(p_id, c_url)
                                        time.sleep(random.randint(12, 25))
                                except Exception as sq_err:
                                    log(f"[{item}] Error in process_self_quote: {sq_err}")
                                        
                            with concurrent.futures.ThreadPoolExecutor(max_workers=3) as executor:
                                list(executor.map(process_self_quote, enumerate(active_target_keys)))
                        else:
                            if job.get("job_type") == "individual_promo":
                                log(f"--- [Individual Promo Job {job['id']}] Executing across {len(active_drafts)} accounts using Lead Promo Vault ---")
                            elif job.get("job_type") == "organic_teaser":
                                log(f"--- [Organic Teaser Job {job['id']}] Executing across {len(active_drafts)} accounts (Link-Less Funnel) ---")
                            def process_account(item):
                                try:
                                    idx, p_id = item
                                    if p_id not in active_drafts and not bulk_json_drafts: return
                                    if idx > 0:
                                        stagger_delay = min(idx * random.uniform(4.0, 7.0), 25.0)
                                        time.sleep(stagger_delay)
                                    
                                    log(f"Initiating Profile: {p_id}")
                                    prof_data = next((p for p in profiles_data if p["id"] == p_id), None)
                                    if not prof_data:
                                        log(f"[{p_id}] Error: Profile not found in profiles.json. Skipping.")
                                        return
                                    if prof_data.get("status") in ["Disabled", "Suspended"]:
                                        log(f"[{p_id}] Skipping disabled/suspended profile.")
                                        return

                                    if job.get("amy_only"):
                                        import female_profile_vault
                                        if not female_profile_vault.is_amy_profile(prof_data):
                                            log(f"[{p_id}] Skipping non-Amy profile for Amy-only job.")
                                            return
                                    
                                    pool = pool_selections.get(p_id, [])
                                    if not pool:
                                        comm_assignments = {}
                                        if os.path.exists("community_assignments.json"):
                                            try:
                                                with open("community_assignments.json", "r") as caf:
                                                    comm_assignments = json.load(caf)
                                            except Exception:
                                                pass
                                        if comm_assignments.get(p_id):
                                            pool = comm_assignments[p_id]
                                        elif p_id in communities_cache and communities_cache[p_id]:
                                            pool = [c for c in communities_cache[p_id].keys() if c.lower() not in ("show more", "suggested")]
                                        if not pool:
                                            log(f"No communities selected for {p_id}.")
                                            return
                                        
                                    profile_comms = communities_cache.get(p_id, {})
                                    eligible_pool = []
                                    for c_name in pool:
                                        if c_name.strip().lower() in UNWANTED_COMMUNITIES:
                                            continue
                                        u = profile_comms.get(c_name, {}).get("url") if isinstance(profile_comms.get(c_name), dict) else profile_comms.get(c_name)
                                        if u and not is_community_on_cooldown(p_id, u, cooldown_hours=0.5):
                                            eligible_pool.append(c_name)
                                            
                                    if not eligible_pool:
                                        log(f"Profile {p_id}: No valid communities available in pool. Skipping.")
                                        return
                                        
                                    to_post = random.sample(eligible_pool, min(2, len(eligible_pool)))
                                    
                                    is_ai_vault_run = bool(
                                        job.get("ai_vault_run")
                                        or (job.get("job_type") == "standard_post" and "_vault_" in str(job.get("id", "")))
                                    )

                                    initial_draft = ""
                                    if is_ai_vault_run:
                                        # --- RECURRING VAULT RUN: Generate AI caption, fall back to drafts ---
                                        try:
                                            from ai_responder import generate_ai_caption
                                            ai_cap = generate_ai_caption()
                                            if ai_cap:
                                                import re
                                                ai_cap = re.sub(r'https?://\S+', '', ai_cap).strip()
                                                log(f"[{p_id}] Vault Run — AI caption generated: {repr(ai_cap)}")
                                                initial_draft = ai_cap
                                            else:
                                                log(f"[{p_id}] AI caption empty, falling back to vault draft.")
                                                initial_draft = active_drafts.get(p_id, "")
                                                if not initial_draft and bulk_json_drafts:
                                                    initial_draft = random.choice(bulk_json_drafts)
                                        except Exception as _cap_err:
                                            log(f"[{p_id}] AI caption error: {_cap_err}. Using vault draft.")
                                            initial_draft = active_drafts.get(p_id, "")
                                            if not initial_draft and bulk_json_drafts:
                                                initial_draft = random.choice(bulk_json_drafts)
                                        if initial_draft:
                                            import re
                                            initial_draft = re.sub(r'https?://\S+', '', initial_draft).strip()
                                    else:
                                        # Use the caption specified for this post/account (or bulk JSON list)
                                        if job.get("job_type") in (None, "", "standard_post") and bulk_json_drafts:
                                            initial_draft = random.choice(bulk_json_drafts)
                                        else:
                                            initial_draft = active_drafts.get(p_id, "")
                                            if not initial_draft and bulk_json_drafts:
                                                initial_draft = random.choice(bulk_json_drafts)
                                        if isinstance(initial_draft, dict):
                                            initial_draft = initial_draft.get("message", "")
                                        if job.get("job_type") == "organic_teaser" and initial_draft:
                                            import re
                                            initial_draft = re.sub(r'https?://\S+', '', initial_draft).strip()
                                    initial_comment = active_comments.get(p_id, "")
                                    if not initial_comment:
                                        import string
                                        initial_comment = "---".join("".join(random.choices(string.ascii_lowercase, k=5)) for _ in range(14))
                                    img_path = uploaded_images.get(p_id)
                                    allow_vault_media_fallback = (
                                        job.get("has_media") is True
                                        or (job.get("has_media") is None and len(uploaded_images) > 0)
                                    )
                                    if not img_path and allow_vault_media_fallback:
                                        j_type = job.get("job_type", "")
                                        j_id_low = str(job.get("id", "")).lower()
                                        if "promo" in j_type or "promo" in j_id_low or "teaser" in j_type or "teaser" in j_id_low:
                                            media_dirs = ["promo_vault_media"]
                                        elif is_ai_vault_run:
                                            media_dirs = ["image_vault"]
                                        else:
                                            media_dirs = ["image_vault", "promo_vault_media"]
                                        m_filter = job.get("media_filter")
                                        vid_exts = (".mp4", ".mov", ".webm", ".mkv")
                                        img_exts = (".jpg", ".jpeg", ".png", ".webp", ".gif")
                                        allowed_exts = vid_exts if m_filter == "videos_only" else (img_exts if m_filter == "images_only" else vid_exts + img_exts)
                                        for md in media_dirs:
                                            if os.path.exists(md):
                                                m_files = [
                                                    os.path.join(md, f) for f in os.listdir(md)
                                                    if os.path.isfile(os.path.join(md, f)) and f.lower().endswith(allowed_exts)
                                                ]
                                                if m_files:
                                                    img_path = random.choice(m_files)
                                                    break
                                    should_pin = bool(job.get("pin_post", False))
                                    
                                    used_drafts_for_profile = set()
                                    used_media_for_profile = set()

                                    for i, comm_name in enumerate(to_post):
                                        target_url = profile_comms.get(comm_name, {}).get("url") if isinstance(profile_comms.get(comm_name), dict) else profile_comms.get(comm_name)
                                        if not target_url or "suggested" in target_url:
                                            log(f"[{p_id}] Skipping '{comm_name}': invalid target community URL '{target_url}'")
                                            continue
                                        
                                        # Select fresh unique copy, unique media, and unique comments for every community post
                                        current_text = community_variator.get_unique_community_draft(p_id, i, initial_draft, job=job, used_drafts=used_drafts_for_profile)
                                        current_media = community_variator.get_unique_community_media(p_id, i, img_path, used_media=used_media_for_profile, job=job)
                                        current_comment = community_variator.get_unique_community_comment(i, initial_comment)
                                        
                                        log(f"Posting to '{comm_name}' (Community #{i+1} - Unique Content Ensured)...")
                                        
                                        clean_mode = (
                                            bool(job.get("clean_links", False))
                                            or is_ai_vault_run
                                            or (job.get("job_type") == "organic_teaser")
                                        )

                                        if is_ai_vault_run:
                                            # Generate a fresh AI caption per community post for Recurring Vault Run
                                            try:
                                                from ai_responder import generate_ai_caption
                                                ai_cap = generate_ai_caption()
                                                if ai_cap:
                                                    import re
                                                    ai_cap = re.sub(r'https?://\S+', '', ai_cap).strip()
                                                    log(f"[{p_id}] Vault Run — per-community AI caption: {repr(ai_cap)}")
                                                    current_text = ai_cap
                                            except Exception as _cap_err:
                                                log(f"[{p_id}] AI caption error (keeping draft text): {_cap_err}")
                                        
                                        success = process_profile(prof_data, current_text, current_media, target_url, current_comment, target_community_name=comm_name, pin_to_profile=(should_pin and i == 0), clean_links=clean_mode)
                                        if success:
                                            record_community_post(p_id, target_url)
                                        else:
                                            log(f"Post failed for {comm_name}, skipping record.")
                                        
                                        wait_time = random.randint(15, 30)
                                        log(f"Pacing: Waiting {wait_time}s before next post...")
                                        time.sleep(wait_time)
                                except Exception as acc_err:
                                    import traceback
                                    log(f"[{p_id}] Error in process_account: {acc_err}\n{traceback.format_exc()}")

                            log(f"Queueing {len(unique_keys)} accounts for concurrent processing...")
                            
                            # Run 3 bots (accounts) simultaneously with staggered start
                            with concurrent.futures.ThreadPoolExecutor(max_workers=3) as executor:
                                list(executor.map(process_account, enumerate(unique_keys)))
                                
                        # 1. Immediately remove completed job from scheduled_queue.json
                        for attempt in range(5):
                            try:
                                with open("scheduled_queue.json", "r") as f:
                                    c = f.read().strip()
                                    if not c: raise Exception("File temporarily empty")
                                    latest_queue = json.loads(c)
                                
                                final_remaining = [j for j in latest_queue if j["id"] != job["id"]]
                                
                                with open("scheduled_queue.json", "w") as f:
                                    json.dump(final_remaining, f, indent=4)
                                log(f"Job {job['id']} completed and removed from queue.")
                                break
                            except Exception as err:
                                if attempt == 4:
                                    log(f"Error updating queue for {job['id']}: {err}")
                                time.sleep(0.5)
                            
                        # 2. Clean up scheduled images for this completed job
                        if "uploaded_images" in job:
                            for img_path in job["uploaded_images"].values():
                                if img_path and os.path.exists(img_path):
                                    try:
                                        os.remove(img_path)
                                        log(f"Cleaned up scheduled image: {img_path}")
                                    except Exception as err:
                                        log(f"Error removing {img_path}: {err}")

                        # 3. Clear active job status
                        clear_worker_active_job()

                        # 4. Break out so while True loop immediately re-evaluates fresh queue from disk
                        break
        except Exception as e:
            log(f"Worker iteration error: {e}")
            
        time.sleep(15)

if __name__ == "__main__":
    run_worker()
