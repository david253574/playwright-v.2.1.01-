import re
import url_tracker
import streamlit as st
st.set_page_config(page_title="Assistive Workspace Dashboard", layout="wide")
import json
import os
import subprocess

# Ensure virtual display :99 is active and route automated browser rendering to it (Linux only)
if os.name != "nt":
    try:
        res = subprocess.run(["pgrep", "-f", "Xvfb :99"], capture_output=True, text=True)
        if not res.stdout.strip():
            subprocess.Popen(["Xvfb", ":99", "-screen", "0", "1920x1080x24", "-ac", "+extension", "GLX", "+render", "-noreset"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception: pass
    os.environ["DISPLAY"] = ":99"

with st.sidebar:
    st.header("Global Settings")
    config_data = {"block_videos": False}
    if os.path.exists("global_config.json"):
        try:
            with open("global_config.json", "r") as _f:
                config_data = json.load(_f)
        except: pass
        
    block_videos = st.toggle("Block Heavy Media & Ads (Saves 80% Data)", value=config_data.get("block_videos", False), help="Blocks MP4 streams, heavy post images, and background trackers to massively save bandwidth while keeping profile pictures to remain stealthy.")
    
    if block_videos != config_data.get("block_videos", False):
        config_data["block_videos"] = block_videos
        with open("global_config.json", "w") as _f:
            json.dump(config_data, _f)

import json
import os
import random
import time
def _get_playwright():
    """Lazy-imports sync_playwright and PlaywrightTimeoutError only when browser automation runs."""
    try:
        from patchright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError
    except ImportError:
        from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError
    return sync_playwright, PlaywrightTimeoutError

import community_variator

def safe_launch_persistent_context(p, **launch_kw):
    """Launches persistent context with resilient fallback from Chrome to Edge to bundled Chromium."""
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
                return p.chromium.launch_persistent_context(**kw_def)
        elif launch_kw.get("channel"):
            kw_def = dict(launch_kw)
            kw_def.pop("channel", None)
            return p.chromium.launch_persistent_context(**kw_def)
        raise e_launch

def human_pause(min_seconds: float = 2.0, max_seconds: float = 4.0):
    """Simulates user read-time and layout stability checks."""
    time.sleep(random.uniform(min_seconds, max_seconds))

def is_session_locked(user_data_dir):
    """Checks if the browser profile is currently locked by another process."""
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
                    pass # Process is dead, safe to remove lock
            # If we reach here, process is dead or we couldn't parse PID
            try:
                os.remove(lock_file)
                cookie_file = os.path.join(user_data_dir, "SingletonCookie")
                if os.path.lexists(cookie_file):
                    os.remove(cookie_file)
            except Exception: pass
            return False
        except Exception:
            try:
                os.remove(lock_file)
            except Exception: pass
            return False
    return False

def setup_persistent_session(user_data_path, target_login_url="https://x.com"):
    """Launches a visible browser for initial login and waits for the user to close it."""
    sync_playwright, PlaywrightTimeoutError = _get_playwright()
    with sync_playwright() as p:
        context = None
        if is_session_locked(user_data_path):
            return False, "Browser in use."
            
        try:
            import os
            browser_env = os.environ.copy()
            if os.name != "nt":
                browser_env["DISPLAY"] = ":0"  # Force Chrome to the real, visible physical monitor
            
            context = safe_launch_persistent_context(
                p,
                user_data_dir=user_data_path,
                channel="chrome",
                headless=False,
                env=browser_env,
                args=[
                    "--disable-blink-features=AutomationControlled", "--enable-unsafe-webgpu", "--ignore-gpu-blocklist", "--enable-features=Vulkan", "--use-angle=swiftshader", "--use-vulkan=swiftshader", "--use-gl=swiftshader",
                    "--disable-infobars",
                    "--disable-features=Translate",
                    "--disable-sync"
                ],
                viewport={"width": random.choice([1366, 1440, 1920, 1536]), "height": random.choice([768, 900, 1080, 864])},
                ignore_default_args=["--enable-automation"], permissions=["camera", "microphone"], user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            )
            context.add_init_script("Object.defineProperty(navigator, 'webdriver', { get: () => undefined }); Object.defineProperty(navigator, 'gpu', { get: () => undefined }); Object.defineProperty(navigator, 'platform', { get: () => 'Win32' }); Object.defineProperty(navigator, 'deviceMemory', { get: () => 8 }); Object.defineProperty(navigator, 'hardwareConcurrency', { get: () => 8 });")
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
                                route.continue_()
                            page.route('**/*', smart_route)
            except: pass
            page = context.new_page()

            pass  # Stealth removed to fix Prelude crash

            # Automatically restore authenticated session cookies from state.json or profiles.json
            try:
                import json, os, time
                state_file = os.path.join(user_data_path, "state.json")
                if os.path.exists(state_file):
                    with open(state_file, "r") as sf:
                        s_data = json.load(sf)
                        if "cookies" in s_data and s_data["cookies"]:
                            context.add_cookies(s_data["cookies"])

                if os.path.exists("profiles.json"):
                    with open("profiles.json", "r") as pf:
                        p_list = json.load(pf)
                    for prof_entry in p_list:
                        udd = prof_entry.get("user_data_dir", "")
                        if udd and os.path.abspath(udd) == os.path.abspath(user_data_path):
                            t_val = prof_entry.get("auth_token")
                            if t_val and t_val.strip():
                                exp = int(time.time()) + 31536000
                                c_list = [
                                    {"name": "auth_token", "value": t_val.strip(), "domain": ".x.com", "path": "/", "secure": True, "expires": exp},
                                    {"name": "auth_token", "value": t_val.strip(), "domain": ".twitter.com", "path": "/", "secure": True, "expires": exp}
                                ]
                                ct0_val = prof_entry.get("ct0")
                                if ct0_val and ct0_val.strip():
                                    c_list.extend([
                                        {"name": "ct0", "value": ct0_val.strip(), "domain": ".x.com", "path": "/", "secure": True, "expires": exp},
                                        {"name": "ct0", "value": ct0_val.strip(), "domain": ".twitter.com", "path": "/", "secure": True, "expires": exp}
                                    ])
                                context.add_cookies(c_list)
                            break
            except Exception: pass

            # --- FIX: Relax the strict loading rules for the initial login ---
            try:
                page.goto(target_login_url, wait_until="domcontentloaded", timeout=60000)
            except PlaywrightTimeoutError:
                # Ignore the timeout if background trackers take too long. The page is visible.
                pass
            
            # Script pauses here until the user physically closes the browser tab/window
            page.wait_for_event("close", timeout=0)
            return True, "Session saved successfully!"
        except Exception as e:
            st.error("The browser could not be opened. Please verify that the browser is not already running.")
            return False, f"Setup failed: {str(e)}"
        finally:
            if context:
                try:
                    time.sleep(random.uniform(4.0, 6.5))
                    context.close()
                except:
                    pass

def inject_auth_token_cookie(user_data_dir, token_val):
    if not token_val or not token_val.strip():
        return True, ""
    from import_account import inject_auth_token_cookie as _inject_cookie
    return _inject_cookie(user_data_dir, token_val)

def extract_auth_token_from_cookies(user_data_dir):
    try:
        import os
        from playwright.sync_api import sync_playwright
        if not user_data_dir or not os.path.exists(user_data_dir):
            return ""
        with sync_playwright() as pw:
            b = pw.chromium.launch_persistent_context(
                user_data_dir=user_data_dir,
                headless=True,
                args=["--disable-blink-features=AutomationControlled", "--enable-unsafe-webgpu", "--ignore-gpu-blocklist", "--enable-features=Vulkan", "--use-angle=swiftshader", "--use-gl=swiftshader"]
            )
            cookies = b.cookies()
            b.close()
            for c in cookies:
                if c.get("name") == "auth_token" and c.get("value"):
                    return c["value"]
    except Exception:
        pass
    return ""

DEFAULT_PROMO_LINKS = []

def format_promo_message(template, custom_link=None, clean=False):
    """
    Embeds or replaces links in a promo template with a clean or tracked URL.
    If custom_link is provided, replaces any existing link in template or appends it.
    If clean is True, inserts custom_link without adding tracking UTM query params.
    If custom_link is empty, ensures existing links in the template are unique and tracked.
    """
    import re
    import url_tracker
    url_pattern = r'(?:https?://[^\s]+)|(?:\b[a-zA-Z0-9.-]+\.(?:com|net|org|io|co|me|ly|gl|link|site|click|info|biz|tv|us|uk|ca|eu|dev|tg|chat|bio)(?:/[^\s]*)?)'
    target = custom_link.strip() if custom_link and custom_link.strip() else None
    
    if target:
        if not clean and not target.startswith("http://") and not target.startswith("https://"):
            target = "https://" + target
            
        if clean:
            final_link = target
        else:
            try: final_link = url_tracker.build_tracked_url(target)
            except Exception: final_link = target

        if re.search(url_pattern, template):
            return re.sub(url_pattern, lambda m: final_link, template, count=1)
        else:
            return f"{template.strip()}\n\n{final_link}"
    else:
        def repl(m):
            u = m.group(0)
            if not u.startswith("http://") and not u.startswith("https://"):
                u = "https://" + u
            if clean:
                return u
            try: return url_tracker.build_tracked_url(u)
            except Exception: return u
        return re.sub(url_pattern, repl, template)

def normalize_comm_url(url_str):
    """Normalizes any community URL, path, or ID into /i/communities/<id> format."""
    url_str = str(url_str).strip().rstrip('/')
    if not url_str: return ""
    if "/communities/" in url_str:
        comm_id = url_str.split("/communities/")[1].split("?")[0].split("/")[0]
        return f"/i/communities/{comm_id}"
    elif url_str.isdigit():
        return f"/i/communities/{url_str}"
    return url_str

def can_post_to_community(p_id, comm_url, max_daily_posts):
    if max_daily_posts <= 0: return True
    comm_url = normalize_comm_url(comm_url)
    history_file = "daily_post_history.json"
    history = {}
    if os.path.exists(history_file):
        try:
            with open(history_file, "r") as f:
                history = json.load(f)
        except: pass
    
    import datetime as dt
    now = dt.datetime.now()
    cutoff = now - dt.timedelta(days=1)
    
    if p_id not in history: return True
    timestamps = history[p_id].get(comm_url, [])
    valid_count = sum(1 for ts in timestamps if dt.datetime.fromisoformat(ts) > cutoff)
    return valid_count < max_daily_posts

def is_community_on_cooldown(p_id, comm_url, cooldown_hours=0.5):
    # Cooldown restriction disabled per user request
    return False

def record_community_post(p_id, comm_url):
    comm_url = normalize_comm_url(comm_url)
    history_file = "daily_post_history.json"
    history = {}
    if os.path.exists(history_file):
        try:
            with open(history_file, "r") as f:
                history = json.load(f)
        except: pass
    
    if p_id not in history: history[p_id] = {}
    if comm_url not in history[p_id]: history[p_id][comm_url] = []
    
    import datetime as dt
    history[p_id][comm_url].append(dt.datetime.now().isoformat())
    with open(history_file, "w") as f:
        json.dump(history, f)

def force_join_community(profile, comm_url):
    """Navigates directly to a community URL and clicks the Join button if available."""
    user_data_dir = profile.get("user_data_dir")
    
    if is_session_locked(user_data_dir):
        return False, "Browser session is locked by another task. Please close other browser instances."

    sync_playwright, _ = _get_playwright()
    with sync_playwright() as p:
        context = None
        try:
            context = safe_launch_persistent_context(
                p,
                user_data_dir=user_data_dir,
                channel="chrome",
                headless=False,
                args=["--disable-blink-features=AutomationControlled", "--enable-unsafe-webgpu", "--ignore-gpu-blocklist", "--enable-features=Vulkan", "--use-angle=swiftshader", "--use-vulkan=swiftshader", "--use-gl=swiftshader", "--disable-infobars"],
                ignore_default_args=["--enable-automation"], permissions=["camera", "microphone"], user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            )
            context.add_init_script("Object.defineProperty(navigator, 'webdriver', { get: () => undefined }); Object.defineProperty(navigator, 'gpu', { get: () => undefined }); Object.defineProperty(navigator, 'platform', { get: () => 'Win32' }); Object.defineProperty(navigator, 'deviceMemory', { get: () => 8 }); Object.defineProperty(navigator, 'hardwareConcurrency', { get: () => 8 });")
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
                                route.continue_()
                            page.route('**/*', smart_route)
            except: pass
            page = context.pages[0] if context.pages else context.new_page()

            pass  # Stealth removed to fix Prelude crash
            
            target = comm_url if comm_url.startswith("http") else f"https://x.com{comm_url}"
            page.goto(target, wait_until="domcontentloaded", timeout=60000)
            # Dynamically wait for the Join button to render (React apps can be slow)
            # X.com often uses aria-label="Join [Community Name]" and might have hidden buttons.
            join_btns = page.get_by_role("button", name="Join", exact=False)
            joined_btns = page.get_by_role("button", name="Joined", exact=False)
            pending_btns = page.get_by_role("button", name="Pending", exact=False)
            
            found_join = False
            already_member = False
            status_msg = ""
            target_btn = None
            
            for _ in range(15):
                time.sleep(2)
                
                # Check for Cloudflare/Captcha blocks
                if page.locator("text='Verify you are human'").count() > 0 or page.locator("text='Performing security verification'").count() > 0:
                    try:
                        page.screenshot(path="join_fail_debug.png", full_page=True)
                    except Exception:
                        pass
                    context.close()
                    return False, "Blocked by Cloudflare Security Verification! Please use 'Open Visible Browser' to solve the captcha for this account first."
                
                # Check for "Welcome to Communities" modal overlay and dismiss it
                welcome_btn = page.get_by_role("button", name="Check it out", exact=False)
                if welcome_btn.count() > 0 and welcome_btn.first.is_visible():
                    try:
                        welcome_btn.first.click()
                        time.sleep(1)
                    except: pass
                
                vis_joins = join_btns.filter(visible=True)
                if vis_joins.count() > 0:
                    found_join = True
                    target_btn = vis_joins.first
                    break
                    
                if joined_btns.filter(visible=True).count() > 0:
                    already_member = True
                    status_msg = "You are already a member (Joined)."
                    break
                    
                if pending_btns.filter(visible=True).count() > 0:
                    already_member = True
                    status_msg = "Your request is Pending."
                    break
            
            if found_join and target_btn:
                target_btn.click(position={"x": random.randint(5, 20), "y": random.randint(5, 15)})
                time.sleep(2)
                # Check for "Agree and join" confirmation button (community rules modal)
                agree_btn = page.get_by_role("button", name="Agree and join", exact=False)
                if agree_btn.count() > 0 and agree_btn.first.is_visible():
                    try:
                        agree_btn.first.click()
                        time.sleep(2)
                    except: pass
                time.sleep(2)
                comm_name = None
                try:
                    title_text = page.title()
                    if title_text and " / X" in title_text:
                        comm_name = title_text.split(" / X")[0].strip()
                except: pass
                context.close()
                return True, comm_name or "Successfully joined!"
            elif already_member:
                context.close()
                return False, f"Account is already in this community! ({status_msg})"
            else:
                try:
                    page.screenshot(path="join_fail_debug.png", full_page=True)
                except Exception:
                    pass
                context.close()
                return False, "Join button not found after 30s wait. X.com might be rate-limiting or loading slowly. (Debug screenshot saved to join_fail_debug.png)"
        except Exception as e:
            if context:
                try:
                    context.close()
                except: pass
            return False, f"Playwright error: {str(e)}"

def fetch_joined_communities(profile):
    """Scrapes joined community metadata with strict filtering."""
    user_data_dir = profile.get("user_data_dir")
    communities = {}
    
    sync_playwright, _ = _get_playwright()
    with sync_playwright() as p:
        context = None
        if is_session_locked(user_data_dir):
            return communities
            
        try:
            context = safe_launch_persistent_context(
                p,
                user_data_dir=user_data_dir,
                channel="chrome",
                headless=False,
                args=["--disable-blink-features=AutomationControlled", "--enable-unsafe-webgpu", "--ignore-gpu-blocklist", "--enable-features=Vulkan", "--use-angle=swiftshader", "--use-vulkan=swiftshader", "--use-gl=swiftshader", "--disable-infobars"],
                ignore_default_args=["--enable-automation"], permissions=["camera", "microphone"], user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            )
            context.add_init_script("Object.defineProperty(navigator, 'webdriver', { get: () => undefined }); Object.defineProperty(navigator, 'gpu', { get: () => undefined }); Object.defineProperty(navigator, 'platform', { get: () => 'Win32' }); Object.defineProperty(navigator, 'deviceMemory', { get: () => 8 }); Object.defineProperty(navigator, 'hardwareConcurrency', { get: () => 8 });")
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
                                route.continue_()
                            page.route('**/*', smart_route)
            except: pass
            page = context.new_page()

            pass  # Stealth removed to fix Prelude crash
            
            # FIX: Never use networkidle on X. Use "commit" and a hard sleep.
            page.goto("https://x.com/i/communities", wait_until="domcontentloaded", timeout=60000)
            time.sleep(6) # Give React time to paint the UI
            
            # FIX: Restore the sidebar clicker in case X redirects to the homepage
            if "home" in page.url or "compose" in page.url:
                try:
                    page.locator('a[aria-label="Communities"]').first.click()
                    time.sleep(random.uniform(4.0, 6.5))
                except:
                    pass
            
            # Use a more specific locator to avoid navigation buttons, "See more", and hashtag links
            selector = 'a[href*="/i/communities/"]:not([href*="/hashtag/"]):not([href="/i/communities/discover"]):not([href="/i/communities/create"])'
            
            try:
                page.wait_for_selector(selector, timeout=15000, state="attached")
            except:
                pass # Don't crash, let it try to pull anyway
                
            elements = page.locator(selector)
            
            comm_list = []
            for i in range(elements.count()):
                el = elements.nth(i)
                href = el.get_attribute("href")
                # Clean up text: get only the first line, filter out noise
                title = el.inner_text().split("\n")[0].strip()
                
                # STRICT FILTER: Exclude system keywords
                invalid_keywords = ["see more", "show more", "communities", "discover", "create", "home", "notifications", "suggested"]
                if href and title and not any(word in title.lower() for word in invalid_keywords) and not any(w in href.lower() for w in ["/suggested", "/discover", "/create"]):
                    comm_list.append((title, href))
            
            if comm_list:
                urls_to_fetch = [f"https://x.com{href}" for title, href in comm_list]
                js_code = """
                    async (urls) => {
                        let results = [];
                        const sleep = ms => new Promise(r => setTimeout(r, ms));
                        
                        for (let url of urls) {
                            try {
                                const response = await fetch(url, {credentials: 'omit'});
                                const html = await response.text();
                                const match = html.match(/<meta[^>]*name="twitter:data1"[^>]*content="([^"]+)"/);
                                results.push({ url, count: (match && match[1]) ? match[1] : "0" });
                                
                                // Wait 0.8 to 2 seconds between each fetch
                                await sleep(Math.floor(Math.random() * 1200) + 800); 
                            } catch (e) {
                                results.push({ url, count: "0" });
                            }
                        }
                        return results;
                    }
                """
                try:
                    results = page.evaluate(js_code, urls_to_fetch)
                    counts_dict = {res["url"]: res.get("count", "0") for res in results}
                except Exception as e:
                    counts_dict = {}
                
                for title, href in comm_list:
                    full_url = f"https://x.com{href}"
                    num_str = counts_dict.get(full_url, "0").upper().replace(',', '')
                    members = 0
                    try:
                        if 'K' in num_str:
                            members = int(float(num_str.replace('K', '')) * 1000)
                        elif 'M' in num_str:
                            members = int(float(num_str.replace('M', '')) * 1000000)
                        else:
                            members = int(float(num_str))
                    except ValueError:
                        pass
                    communities[title] = {"url": href, "members": members}
                    
        except Exception as e:
            print(f"Sync note for {profile.get('id', 'unknown')}: {e}")
        finally:
            if context: context.close()
            
    return communities if communities else None

def fetch_joined_communities_manual(profile):
    """Scrapes communities with a visible browser and a 60-second delay for manual login/captcha resolution."""
    user_data_dir = profile.get("user_data_dir")
    communities = {}
    
    sync_playwright, PlaywrightTimeoutError = _get_playwright()
    with sync_playwright() as p:
        context = None
        page = None
        if is_session_locked(user_data_dir):
            return communities
            
        try:
            context = safe_launch_persistent_context(
                p,
                user_data_dir=user_data_dir,
                channel="chrome",
                headless=False,
                args=[
                    "--disable-blink-features=AutomationControlled", "--enable-unsafe-webgpu", "--ignore-gpu-blocklist", "--enable-features=Vulkan", "--use-angle=swiftshader", "--use-vulkan=swiftshader", "--use-gl=swiftshader",
                    "--disable-infobars",
                    "--disable-features=Translate",
                    "--disable-sync"
                ],
                viewport={"width": random.choice([1366, 1440, 1920, 1536]), "height": random.choice([768, 900, 1080, 864])},
                ignore_default_args=["--enable-automation"], permissions=["camera", "microphone"], user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            )
            context.add_init_script("Object.defineProperty(navigator, 'webdriver', { get: () => undefined }); Object.defineProperty(navigator, 'gpu', { get: () => undefined }); Object.defineProperty(navigator, 'platform', { get: () => 'Win32' }); Object.defineProperty(navigator, 'deviceMemory', { get: () => 8 }); Object.defineProperty(navigator, 'hardwareConcurrency', { get: () => 8 });")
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
                                route.continue_()
                            page.route('**/*', smart_route)
            except: pass
            page = context.new_page()

            pass  # Stealth removed to fix Prelude crash
            
            st.info("Opening browser. Please manually navigate to the Communities tab or resolve any login walls.")
            try:
                # Use "commit" so it doesn't wait for heavy background trackers
                page.goto("https://x.com/i/communities", wait_until="domcontentloaded", timeout=60000)
            except PlaywrightTimeoutError:
                # If it still times out, ignore the error and let the 30-second manual UI countdown continue
                pass
            except Exception as e:
                st.warning(f"Network navigation interrupted, but continuing manual fallback... ({e})")
            
            # 60-second wait for manual interaction
            progress = st.progress(0)
            for i in range(60):
                time.sleep(random.uniform(0.8, 1.5))
                progress.progress((i + 1) / 60, text=f"Waiting for manual approval... {60 - i} seconds remaining.")
            
            st.info("Scanning DOM tree...")
            # Use a more specific locator to avoid navigation buttons, "See more", and hashtag links
            selector = 'a[href*="/i/communities/"]:not([href*="/hashtag/"]):not([href="/i/communities/discover"]):not([href="/i/communities/create"])'
            elements = page.locator(selector)
            if elements.count() == 0:
                st.warning("Manual sync failed: No communities found on screen after 60 seconds.")
                
            comm_list = []
            for i in range(elements.count()):
                el = elements.nth(i)
                try:
                    href = el.get_attribute("href")
                    if not href or href.strip() in ("/i/communities", "/i/communities/") or "/suggested" in href.lower() or "/discover" in href.lower() or "/create" in href.lower():
                        continue
                    raw_text = el.inner_text().strip()
                    if not raw_text or "Communities" in raw_text or "show more" in raw_text.lower() or "suggested" in raw_text.lower():
                        continue
                    title = raw_text.split("\n")[0]
                    if title and href:
                        comm_list.append((title, href))
                except Exception:
                    continue
            
            if comm_list:
                st.info(f"Found {len(comm_list)} communities. Fetching member counts...")
            if comm_list:
                urls_to_fetch = [f"https://x.com{href}" for title, href in comm_list]
                js_code = """
                    async (urls) => {
                        return await Promise.all(urls.map(async (url) => {
                            try {
                                const response = await fetch(url, {credentials: 'omit'});
                                const html = await response.text();
                                const match = html.match(/<meta[^>]*name="twitter:data1"[^>]*content="([^"]+)"/);
                                return { url, count: (match && match[1]) ? match[1] : "0" };
                            } catch (e) {
                                return { url, count: "0" };
                            }
                        }));
                    }
                """
                try:
                    results = page.evaluate(js_code, urls_to_fetch)
                    counts_dict = {res["url"]: res.get("count", "0") for res in results}
                except Exception as e:
                    counts_dict = {}
                
                for title, href in comm_list:
                    full_url = f"https://x.com{href}"
                    num_str = counts_dict.get(full_url, "0").upper().replace(',', '')
                    members = 0
                    try:
                        if 'K' in num_str:
                            members = int(float(num_str.replace('K', '')) * 1000)
                        elif 'M' in num_str:
                            members = int(float(num_str.replace('M', '')) * 1000000)
                        else:
                            members = int(float(num_str))
                    except ValueError:
                        pass
                    communities[title] = {"url": href, "members": members}
        except Exception as e:
            st.error(f"Manual browser could not be opened: {e}")
        finally:
            if context:
                try:
                    context.close()
                except:
                    pass
    return communities


def check_cloudflare_status(profile):
    """Checks if an account is blocked by Cloudflare Turnstile/Security verification."""
    user_data_dir = profile.get("user_data_dir")
    sync_playwright, _ = _get_playwright()
    with sync_playwright() as p:
        if is_session_locked(user_data_dir):
            return "Locked (Skipped)"
            
        context = None
        try:
            context = safe_launch_persistent_context(
                p,
                user_data_dir=user_data_dir,
                channel="chrome",
                headless=False,
                args=[
                    "--disable-blink-features=AutomationControlled", "--enable-unsafe-webgpu", "--ignore-gpu-blocklist", "--enable-features=Vulkan", "--use-angle=swiftshader", "--use-vulkan=swiftshader", "--use-gl=swiftshader",
                    "--disable-infobars",
                    "--disable-features=Translate",
                    "--disable-sync"
                ],
                viewport={"width": random.choice([1366, 1440, 1920, 1536]), "height": random.choice([768, 900, 1080, 864])},
                ignore_default_args=["--enable-automation"], permissions=["camera", "microphone"], user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            )
            context.add_init_script("Object.defineProperty(navigator, 'webdriver', { get: () => undefined }); Object.defineProperty(navigator, 'gpu', { get: () => undefined }); Object.defineProperty(navigator, 'platform', { get: () => 'Win32' }); Object.defineProperty(navigator, 'deviceMemory', { get: () => 8 }); Object.defineProperty(navigator, 'hardwareConcurrency', { get: () => 8 });")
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
                                route.continue_()
                            page.route('**/*', smart_route)
            except: pass
            page = context.new_page()

            pass  # Stealth removed to fix Prelude crash
            
            try:
                page.goto("https://x.com/home", wait_until="domcontentloaded", timeout=45000)
            except Exception:
                pass
                
            time.sleep(random.uniform(4.0, 6.0))
            
            # Check for various Cloudflare Turnstile / verification signs
            is_blocked = (
                page.locator('text="Performing security verification"').count() > 0 or
                page.locator('#cf-turnstile-response').count() > 0 or
                page.locator('text="This website uses a security service to protect against malicious bots"').count() > 0 or
                page.locator('text="Enable JavaScript and cookies to continue"').count() > 0
            )
            
            return "Blocked" if is_blocked else "OK"
        except Exception as e:
            return f"Error: {e}"
        finally:
            if context:
                try: context.close()
                except: pass

def delete_and_archive_suspended_profiles(account_ids, purge_user_data=True, log_fn=print):
    """
    Safely archives and deletes suspended accounts:
    1. Backs up profiles.json to profiles.json.bak
    2. Archives the profiles into suspended_profiles_archive.json with timestamp & reason
    3. Removes deleted profiles from profiles.json and syncs queued jobs
    4. Purges entries from communities_cache.json
    5. Updates leads_settings.json discovery_account_id if pointing to a deleted profile
    6. Purges user_data browser data folder from disk (if purge_user_data is True)
    Returns: dict with summary of deleted count, list of IDs, freed_bytes, freed_mb.
    """
    import shutil
    import json
    import os
    import time

    if isinstance(account_ids, str):
        account_ids = [account_ids]
    target_ids = {str(aid).strip() for aid in account_ids if str(aid).strip()}
    if not target_ids:
        return {"count": 0, "deleted_ids": [], "freed_bytes": 0, "freed_mb": 0.0}

    profiles_file = "profiles.json"
    if not os.path.exists(profiles_file):
        return {"count": 0, "deleted_ids": [], "freed_bytes": 0, "freed_mb": 0.0}

    try:
        with open(profiles_file, "r") as f:
            profiles = json.load(f)
    except Exception as e:
        log_fn(f"Error reading profiles.json: {e}")
        return {"count": 0, "deleted_ids": [], "freed_bytes": 0, "freed_mb": 0.0}

    to_delete = [p for p in profiles if str(p.get("id")).strip() in target_ids]
    remaining = [p for p in profiles if str(p.get("id")).strip() not in target_ids]

    if not to_delete:
        return {"count": 0, "deleted_ids": [], "freed_bytes": 0, "freed_mb": 0.0}

    # 1. Backup profiles.json
    try:
        shutil.copyfile(profiles_file, "profiles.json.bak")
        log_fn(f"Backed up {len(profiles)} profiles to profiles.json.bak")
    except Exception as be:
        log_fn(f"Backup warning: {be}")

    # 2. Archive to suspended_profiles_archive.json
    archive_file = "suspended_profiles_archive.json"
    archive_list = []
    if os.path.exists(archive_file):
        try:
            with open(archive_file, "r") as af:
                archive_list = json.load(af)
        except Exception:
            archive_list = []

    archived_ids = {a.get("id") for a in archive_list}
    for p in to_delete:
        entry = dict(p)
        entry["archived_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
        entry["archive_reason"] = "Suspended/Restricted"
        if entry.get("id") in archived_ids:
            for i, a in enumerate(archive_list):
                if a.get("id") == entry.get("id"):
                    archive_list[i] = entry
                    break
        else:
            archive_list.append(entry)
            archived_ids.add(entry.get("id"))

    try:
        with open(archive_file, "w") as af:
            json.dump(archive_list, af, indent=4)
        log_fn(f"Archived {len(to_delete)} profiles into {archive_file}")
    except Exception as ae:
        log_fn(f"Archive write error: {ae}")

    # 3. Save remaining active profiles
    try:
        with open(profiles_file, "w") as f:
            json.dump(remaining, f, indent=4)
        log_fn(f"Updated profiles.json: {len(profiles)} -> {len(remaining)} profiles remaining.")
        try:
            sync_accounts_to_queued_jobs()
        except Exception: pass
    except Exception as se:
        log_fn(f"Error saving profiles: {se}")

    # 4. Clean up communities_cache.json
    cache_file = "communities_cache.json"
    if os.path.exists(cache_file):
        try:
            with open(cache_file, "r") as cf:
                c_data = json.load(cf)
            for acc_id in target_ids:
                c_data.pop(acc_id, None)
            with open(cache_file, "w") as cf:
                json.dump(c_data, cf, indent=4)
        except Exception: pass

    # 5. Clean up leads_settings.json discovery_account_id
    leads_file = "leads_settings.json"
    if os.path.exists(leads_file):
        try:
            with open(leads_file, "r") as lf:
                l_config = json.load(lf)
            if l_config.get("discovery_account_id") in target_ids:
                fallback_id = remaining[0]["id"] if remaining else ""
                l_config["discovery_account_id"] = fallback_id
                with open(leads_file, "w") as lf:
                    json.dump(l_config, lf, indent=4)
                log_fn(f"Updated leads_settings.json discovery_account_id -> {fallback_id}")
        except Exception: pass

    # 6. Purge user_data directories from disk
    freed_bytes = 0
    if purge_user_data:
        for p in to_delete:
            udd = p.get("user_data_dir")
            if not udd:
                udd = os.path.abspath(f"./user_data/{p.get('id')}")
            if udd and os.path.exists(udd):
                try:
                    for dirpath, _, filenames in os.walk(udd):
                        for f in filenames:
                            fp = os.path.join(dirpath, f)
                            try: freed_bytes += os.path.getsize(fp)
                            except OSError: pass
                    shutil.rmtree(udd, ignore_errors=True)
                    log_fn(f"Purged user_data for [{p.get('id')}]: {udd}")
                except Exception as ue:
                    log_fn(f"Purge warning for {udd}: {ue}")

    freed_mb = freed_bytes / (1024 * 1024)
    try:
        from activity_logger import log_activity
        log_activity(
            action=f"Archived & Deleted {len(to_delete)} suspended profile(s)",
            account=", ".join(sorted(target_ids)),
            status="Archived",
            details=f"Freed {freed_mb:.1f} MB disk space"
        )
    except Exception: pass
    return {
        "count": len(to_delete),
        "deleted_ids": [p.get("id") for p in to_delete],
        "freed_bytes": freed_bytes,
        "freed_mb": freed_mb
    }


def check_suspension_status(profile):
    """
    Checks if an account is suspended or restricted.
    1. First checks public SSR/API without cookies (catches UserUnavailable / Missing TwitterUserNotSuspended immediately).
    2. Then verifies authenticated session in browser if public profile appears active.
    """
    uname = (profile.get("username") or "").strip()
    if uname:
        try:
            import urllib.request
            req = urllib.request.Request(
                f"https://x.com/{uname}",
                headers={
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                    'Accept-Language': 'en-US,en;q=0.9'
                }
            )
            with urllib.request.urlopen(req, timeout=8) as resp:
                html = resp.read().decode('utf-8', errors='ignore')
                if '"unavailable_reason":"Suspended"' in html or '"UserUnavailable"' in html or 'account suspended' in html.lower() or 'has been suspended' in html.lower():
                    return "Suspended/Restricted"
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return "Suspended/Restricted"
        except Exception:
            pass

    user_data_dir = profile.get("user_data_dir")
    sync_playwright, _ = _get_playwright()
    with sync_playwright() as p:
        if is_session_locked(user_data_dir):
            return "Locked (Skipped)"
            
        context = None
        try:
            context = safe_launch_persistent_context(
                p,
                user_data_dir=user_data_dir,
                channel="chrome",
                headless=False,
                args=[
                    "--disable-blink-features=AutomationControlled", "--enable-unsafe-webgpu", "--ignore-gpu-blocklist", "--enable-features=Vulkan", "--use-angle=swiftshader", "--use-vulkan=swiftshader", "--use-gl=swiftshader",
                    "--disable-infobars",
                    "--disable-features=Translate",
                    "--disable-sync"
                ],
                viewport={"width": random.choice([1366, 1440, 1920, 1536]), "height": random.choice([768, 900, 1080, 864])},
                ignore_default_args=["--enable-automation"], permissions=["camera", "microphone"], user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            )
            context.add_init_script("Object.defineProperty(navigator, 'webdriver', { get: () => undefined }); Object.defineProperty(navigator, 'gpu', { get: () => undefined }); Object.defineProperty(navigator, 'platform', { get: () => 'Win32' }); Object.defineProperty(navigator, 'deviceMemory', { get: () => 8 }); Object.defineProperty(navigator, 'hardwareConcurrency', { get: () => 8 });")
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
                                route.continue_()
                            page.route('**/*', smart_route)
            except: pass
            page = context.new_page()

            def has_suspension_indicators():
                content_lower = page.content().lower()
                suspension_patterns = [
                    'account suspended',
                    'your account is suspended',
                    'this account is suspended',
                    'permanently suspended',
                    'temporarily restricted',
                    'has been suspended',
                    'caution: this account is temporarily restricted',
                    'account has been locked',
                    'account locked',
                    'violates the x rules',
                    'violated the x rules',
                    'verify your account',
                    'unusual activity on your account',
                    'this account does not exist',
                    'this account doesn\'t exist'
                ]
                for pat in suspension_patterns:
                    if pat in content_lower:
                        return True
                return False

            # Step 1: Initial navigation to home
            try:
                page.goto("https://x.com/home", wait_until="domcontentloaded", timeout=35000)
            except Exception:
                pass
                
            time.sleep(random.uniform(2.5, 4.0))
            
            url = page.url.lower()
            if "login" in url or "logout" in url:
                return "Logged Out"
                
            if has_suspension_indicators():
                return "Suspended/Restricted"

            # Step 2: Navigate to Profile page (alerts often only appear on profile)
            uname = profile.get("username", "").strip()
            profile_url = f"https://x.com/{uname}" if uname else None
            try:
                if profile_url:
                    page.goto(profile_url, wait_until="domcontentloaded", timeout=30000)
                else:
                    profile_tab = page.locator('a[data-testid="AppTabBar_Profile_Link"]').first
                    if profile_tab.is_visible(timeout=5000):
                        profile_tab.click(force=True)
                        page.wait_for_timeout(2500)
            except Exception:
                pass
                
            time.sleep(random.uniform(2.5, 4.0))
            url = page.url.lower()
            if "login" in url or "logout" in url:
                return "Logged Out"

            if has_suspension_indicators():
                return "Suspended/Restricted"

            # Step 3: Scroll & Click into a post to verify account is still active
            # (Twitter often displays "Account suspended" / restrictions only when opening a post status)
            try:
                page.evaluate("window.scrollTo(0, 400)")
                time.sleep(2.0)
                
                # Check for posts on main timeline, or switch to replies if none
                posts = page.locator('article[data-testid="tweet"]').all()
                if not posts:
                    # Try Replies tab
                    replies_tab = page.locator('a[role="tab"]:has-text("Replies")').first
                    if replies_tab.is_visible(timeout=3000):
                        replies_tab.click(force=True)
                        time.sleep(2.5)
                        page.evaluate("window.scrollTo(0, 400)")
                        time.sleep(1.5)
                        posts = page.locator('article[data-testid="tweet"]').all()

                if posts:
                    # Click on first post to open its status page
                    first_post = posts[0]
                    status_link = first_post.locator('a[href*="/status/"]').first
                    if status_link.is_visible(timeout=3000):
                        status_link.click(force=True)
                    else:
                        first_post.click(force=True)
                    
                    try:
                        page.wait_for_url("**/status/**", timeout=8000)
                    except Exception:
                        pass
                    time.sleep(random.uniform(2.5, 3.5))
                    
                    if has_suspension_indicators():
                        return "Suspended/Restricted"
                        
                    # Also check if post status indicates viewer restriction or inability to interact
                    post_content = page.content().lower()
                    if "you're unable to view this post" in post_content or "you are restricted" in post_content:
                        return "Suspended/Restricted"
                else:
                    # If 0 posts exist, check if compose button triggers a suspension modal
                    try:
                        new_post_btn = page.locator('a[data-testid="SideNav_NewTweet_Button"], button[data-testid="SideNav_NewTweet_Button"]').first
                        if new_post_btn.is_visible(timeout=3000):
                            new_post_btn.click(force=True)
                            time.sleep(2.0)
                            if has_suspension_indicators():
                                page.keyboard.press("Escape")
                                return "Suspended/Restricted"
                            page.keyboard.press("Escape")
                    except Exception:
                        pass
            except Exception:
                pass

            if has_suspension_indicators():
                return "Suspended/Restricted"
                
            return "Active"
        except Exception as e:
            return f"Error: {e}"
        finally:
            if context:
                try: context.close()
                except: pass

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

def process_profile(profile, user_tweet_text, uploaded_media_path=None, selected_group_url=None, comment_text=None, return_post_url=False):
    """Executes the automated posting sequence using headless persistent contexts."""
    user_data_dir = profile.get("user_data_dir")
    
    sync_playwright, _ = _get_playwright()
    with sync_playwright() as p:
        context = None
        if is_session_locked(user_data_dir):
            return
            
        try:
            context = safe_launch_persistent_context(
                p,
                user_data_dir=user_data_dir,
                channel="chrome",
                headless=False,
                args=[
                    "--disable-blink-features=AutomationControlled", "--enable-unsafe-webgpu", "--ignore-gpu-blocklist", "--enable-features=Vulkan", "--use-angle=swiftshader", "--use-vulkan=swiftshader", "--use-gl=swiftshader",
                    "--disable-infobars",
                    "--disable-features=Translate",
                    "--disable-sync"
                ],
                viewport={"width": random.choice([1366, 1440, 1920, 1536]), "height": random.choice([768, 900, 1080, 864])},
                ignore_default_args=["--enable-automation"], permissions=["camera", "microphone"], user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            )
            context.add_init_script("Object.defineProperty(navigator, 'webdriver', { get: () => undefined }); Object.defineProperty(navigator, 'gpu', { get: () => undefined }); Object.defineProperty(navigator, 'platform', { get: () => 'Win32' }); Object.defineProperty(navigator, 'deviceMemory', { get: () => 8 }); Object.defineProperty(navigator, 'hardwareConcurrency', { get: () => 8 });")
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
                                route.continue_()
                            page.route('**/*', smart_route)
            except: pass
            page = context.new_page()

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
                        st.info(f"[{profile['id']}] Navigating to community (Attempt {attempt+1}/3)...")
                        page.goto(f"https://x.com{selected_group_url}", wait_until="domcontentloaded", timeout=60000, referer="https://x.com/home")
                        page_loaded = True
                        break
                    except Exception as e:
                        st.warning(f"[{profile['id']}] Connection error during navigation: {e}")
                        time.sleep(random.uniform(2.0, 4.0))
                
                if not page_loaded:
                    st.error(f"[{profile['id']}] Failed to load community page after 3 attempts. Aborting.")
                    return False
            else:
                st.error(f"Invalid community URL: {selected_group_url}")
                return False
            
            time.sleep(random.uniform(3.0, 5.0))
            
            # --- CAPTCHA / HUMAN VERIFICATION CHECK ---
            try:
                if page.locator('text="Let\'s confirm you are a human"').count() > 0 or \
                   page.locator('text="Scan code with a phone camera to continue"').count() > 0 or \
                   page.locator('text="Confirm you are a human"').count() > 0:
                    st.error(f":material/emergency: HUMAN VERIFICATION DETECTED for {profile['id']} ({profile.get('username', 'Unknown')})!")
                    st.warning("Please scan the QR code below with your phone camera within 3 minutes.")
                    
                    page.screenshot(path=f"captcha_alert_{profile['id']}.png")
                    st.image(f"captcha_alert_{profile['id']}.png")
                    
                    # Also write to file for the global alert just in case
                    import json
                    with open("bot_status.json", "w") as f:
                        json.dump({
                            "status": "captcha_waiting", 
                            "profile": profile['id'],
                            "username": profile.get('username', 'Unknown')
                        }, f)
                    
                    st.info("Pausing for 180 seconds to allow you to scan...")
                    time.sleep(180) # Wait 3 minutes
                    
                    if os.path.exists("bot_status.json"): os.remove("bot_status.json")
                    
                    if page.locator('text="Scan code with a phone camera"').count() > 0:
                        st.error(f"[{profile['id']}] Verification failed or not completed in time. Aborting.")
                        return False
                    else:
                        st.success(f"[{profile['id']}] Verification successful! Continuing...")
                        page.goto(f"https://x.com{selected_group_url}", wait_until="domcontentloaded", timeout=60000)
                        time.sleep(random.uniform(3.0, 5.0))
            except Exception as e:
                pass
            # --- END CAPTCHA CHECK ---
            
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
                                st.info(f"[{profile['id']}] Account is not a member. Clicking Join...")
                                time.sleep(random.uniform(0.8, 1.8))
                                b.click(position={"x": random.randint(5, 20), "y": random.randint(5, 15)})
                                time.sleep(random.uniform(2.0, 3.0))

                                agree_btn = page.get_by_role("button", name="Agree and join", exact=False)
                                if agree_btn.count() > 0 and agree_btn.first.is_visible():
                                    agree_btn.first.click()
                                    time.sleep(2)
                                st.info(f"[{profile['id']}] Reloading community page after joining to sync membership state...")
                                page.reload(wait_until="domcontentloaded", timeout=60000)
                                time.sleep(random.uniform(2.0, 3.0))
                                break
                        except Exception: pass
            except: pass
            
                        # Simulate human mouse movement and scroll
            try:
                page.mouse.move(random.randint(100, 500), random.randint(100, 500), steps=10)
                time.sleep(random.uniform(0.5, 1.5))
                page.mouse.wheel(0, random.randint(200, 500))
                time.sleep(random.uniform(0.5, 1.5))
                page.mouse.wheel(0, -random.randint(100, 300))
            except: pass
            
            st.info(f"[{profile['id']}] Waiting for community page to stabilize...")
            try:
                page.wait_for_function('() => !/^(\\(\\d+\\+?\\)\\s*)?X$/.test(document.title.trim())', timeout=20000)
            except: pass
            time.sleep(random.uniform(3.0, 5.0))
            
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
                            st.info(f"[{profile['id']}] Recovered community name from heading: '{community_name}'")
                except Exception: pass

            if community_name == "X" or community_name == "Just a moment..." or not community_name:
                st.error(f"[{profile['id']}] CRITICAL ERROR: Page failed to render community (Title is '{full_title}', URL: '{page.url}'). X.com blocked the request or it crashed. Aborting post.")
                return False
                
            st.info(f"[{profile['id']}] Identified community as: {community_name}")
            
            st.info(f"[{profile['id']}] Triggering compose modal...")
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
                try:
                    if page.locator(compose_dlg_selector).first.is_visible(timeout=600):
                        return True
                    if page.locator(editor_box_selector).first.is_visible(timeout=600):
                        return True
                except Exception:
                    pass

                if _click_inline_placeholder():
                    try:
                        if page.locator(editor_box_selector).first.is_visible(timeout=1200):
                            return True
                    except Exception:
                        pass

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
                    modal_dlg = page.locator(compose_dlg_selector).first
                    in_dlg = False
                    try:
                        if modal_dlg.is_visible(timeout=1200):
                            in_dlg = True
                    except Exception:
                        pass

                    if not in_dlg:
                        try:
                            discard_dlg = page.locator('div[role="dialog"]:has(button:has-text("Discard"))').first
                            if discard_dlg.is_visible(timeout=300):
                                discard_dlg.locator('button:has-text("Discard"), div[role="button"]:has-text("Discard")').first.click(force=True)
                                time.sleep(0.8)
                        except Exception:
                            pass

                    # If not in a dialog, check if an inline composer is ACTUALLY visible and usable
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
                            inline_aud_everyone = False
                            try:
                                main_aud = page.locator('main').locator(audience_btn_selector).first
                                if main_aud.is_visible(timeout=400) and main_aud.inner_text().strip().lower() == "everyone":
                                    inline_aud_everyone = True
                            except Exception:
                                pass
                            if not inline_aud_everyone:
                                st.success(f"[{profile['id']}] Composing directly via community feed inline composer for '{community_name}'. Audience is intrinsically bound to community.")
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
                        if clean_target and clean_curr != "everyone" and (clean_target in clean_curr or clean_curr in clean_target or clean_base in clean_curr or not community_name):
                            st.success(f"[{profile['id']}] Audience is safely verified as: {current_audience}")
                            audience_set_successfully = True
                            break
                            
                        st.info(f"[{profile['id']}] Audience is '{current_audience}', but we want '{community_name}'. Attempt {attempt+1}/3 to force community selection...")
                        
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
                                    st.success(f"[{profile['id']}] Audience is safely verified as: {updated_aud}")
                                    audience_set_successfully = True
                                    break
                                elif updated_aud:
                                    st.info(f"[{profile['id']}] Clicked '{community_name}', but audience button still reads: '{updated_aud}'")
                                else:
                                    st.success(f"[{profile['id']}] Selected '{community_name}' from dropdown.")
                                    audience_set_successfully = True
                                    break
                            except Exception as click_err:
                                st.warning(f"[{profile['id']}] Error clicking menu item for '{community_name}': {click_err}")
                        else:
                            st.warning(f"[{profile['id']}] Could not find '{community_name}' in audience dropdown! (Attempt {attempt+1})")
                            # Close only the dropdown menu (not the compose modal)
                            try:
                                if menu_appeared and page.locator(item_selector).first.is_visible(timeout=400):
                                    audience_btn.click(force=True)
                                    time.sleep(0.5)
                            except Exception:
                                pass
                    else:
                        st.warning(f"[{profile['id']}] Audience button not visible on attempt {attempt+1}/3. Re-checking compose surface...")
                        _trigger_compose_surface()
                        time.sleep(1.5)

                if not audience_set_successfully and community_name:
                    st.error(f"[{profile['id']}] FAILED to securely set audience to '{community_name}' after 3 attempts. Aborting post for safety.")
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
                st.error(f"[{profile['id']}] Audience verification crashed: {e}. Aborting post for safety.")
                try:
                    if page.locator(compose_dlg_selector).count() > 0:
                        page.keyboard.press('Escape')
                except Exception: pass
                return False
                    
            # --- TRACKING & POST CONSTRUCTION ---
            config = url_tracker.get_tracking_config()
            expected_url = ""
            if config["enabled"]:
                if config.get("base_url"):
                    expected_url = url_tracker.build_tracked_url(config["base_url"])
                user_tweet_text = url_tracker.append_url_to_text(user_tweet_text, expected_url)
                
            st.info(f"[{profile['id']}] Directing text payload: {repr(user_tweet_text)}...")
            if len(user_tweet_text) > 280:
                st.warning(f"[{profile['id']}] Warning: Post text length ({len(user_tweet_text)}) exceeds 280 characters.")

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
                    st.info(f"[{profile['id']}] Editor not immediately visible, actively activating composer...")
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
                    composer = modal_dialog.locator('div[data-testid="tweetTextarea_0"] div[role="textbox"], div[data-testid="tweetTextarea_0"] [contenteditable="true"], div[data-testid="tweetTextarea_0"], div[role="textbox"]').first
                else:
                    composer = page.locator('div[data-testid="tweetTextarea_0"] div[role="textbox"], div[data-testid="tweetTextarea_0"] [contenteditable="true"], div[data-testid="tweetTextarea_0"], div[role="textbox"]').first

                if composer.count() == 0:
                    composer = page.locator(combined_editor).first
                    
                # Type into composer safely using keyboard insert_text + Shift+Enter
                type_into_composer(page, composer, user_tweet_text, log_fn=st.info)
                
                if uploaded_media_path and os.path.exists(uploaded_media_path):
                    st.info(f"[{profile['id']}] Uploading media: {uploaded_media_path}")
                    file_input = page.locator('input[data-testid="fileInput"]').last
                    if file_input.count() > 0:
                        file_input.set_input_files(uploaded_media_path)
                        # Wait for media preview / attachment to confirm upload completed
                        try:
                            media_preview = page.locator('div[data-testid="attachments"], button[aria-label="Remove media"], [data-testid="mediaPreview"]')
                            media_preview.first.wait_for(state="visible", timeout=15000)
                            st.info(f"[{profile['id']}] Media preview verified.")
                        except Exception:
                            st.info(f"[{profile['id']}] Media preview wait timed out, continuing...")
                        page.wait_for_timeout(3000)
                    else:
                        st.warning(f"[{profile['id']}] Warning: Media input field not found.")
                
                entered_text = composer.inner_text()
                if expected_url and not is_url_in_text(expected_url, entered_text):
                    has_card = page.locator('div[data-testid="card.wrapper"], div[data-testid="card.layoutSmall.detail"], div[data-testid="card.layoutLarge.detail"]').count() > 0
                    if not has_card:
                        st.info(f"[{profile['id']}] Notice: Expected URL not found directly in composer text. Appending URL...")
                        try:
                            page.keyboard.press("End")
                            page.keyboard.press("Enter")
                            page.keyboard.insert_text(expected_url)
                            page.keyboard.press("Space")
                            time.sleep(0.5)
                        except Exception as app_err:
                            st.warning(f"[{profile['id']}] URL append note: {app_err}")
                    else:
                        st.info(f"[{profile['id']}] Verified: Link card preview attached.")
                    
            except Exception as e:
                st.error(f"Composer interaction failed: {e}")
                return False

            # --- CONFIGURABLE DELAY & VALIDATION ---
            delay_ms = min(config.get("posting_delay_ms", 4000), 15000)
            st.info(f"[{profile['id']}] Waiting {delay_ms}ms for preview processing...")
            page.wait_for_timeout(delay_ms)
            
            final_text = composer.inner_text()
            if expected_url and not is_url_in_text(expected_url, final_text):
                has_card = page.locator('div[data-testid="card.wrapper"]').count() > 0
                if has_card:
                    st.info(f"[{profile['id']}] Verified: URL rendered as rich card preview.")
                else:
                    st.info(f"[{profile['id']}] Notice: Composer text format adjusted by Twitter, proceeding with post.")

            st.info(f"[{profile['id']}] Submitting post...")
            posted_tweet_id = None
            published_post_url = None
            post_timeout_ms = config.get("post_timeout_ms", 15000)
            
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

            # Wait up to 12 seconds for the button to be active/enabled (in case media is finishing)
            for _ in range(12):
                try:
                    is_dis = post_btn.is_disabled()
                    aria_dis = post_btn.get_attribute("aria-disabled")
                    if not is_dis and aria_dis != "true":
                        break
                except Exception: pass
                time.sleep(1)

            # Attempt 1: Click the Post button
            try:
                with page.expect_response(lambda response: "CreateTweet" in response.url, timeout=post_timeout_ms) as response_info:
                    post_btn.click(position={"x": random.randint(10, 40), "y": random.randint(5, 15)}, force=True)
                response_text = response_info.value.text()
            except Exception as click_err:
                st.warning(f"[{profile['id']}] Click submission did not intercept CreateTweet ({click_err}). Retrying via Control+Enter hotkey...")
                # Attempt 2: Focus the composer and press Control+Enter
                try:
                    composer.focus()
                    with page.expect_response(lambda response: "CreateTweet" in response.url, timeout=post_timeout_ms) as response_info:
                        page.keyboard.press("Control+Enter")
                    response_text = response_info.value.text()
                except Exception as hotkey_err:
                    st.warning(f"[{profile['id']}] Hotkey submission also timed out: {hotkey_err}")

            if response_text:
                st.info(f"[{profile['id']}] Intercepted CreateTweet response (first 200 chars): {response_text[:200]}")
                try:
                    data = json.loads(response_text)
                    if "errors" in data and not data.get("data", {}).get("create_tweet"):
                        err_items = data.get("errors", [])
                        err_msg = err_items[0].get("message", "API Error") if err_items else "Unknown error"
                        err_code = err_items[0].get("code", "") if err_items else ""
                        st.error(f"[{profile['id']}] CreateTweet rejected by X: {err_msg} (code: {err_code})")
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
                            st.info(f"[{profile['id']}] Recovered tweet from toast notification: {published_post_url}")
                except Exception: pass

            if not posted_tweet_id and not published_post_url:
                # Fallback: check destination feed (community feed if selected_group_url, or user profile)
                try:
                    twitter_handle = profile.get("username", "").strip()
                    if selected_group_url:
                        check_url = f"https://x.com{selected_group_url}" if selected_group_url.startswith("/") else selected_group_url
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
                                st.info(f"[{profile['id']}] Recovered tweet from feed: {published_post_url}")
                except Exception: pass

            if not posted_tweet_id and not published_post_url:
                st.error(f"[{profile['id']}] Submission timed out. Outcome is uncertain. Post may have been published.")
                _log_uncertain()
                return "UNCERTAIN"
                    
            time.sleep(random.uniform(4.0, 6.5))
            st.success(f"[{profile['id']}] Content published! (Intercepted ID: {posted_tweet_id or 'Unknown'})")
            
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
                    st.info(f"[{profile['id']}] Waiting for post to appear to add {len(comments_to_post)} comment(s)...")
                    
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
                            st.warning(f"[{profile['id']}] Toast not found.")
                            
                            # Fallback 1: Use the intercepted network ID!
                            if posted_tweet_id:
                                st.info(f"[{profile['id']}] Using intercepted Tweet ID to navigate directly...")
                                try:
                                    twitter_handle = page.locator('a[data-testid="AppTabBar_Profile_Link"]').first.get_attribute('href')
                                    expected_post_url = f"{twitter_handle}/status/{posted_tweet_id}"
                                except Exception as profile_e:
                                    st.warning(f"Failed to get handle: {profile_e}")
                                    expected_post_url = f"/x/status/{posted_tweet_id}"
                                page.goto(f"https://x.com{expected_post_url}", referer="https://x.com/home", wait_until="domcontentloaded")
                                
                            # Fallback 2: The original profile scraping method
                            else:
                                st.warning(f"[{profile['id']}] Navigating to Profile as a last resort...")
                                try:
                                    page.wait_for_timeout(2000)
                                    profile_tab = page.locator('a[data-testid="AppTabBar_Profile_Link"]').first
                                    profile_href = profile_tab.get_attribute('href')

                                    if "compose/post" in page.url or page.locator('div[data-testid="tweetTextarea_0"]').count() > 0:
                                        st.warning(f"[{profile['id']}] Post seems to have failed (compose modal still open). Skipping comments.")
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
                                        st.warning(f"[{profile['id']}] Post not found on profile, refreshing...")
                                        page.reload(wait_until="domcontentloaded")
                                        page.wait_for_selector('article[data-testid="tweet"]', state="visible", timeout=15000)
                                        page.wait_for_timeout(3000)
                                        first_tweet = page.locator(f'article[data-testid="tweet"] a[href*="{profile_href}/status/"]').first
                                    
                                    first_tweet.wait_for(state="visible", timeout=10000)
                                    expected_post_url = first_tweet.get_attribute("href")
                                    first_tweet.click(force=True)
                                    
                                except Exception as inner_e:
                                    st.error(f"[{profile['id']}] Could not locate our post in profile feed: {inner_e}")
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
                            st.warning(f"[{profile['id']}] Warning: URL wait timed out. Checking current URL...")
                        
                        if "/status/" not in page.url:
                            raise Exception(f"Failed to navigate to the post. Current URL: {page.url}. Aborting comment to prevent main feed spam.")
                            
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
                                st.warning(f"[{profile['id']}] Alert: Navigated away from post status page to {page.url}! Aborting remaining comments to prevent main feed spam.")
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
                            
                            # Insert text into the editor
                            page.keyboard.insert_text(c_text)
                            time.sleep(1.0)
                            
                            reply_btn = page.locator('button[data-testid="tweetButtonInline"]').first
                            for _ in range(10):
                                if not reply_btn.is_disabled():
                                    break
                                time.sleep(0.5)
                                
                            comment_success = False
                            try:
                                with page.expect_response(lambda r: "CreateTweet" in r.url, timeout=12000) as resp:
                                    if not reply_btn.is_disabled():
                                        reply_btn.click(position={"x": random.randint(10, 30), "y": random.randint(5, 15)})
                                    else:
                                        reply_area.focus()
                                        page.keyboard.press("Control+Enter")
                                        
                                if resp.value.status == 200:
                                    comment_success = True
                                    st.success(f"[{profile['id']}] Comment {idx+1}/{len(comments_to_post)} published successfully.")
                            except Exception as c_err:
                                st.warning(f"[{profile['id']}] Comment {idx+1} network wait error: {c_err}")
                                
                            time.sleep(random.uniform(2.5, 4.0))
                            # Dismiss any post-reply upsell modal
                            try:
                                page.keyboard.press("Escape")
                            except Exception:
                                pass
                    except Exception as e:
                        try: page.screenshot(path=f"debug_comments_{profile['id']}.png")
                        except: pass
                        st.warning(f"[{profile['id']}] Could not add comments: {e} (Screenshot saved as debug_comments_{profile['id']}.png)")

            if not published_post_url and "/status/" in page.url:
                published_post_url = page.url

            time.sleep(random.uniform(3.0, 5.0))
            if return_post_url:
                return published_post_url or True
            return True
            
        except Exception as e:
            st.error(f"Browser launch error: {e}")
            return False
        finally:
            if context: 
                try:
                    context.close()
                except Exception:
                    pass

def process_auto_responder(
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
    """Auto-replies to messages in Priority and Hidden tabs with AI or fallback, reshuffling promo links across chats."""
    import female_profile_vault
    if not female_profile_vault.is_amy_profile(profile):
        st.warning(f"Skipping {profile.get('id', 'Unknown')}: Profile does not have the name 'Amy'. Auto-responder is restricted to Amy accounts.")
        return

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
    
    sync_playwright, _ = _get_playwright()
    with sync_playwright() as p:
        context = None
        if is_session_locked(user_data_dir):
            st.error(f"Browser locked for {profile['id']}")
            return False
            
        try:
            context = safe_launch_persistent_context(
                p,
                user_data_dir=user_data_dir,
                channel="chrome",
                headless=False,
                args=[
                    "--disable-blink-features=AutomationControlled", "--enable-unsafe-webgpu", "--ignore-gpu-blocklist", "--enable-features=Vulkan", "--use-angle=swiftshader", "--use-vulkan=swiftshader", "--use-gl=swiftshader",
                    "--disable-infobars",
                    "--disable-features=Translate",
                    "--disable-sync"
                ],
                viewport={"width": random.choice([1366, 1440, 1920, 1536]), "height": random.choice([768, 900, 1080, 864])},
                ignore_default_args=["--enable-automation"], permissions=["camera", "microphone"], user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            )
            context.add_init_script("Object.defineProperty(navigator, 'webdriver', { get: () => undefined }); Object.defineProperty(navigator, 'gpu', { get: () => undefined }); Object.defineProperty(navigator, 'platform', { get: () => 'Win32' }); Object.defineProperty(navigator, 'deviceMemory', { get: () => 8 }); Object.defineProperty(navigator, 'hardwareConcurrency', { get: () => 8 });")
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
                                route.continue_()
                            page.route('**/*', smart_route)
            except: pass
            page = context.new_page()

            pass  # Stealth removed to fix Prelude crash
            context.set_default_navigation_timeout(60000)
            
            # X Message Requests URL
            # Scrape main inbox first to build a whitelist of already-accepted users
            st.info(f"[{profile['id']}] Scraping main inbox for already-accepted users...")
            page.goto("https://x.com/messages", wait_until="domcontentloaded")
            human_pause(4.0, 6.0)

            # Solve any passcode / PIN challenge (onboarding or unlock) on main inbox
            try:
                from account_login import handle_x_chat_passcode
                if handle_x_chat_passcode:
                    handle_x_chat_passcode(page, profile.get("id"), passcode=unlock_password, log_fn=lambda m: st.info(m))
            except Exception as pc_err:
                st.warning(f"Passcode handler note: {pc_err}")
            
            try:
                pwd_input = page.locator('input[type="password"], input[name="pin"], input[placeholder*="password" i], input[placeholder*="pin" i]').first
                pwd_input.wait_for(state="visible", timeout=3000)
                st.info(f"[{profile['id']}] Found standard chat lock screen on main inbox. Entering password...")
                pwd_input.fill(unlock_password)
                human_pause(1.5, 3.0)
                page.keyboard.press("Enter")
                human_pause(3.0, 5.0)
            except Exception:
                try:
                    passcode_text = page.get_by_text("Enter Passcode").first
                    passcode_text.wait_for(state="visible", timeout=10000)
                    st.info(f"[{profile['id']}] Found Encrypted DM Passcode screen. Typing PIN...")
                    pin_inputs = page.locator('div[data-testid="pin-code-input-container"] input')
                    try: pin_inputs.first.wait_for(state="attached", timeout=5000)
                    except: pass
                    if pin_inputs.count() >= 4:
                        for i in range(4):
                            if i < len(unlock_password):
                                pin_inputs.nth(i).focus()
                                page.keyboard.press(unlock_password[i])
                                human_pause(0.2, 0.4)
                    else:
                        box = passcode_text.bounding_box()
                        if box: page.mouse.click(box['x'] + box['width'] / 2, box['y'] + box['height'] + 60)
                        else: page.mouse.click(500, 500)
                        for char in unlock_password:
                            page.keyboard.press(char)
                            human_pause(0.2, 0.4)
                    human_pause(1.0, 2.0)
                    page.keyboard.press("Enter")
                    human_pause(3.0, 5.0)
                except Exception: pass
                
            accepted_users_whitelist = set()
            try:
                page.wait_for_selector('[data-testid^="dm-conversation-item-"], [data-testid="conversation"]', timeout=5000)
                # Scrape while scrolling to catch virtualized DOM elements
                for _ in range(12):
                    main_convos = page.locator('[data-testid^="dm-conversation-item-"], [data-testid="conversation"]')
                    for i in range(main_convos.count()):
                        try:
                            name = main_convos.nth(i).inner_text().split('\n')[0].strip()
                            accepted_users_whitelist.add(name)
                        except Exception: pass
                    page.keyboard.press("PageDown")
                    human_pause(1.0, 2.0)
                st.success(f"[{profile['id']}] Whitelisted {len(accepted_users_whitelist)} users from main inbox.")
            except Exception as e:
                # Check if we hit a login screen or Cloudflare instead of an empty inbox
                if page.locator('input[autocomplete="username"]').count() > 0 or \
                   page.get_by_text("Verify you are human").count() > 0 or \
                   page.get_by_text("Continue with Google").count() > 0:
                    st.error(f"[{profile['id']}] Account is logged out or blocked by Cloudflare! Aborting.")
                    try: page.screenshot(path=f"debug_inbox_{profile['id']}.png")
                    except: pass
                    with open("login_needed.json", "w") as f:
                        json.dump({"id": profile['id'], "user_data_dir": profile['user_data_dir']}, f)
                    raise Exception("Account requires manual login or Cloudflare bypass.")
                
                st.warning(f"[{profile['id']}] Main inbox is empty or loading took too long. Proceeding...")
                try: page.screenshot(path=f"debug_inbox_{profile['id']}.png")
                except: pass

            # X Message Requests URL
            st.info(f"[{profile['id']}] Navigating to message requests...")
            page.goto("https://x.com/messages/requests", wait_until="domcontentloaded")
            human_pause(4.0, 6.0)

            # Solve any passcode / PIN challenge on message requests
            try:
                from account_login import handle_x_chat_passcode
                if handle_x_chat_passcode:
                    handle_x_chat_passcode(page, profile.get("id"), passcode=unlock_password, log_fn=lambda m: st.info(m))
            except Exception as pc_err:
                st.warning(f"Passcode handler note: {pc_err}")
            
            try:
                pwd_input = page.locator('input[type="password"], input[name="pin"], input[placeholder*="password" i], input[placeholder*="pin" i]').first
                pwd_input.wait_for(state="visible", timeout=3000)
                st.info(f"[{profile['id']}] Found standard chat lock screen. Entering password...")
                pwd_input.fill(unlock_password)
                human_pause(1.5, 3.0)
                page.keyboard.press("Enter")
                human_pause(3.0, 5.0)
            except Exception:
                try:
                    passcode_text = page.get_by_text("Enter Passcode").first
                    passcode_text.wait_for(state="visible", timeout=10000)
                    st.info(f"[{profile['id']}] Found Encrypted DM Passcode screen. Typing PIN...")
                    pin_inputs = page.locator('div[data-testid="pin-code-input-container"] input')
                    if pin_inputs.count() >= 4:
                        for i in range(4):
                            if i < len(unlock_password):
                                pin_inputs.nth(i).focus()
                                page.keyboard.press(unlock_password[i])
                                human_pause(0.2, 0.4)
                    else:
                        box = passcode_text.bounding_box()
                        if box: page.mouse.click(box['x'] + box['width'] / 2, box['y'] + box['height'] + 60)
                        else: page.mouse.click(500, 500)
                        for char in unlock_password:
                            page.keyboard.press(char)
                            human_pause(0.2, 0.4)
                    human_pause(1.0, 2.0)
                    page.keyboard.press("Enter")
                    human_pause(3.0, 5.0)
                except Exception: pass
            
            tabs_to_check = []
            if check_priority: tabs_to_check.append("Priority")
            if check_hidden: tabs_to_check.append("Hidden")
            
            processed_unified_list = False
            
            
            for tab_name in tabs_to_check:
                st.info(f"[{profile['id']}] Processing '{tab_name}' tab...")
                try:
                    if tab_name == "Priority":
                        # On /messages/requests, X opens the primary (Priority) list by default.
                        p_sel = "[role='tab']:has-text('Priority'):visible, a:has-text('Priority'):visible, span:text-is('Priority'):visible"
                        try:
                            p_tab = page.locator(p_sel).first
                            if p_tab.is_visible(timeout=2000):
                                p_tab.click()
                                human_pause(1.5, 3.0)
                        except Exception:
                            pass
                    elif tab_name == "Hidden":
                        h_sel = "button[data-testid='dm-message-requests-other-button']:visible, button:has-text('Other'):visible, [role='button']:has-text('Other'):visible, [role='tab']:has-text('Other'):visible, [role='tab']:has-text('Hidden'):visible, a:has-text('Other'):visible"
                        try:
                            h_tab = page.locator(h_sel).first
                            if h_tab.is_visible(timeout=3500):
                                h_tab.click()
                                human_pause(2.0, 4.0)
                            else:
                                st.info(f"[{profile['id']}] 'Other' requests tab not present on screen. Skipping hidden tab.")
                                continue
                        except Exception as e:
                            st.info(f"[{profile['id']}] Note accessing 'Other' requests tab: {e}")
                            continue

                    processed_users = set()
                    
                    # Find conversation list
                    # X uses data-testid="conversation" for each chat in the list
                    while True:
                        try:
                            # Wait up to 10 seconds for conversations OR the empty state to load
                            page.wait_for_selector('[data-testid^="dm-conversation-item-"], [data-testid^="dm-message-request-item-"], [data-testid="conversation"], [data-testid="dm-message-requests-empty"]', timeout=10000)
                        except: pass
                        
                        convos = page.locator('[data-testid^="dm-conversation-item-"], [data-testid^="dm-message-request-item-"], [data-testid="conversation"]')
                        if convos.count() == 0:
                            st.info(f"[{profile['id']}] No more pending conversations found in {tab_name}.")
                            break
                            
                        # Extract handles/names from visible convos
                        visible_convo_names = []
                        for idx in range(convos.count()):
                            try:
                                txt = convos.nth(idx).inner_text()
                                name = txt.split('\n')[0].strip()
                                visible_convo_names.append((idx, name))
                            except Exception: pass                       
                        
                        unprocessed_index = -1
                        current_convo_name = None
                        for i in range(convos.count()):
                            try:
                                # Get the username/text from the first line
                                name = convos.nth(i).inner_text().split('\n')[0].strip()
                            except:
                                name = f"unknown_{i}"
                            
                            if name in accepted_users_whitelist:
                                processed_users.add(name)
                                st.info(f"Skipping {name} as they are already in the main inbox (accepted).")
                                continue
                                
                            if name not in processed_users:
                                unprocessed_index = i
                                current_convo_name = name
                                break
                                
                        if unprocessed_index == -1:
                            st.write(f"No more pending conversations found in {tab_name}.")
                            break
                            
                        convo = convos.nth(unprocessed_index)
                        
                        # PRE-SCREEN: 5-Hour Window & Handled Check
                        try:
                            # 1. Time Check using X's <time> element or text relative time
                            checked_time = False
                            time_el = convo.locator('time').first
                            if time_el.count() > 0:
                                dt_str = time_el.get_attribute('datetime')
                                if dt_str:
                                    dt_str = dt_str.replace('Z', '+00:00')
                                    from datetime import datetime, timezone
                                    msg_time = datetime.fromisoformat(dt_str)
                                    now = datetime.now(timezone.utc)
                                    diff = now - msg_time
                                    checked_time = True
                                    if skip_older_than_hours > 0 and diff.total_seconds() > skip_older_than_hours * 3600:
                                        st.write(f"Message from {current_convo_name} is older than {skip_older_than_hours} hours. Skipping.")
                                        processed_users.add(current_convo_name)
                                        continue
                                        
                            if not checked_time and skip_older_than_hours > 0:
                                raw_text = convo.inner_text()
                                time_match = re.search(r'\b(\d+)\s*(s|m|h|d|w|mo|y)\b', raw_text)
                                if time_match:
                                    val = int(time_match.group(1))
                                    unit = time_match.group(2)
                                    hours_ago = 0.0
                                    if unit == 's': hours_ago = float(val) / 3600.0
                                    elif unit == 'm': hours_ago = float(val) / 60.0
                                    elif unit == 'h': hours_ago = float(val)
                                    elif unit == 'd': hours_ago = float(val * 24)
                                    elif unit == 'w': hours_ago = float(val * 24 * 7)
                                    elif unit == 'mo': hours_ago = float(val * 24 * 30)
                                    elif unit == 'y': hours_ago = float(val * 24 * 365)
                                    if hours_ago > skip_older_than_hours:
                                        st.write(f"Message from {current_convo_name} is {hours_ago:.1f}h old (> {skip_older_than_hours}h). Skipping.")
                                        processed_users.add(current_convo_name)
                                        continue
                                        
                            # 2. Handled Check
                            convo_text = convo.inner_text().lower()
                            if "you accepted the request" in convo_text or "you sent" in convo_text or "you:" in convo_text:
                                st.write("Conversation shows as already handled in the list. Skipping instantly.")
                                processed_users.add(current_convo_name)
                                continue
                        except Exception as e:
                            st.write(f"Error during pre-screen check for {current_convo_name}: {e}")
                            print(f"Error during pre-screen check for {current_convo_name}: {e}")
                        convo.click()
                        human_pause(1.5, 3.0)
                        
                        # Handle hidden/suspicious content by clicking 'View' if it exists
                        try:
                            view_btn = page.get_by_role("button", name="View", exact=True).last
                            view_btn.wait_for(state="visible", timeout=1500)
                            view_btn.click()
                            st.write("Clicked 'View' to reveal hidden/suspicious message.")
                            human_pause(1.0, 2.0)
                        except Exception:
                            pass
                        
                        # Check if it's a fresh request by looking for the Accept button
                        needs_reply = False
                        
                        # NEW SAFETY CHECK: Look if we already sent our exact reply
                        try:
                            # Extract the first few words to avoid issues with X turning links into HTML cards
                            first_words = " ".join(final_reply.split()[:3])
                            if page.get_by_text(first_words).count() > 0:
                                st.write("Our automated reply is already present in this chat. Skipping to prevent double messages.")
                                processed_users.add(current_convo_name)
                                continue
                        except Exception:
                            pass
                            
                        try:
                            # Use a stricter selector for the Accept button
                            accept_btn = page.get_by_role("button", name="Accept", exact=True).last
                            # Wait 3 seconds to see if the Accept button appears
                            accept_btn.wait_for(state="visible", timeout=3000)
                            accept_btn.click()
                            human_pause(1.5, 3.0)
                            needs_reply = True
                        except:
                            pass # No Accept button means it's already accepted or not a valid request
                            
                        if not needs_reply:
                            st.write("Conversation is already accepted or missing 'Accept'. Skipping to prevent duplicate replies.")
                            processed_users.add(current_convo_name)
                            continue # Skip reply and move to the next conversation index without reloading the page
                            
                        # Pick next reshuffled link for this chat
                        assigned_link = shuffled_links[link_cursor % len(shuffled_links)]
                        link_cursor += 1
                        st.write(f"Assigned reshuffled link for {current_convo_name}: `{assigned_link}`")
                        
                        reply_to_send = format_promo_message(universal_msg, assigned_link, clean=True)
                        
                        if use_ollama:
                            try:
                                from ai_responder import generate_ai_reply
                                incoming_text = ""
                                try:
                                    bubbles = page.locator('div[data-testid="messageEntry"], div[data-testid="tweetText"]').all_inner_texts()
                                    filtered_bubbles = [b.strip() for b in bubbles if b.strip() and not b.startswith("You accepted") and not b.startswith("Seen")]
                                    if filtered_bubbles:
                                        incoming_text = filtered_bubbles[-1]
                                except Exception: pass
                                
                                if not incoming_text:
                                    has_media = page.locator('div[data-testid="messageEntry"] img, div[data-testid="messageEntry"] video, [data-testid="tweetPhoto"], [data-testid="videoPlayer"], [aria-label*="Image" i], [aria-label*="Sticker" i], [aria-label*="GIF" i]').count() > 0
                                    if has_media:
                                        incoming_text = "[User sent a photo or sticker]"
                                    elif convo_text:
                                        incoming_text = convo_text
                                    
                                st.write(f"Generating Ollama AI reply for: *'{incoming_text[:60]}...'*")
                                ai_reply = generate_ai_reply(
                                    incoming_msg=incoming_text,
                                    promo_link=assigned_link,
                                    model=ollama_model,
                                    custom_prompt=system_prompt
                                )
                                if ai_reply and ai_reply.strip():
                                    st.write(f"AI Reply generated: **{ai_reply.strip()}**")
                                    reply_to_send = ai_reply.strip()
                                else:
                                    st.write("AI generation returned empty -> using universal fallback with link.")
                            except Exception as ai_e:
                                st.write(f"AI responder note: {ai_e}")
                        
                        st.write(f"Replying with: {reply_to_send}")
                        
                        # Focus editor and reply
                        try:
                            # Give the chat pane a few seconds to fully render
                            human_pause(1.5, 3.0)
                            
                            all_textboxes = page.locator('div[role="textbox"], textarea')
                            visible_boxes = []
                            for i in range(all_textboxes.count()):
                                box = all_textboxes.nth(i)
                                if box.is_visible():
                                    visible_boxes.append(box)
                            
                            if not visible_boxes:
                                raise Exception("No visible text input fields found on screen.")
                                
                            # The chat composer is always the lowest textbox on the screen, so we take the last visible one
                            editor = visible_boxes[-1]
                            editor.click(timeout=3000)
                            human_pause(0.5, 1.5)
                            
                            # 1 & 2. Unified String Compilation & Human-like UI Injection
                            try:
                                from auto_responder_bg import human_typing
                                human_typing(page, editor, reply_to_send, log_fn=st.write)
                            except Exception:
                                editor.fill(reply_to_send)
                            human_pause(0.5, 1.0)
                            editor.press("Space")
                            editor.press("Backspace")
                            
                            # 3. Submission Synchronization
                            # Introduce explicit wait state to allow frontend event hooks to process the payload
                            human_pause(1.5, 3.0)
                            
                            # Explicitly target and click the physical 'Send' button for 100% reliability
                            try:
                                send_btn = page.locator('div[data-testid="dmComposerSendButton"], button[aria-label="Send"], div[aria-label="Send"]').last
                                send_btn.wait_for(state="visible", timeout=3000)
                                send_btn.click(timeout=3000)
                            except Exception:
                                # Fallback to Enter key if the button cannot be located
                                editor.press("Enter")
                                
                            # CRITICAL: Wait long enough for the network request to finish!
                            # If we navigate away too quickly, the browser aborts the API call.
                            human_pause(4.0, 6.0)
                            
                        except Exception as e:
                            st.warning(f"Could not find message input for this conversation: {e}")
                        
                        processed_users.add(current_convo_name)
                        
                        # Go back to requests list
                        page.goto("https://x.com/messages/requests", wait_until="domcontentloaded")
                        human_pause(3.0, 5.0)
                        
                        # Re-select 'Other' tab if checking Hidden
                        if tab_name == "Hidden":
                            try:
                                h_sel = "button[data-testid='dm-message-requests-other-button']:visible, button:has-text('Other'):visible, [role='button']:has-text('Other'):visible, [role='tab']:has-text('Other'):visible, [role='tab']:has-text('Hidden'):visible, a:has-text('Other'):visible"
                                h_tab = page.locator(h_sel).first
                                if h_tab.is_visible(timeout=3500):
                                    h_tab.click()
                                    human_pause(2.0, 4.0)
                            except Exception:
                                st.warning(f"Could not re-select the 'Other' tab. Moving to next.")
                            
                        # We reloaded the page, so the DOM shifted. Reset the processed list to start from the top again.
                        # processed_users.clear() # Preserved across reloads to prevent O(N^2) checking
                            
                except Exception as e:
                    st.warning(f"Finished or encountered issue in {tab_name} tab: {e}")
                    
        except Exception as e:
            st.error(f"Browser launch failed: {e}")
        finally:
            if context:
                try:
                    context.close()
                except:
                    pass

# --- Streamlit Dashboard UI Setup ---


# Custom CSS for a professional, sleek UI
st.markdown("""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

    /* Main Typography */
    @import url('https://fonts.googleapis.com/css2?family=Material+Symbols+Rounded:opsz,wght,FILL,GRAD@24,400,0,0');
    .material-symbols-rounded {
      font-variation-settings: 'FILL' 1, 'wght' 400, 'GRAD' 0, 'opsz' 24;
      vertical-align: middle;
      font-size: 1.1em;
    }
    /* Premium App Background */
    .stApp {
        background: radial-gradient(circle at top left, #1a1a24 0%, #09090b 100%);
    }
    .stApp {
        font-family: 'Inter', sans-serif;
    }
    
    /* Hide Streamlit Branding */
    #MainMenu {visibility: hidden;}
    header {visibility: hidden;}
    footer {visibility: hidden;}

    /* Sleek Sidebar / Glassmorphism */
    section[data-testid="stSidebar"] {
        border-right: 1px solid #27272a;
        background: rgba(24, 24, 27, 0.6) !important;
        backdrop-filter: blur(12px);
        -webkit-backdrop-filter: blur(12px);
    }
    section[data-testid="stSidebar"] hr {
        border-color: #27272a;
    }

    /* Style Streamlit Alerts */
    div[data-testid="stAlert"] {
        border-radius: 8px;
        border: 1px solid rgba(255,255,255,0.05) !important;
        box-shadow: 0 4px 20px rgba(0,0,0,0.3);
    }

    /* Forms and Containers (Premium Dark Cards) */
    div[data-testid="stForm"] {
        background-color: #121214;
        border-radius: 12px;
        padding: 24px;
        box-shadow: 0 8px 30px rgba(0, 0, 0, 0.4);
        border: 1px solid #27272a;
    }

    /* Expanders */
    /* Metric Cards */
    div[data-testid="stMetric"] {
        background-color: rgba(24, 24, 27, 0.4);
        border: 1px solid #27272a;
        padding: 15px 20px;
        border-radius: 8px;
        box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);
    }
    div[data-testid="stMetric"] label {
        color: #a1a1aa !important;
        font-weight: 500;
    }
    div[data-testid="stMetric"] div[data-testid="stMetricValue"] {
        color: #ffffff;
        font-weight: 700;
        font-size: 1.8rem;
    }
    div[data-testid="stExpander"] {
        background-color: #121214;
        border-radius: 10px;
        border: 1px solid #27272a;
        overflow: hidden;
        margin-bottom: 16px;
        transition: border-color 0.2s;
    }
    div[data-testid="stExpander"]:hover {
        border-color: #3f3f46;
    }
    div[data-testid="stExpander"] details summary {
        padding: 16px 20px;
        font-weight: 500;
        background-color: #121214;
        color: #ededed;
        transition: all 0.2s;
    }
    div[data-testid="stExpander"] details summary:hover {
        background-color: #18181b;
        color: #6366f1;
    }

    /* Headers */
    h1, h2, h3 {
        color: #f8fafc;
        font-weight: 700;
        letter-spacing: -0.02em;
    }

    /* Modern Buttons */
    .stButton>button {
        border-radius: 6px;
        font-weight: 500;
        transition: all 0.2s;
        border: 1px solid #3f3f46;
        background-color: #18181b;
        color: #e4e4e7;
    }
    .stButton>button:hover {
        border-color: #52525b;
        background-color: #27272a;
        color: #ffffff;
    }
    /* Primary Buttons (Neon Glow) */
    .stButton>button[kind="primary"] {
        background: #4f46e5 !important;
        color: white !important;
        border: 1px solid #4338ca !important;
        box-shadow: 0 0 15px rgba(79, 70, 229, 0.3) !important;
    }
    .stButton>button[kind="primary"]:hover {
        background: #6366f1 !important;
        border: 1px solid #4f46e5 !important;
        box-shadow: 0 0 20px rgba(99, 102, 241, 0.5) !important;
        transform: translateY(-1px);
    }

    /* Inputs */
    .stTextArea>div>div>textarea, .stTextInput>div>div>input, .stSelectbox>div>div>div {
        border-radius: 6px;
        border: 1px solid #27272a;
        background-color: #18181b;
        padding: 10px 14px;
        font-size: 14px;
        color: #ededed;
        transition: all 0.2s;
    }
    .stTextArea>div>div>textarea:focus, .stTextInput>div>div>input:focus, .stSelectbox>div>div>div:focus {
        border-color: #6366f1;
        background-color: #121214;
        box-shadow: 0 0 0 2px rgba(99, 102, 241, 0.2);
    }

    /* Modern Apple-style Segmented Tabs */
    .stTabs [data-baseweb="tab-list"] {
        background-color: #18181b;
        border-radius: 8px;
        padding: 4px;
        gap: 4px;
        border: 1px solid #27272a;
    }
    .stTabs [data-baseweb="tab"] {
        border-radius: 6px;
        padding: 8px 24px;
        font-weight: 500;
        color: #a1a1aa;
        background: transparent;
        border: none;
        transition: all 0.2s ease;
    }
    .stTabs [data-baseweb="tab"][aria-selected="true"] {
        background-color: #27272a !important;
        color: #ffffff !important;
        box-shadow: 0 2px 4px rgba(0,0,0,0.2);
    }
    .stTabs [data-baseweb="tab-highlight"] {
        display: none;
    }
    
    /* Dividers */
    /* Modern Chat Messages */
    div[data-testid="stChatMessage"] {
        background-color: #1a1a1e;
        border-radius: 12px;
        padding: 10px 16px;
        margin-bottom: 12px;
        border: 1px solid #27272a;
        box-shadow: 0 2px 5px rgba(0,0,0,0.2);
    }
    /* Differentiate User (Creator) vs Assistant (You) */
    div[data-testid="stChatMessage"]:nth-child(even) {
        background-color: #1e1b4b; /* Subtle indigo tint for AI/You */
        border-color: #3730a3;
    }
    hr {
        margin: 2rem 0;
        border-color: #27272a;
    }
    </style>
""", unsafe_allow_html=True)

with st.sidebar:
    st.header(":material/emergency: System Alerts")
    
    # --- CAPTCHA ALERT SECTION ---
    if os.path.exists("captcha_alert.png") and os.path.exists("bot_status.json"):
        try:
            with open("bot_status.json", "r") as f:
                status_data = json.load(f)
            
            st.error(f"Profile '{status_data.get('profile', 'Unknown')}' ({status_data.get('username', 'Unknown')}) is paused for verification!")
            st.warning("Please scan this QR code with your phone camera. Bot resumes in 3 min.")
            st.image("captcha_alert.png", use_container_width=True)
            
            c_alert1, c_alert2 = st.columns(2)
            if c_alert1.button("Refresh Status"):
                st.rerun()
            if c_alert2.button("Dismiss Alert"):
                try:
                    if os.path.exists("captcha_alert.png"): os.remove("captcha_alert.png")
                    if os.path.exists("bot_status.json"): os.remove("bot_status.json")
                except Exception: pass
                st.rerun()
                
            st.divider()
        except Exception as e:
            pass
    # -----------------------------
    
    # --- LOGIN NEEDED ALERT ---
    if os.path.exists("login_needed.json"):
        try:
            with open("login_needed.json", "r") as f:
                login_data = json.load(f)
            
            st.warning(f":material/warning: Profile '{login_data.get('id', 'Unknown')}' logged out / Cloudflare check!")
            st.write("Open browser, resolve issue, and close window.")
            
            if st.button("Open Visible Browser", key="btn_login_needed"):
                with st.spinner("Opening browser..."):
                    success, message = setup_persistent_session(login_data['user_data_dir'], "https://x.com")
                    if success:
                        st.success(message)
                        if os.path.exists("login_needed.json"):
                            os.remove("login_needed.json")
                        time.sleep(2)
                        st.rerun()
                    else:
                        st.error(message)
                        
            if st.button("Dismiss Alert", key="btn_dismiss_login"):
                if os.path.exists("login_needed.json"):
                    os.remove("login_needed.json")
                st.rerun()
                
            st.divider()
        except Exception as e:
            pass
    # -----------------------------
    
    if not os.path.exists("captcha_alert.png") and not os.path.exists("bot_status.json") and not os.path.exists("login_needed.json"):
        st.success("No active security verifications or alerts. Everything is running smoothly.")


if "current_page" not in st.session_state:
    st.session_state.current_page = "Dashboard"

with st.sidebar:
    st.header(":material/dashboard: Navigation")
    
    st.subheader("ACCOUNTS")
    if st.button("Manage Accounts", use_container_width=True): st.session_state.current_page = "Manage Accounts"
    if st.button("Account Creator & Login", use_container_width=True): st.session_state.current_page = "Account Creator"
    
    st.subheader("PUBLISHING")
    if st.button("Publish Dashboard", use_container_width=True): st.session_state.current_page = "Publish Dashboard"
    if st.button("Content Framework", use_container_width=True): st.session_state.current_page = "Content Framework"
    
    st.subheader("AUTOMATION")
    if st.button("Auto-Responder", use_container_width=True): st.session_state.current_page = "Auto-Responder"
    if st.button("Promo Automation", use_container_width=True): st.session_state.current_page = "Promo Media"
    
    st.subheader("GROWTH")
    if st.button("Creator Leads", use_container_width=True): st.session_state.current_page = "Creator Leads"

    st.subheader("THREADS (META)")
    if st.button("Threads Engine", use_container_width=True): st.session_state.current_page = "Threads Engine"

page = st.session_state.current_page


@st.cache_data(show_spinner=False)
def _load_profiles_cached(_mtime):
    try:
        with open("profiles.json", "r") as f:
            profs = json.load(f)
            for p in profs:
                p.setdefault("status", "Active")
            return profs
    except FileNotFoundError:
        return []

def load_profiles():
    mtime = os.path.getmtime("profiles.json") if os.path.exists("profiles.json") else 0.0
    return _load_profiles_cached(mtime)

import queue_syncer
sync_accounts_to_queued_jobs = queue_syncer.sync_accounts_to_queued_jobs

def save_profiles(data):
    with open("profiles.json", "w") as f: 
        json.dump(data, f, indent=4)
    _load_profiles_cached.clear()
    try:
        sync_accounts_to_queued_jobs()
    except Exception: pass

if os.path.exists("batch_creator.stop"):
    try:
        import batch_account_creator
        batch_account_creator.BatchAccountRunner.get_instance().stop()
        try: os.remove("batch_creator.stop")
        except Exception: pass
    except Exception: pass

profiles_data = load_profiles()

COMMUNITY_ASSIGNMENTS_FILE = "community_assignments.json"

@st.cache_data(show_spinner=False)
def _load_community_assignments_cached(_mtime):
    if os.path.exists(COMMUNITY_ASSIGNMENTS_FILE):
        try:
            with open(COMMUNITY_ASSIGNMENTS_FILE, "r") as f:
                return json.load(f)
        except Exception:
            pass
    return {}

def load_community_assignments():
    mtime = os.path.getmtime(COMMUNITY_ASSIGNMENTS_FILE) if os.path.exists(COMMUNITY_ASSIGNMENTS_FILE) else 0.0
    return _load_community_assignments_cached(mtime)

def save_community_assignments(assignments):
    try:
        with open(COMMUNITY_ASSIGNMENTS_FILE, "w") as f:
            json.dump(assignments, f, indent=4)
        _load_community_assignments_cached.clear()
    except Exception:
        pass

# --- GLOBAL STATE INITIALIZATION ---
if "drafted_messages" not in st.session_state:
    st.session_state.drafted_messages = {}
if "drafted_comments" not in st.session_state:
    st.session_state.drafted_comments = {}
if "pool_selections" not in st.session_state:
    st.session_state.pool_selections = load_community_assignments()

@st.cache_data(show_spinner=False)
def _load_communities_cache_cached(_comm_mtime, _prof_mtime, active_ids_tuple):
    cache = {}
    try:
        with open("communities_cache.json", "r") as f:
            raw_cache = json.load(f)
            active_ids = set(active_ids_tuple)
            for k, v in raw_cache.items():
                if k in active_ids:
                    if isinstance(v, dict):
                        cache[k] = v
                    elif isinstance(v, list):
                        d = {}
                        for item in v:
                            if isinstance(item, dict) and item.get("name"):
                                d[item["name"]] = item
                        cache[k] = d
                    else:
                        cache[k] = {}
            if len(cache) != len(raw_cache) or any(not isinstance(v, dict) for v in raw_cache.values()):
                with open("communities_cache.json", "w") as out_f:
                    json.dump(cache, out_f, indent=4)
    except Exception:
        pass
    return cache

_comm_mtime = os.path.getmtime("communities_cache.json") if os.path.exists("communities_cache.json") else 0.0
_prof_mtime = os.path.getmtime("profiles.json") if os.path.exists("profiles.json") else 0.0
_active_ids_tuple = tuple(sorted(p["id"] for p in profiles_data)) if profiles_data else ()
communities_cache = _load_communities_cache_cached(_comm_mtime, _prof_mtime, _active_ids_tuple)
# -----------------------------------


class LocalFileWrapper:
    def __init__(self, p):
        self.path = p
        self.name = os.path.basename(p)
    def getbuffer(self):
        with open(self.path, "rb") as f: return f.read()

# TAB 1: DAILY POSTING INTERFACE

if page == "Dashboard":
    st.header(":material/dashboard: Dashboard Overview")
    
    # Calculate metrics
    total_accounts = len(profiles_data)
    active_accounts = len([p for p in profiles_data if p.get('status') != 'Disabled'])
    
    total_comms = sum(len(c) for c in communities_cache.values()) if communities_cache else 0
    accts_with_comms = len([p for p, c in communities_cache.items() if len(c) > 0])
    
    import json
    total_leads = 0
    high_match = 0
    try:
        with open("creator_leads.json", "r") as f:
            leads = json.load(f)
            total_leads = len(leads)
            high_match = len([l for l in leads if l.get('classification') == 'high_match'])
    except: pass
    
    queued_jobs = 0
    try:
        with open("scheduled_queue.json", "r") as f:
            queued_jobs = len(json.load(f))
    except: pass

    # Layout
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Total Accounts", total_accounts, f"{active_accounts} Active")
    col2.metric("Assigned Communities", total_comms, f"{accts_with_comms} Accts mapped")
    col3.metric("Queued Jobs", queued_jobs)
    col4.metric("Creator Leads", total_leads, f"{high_match} High Match")
    
    st.divider()
    st.subheader("Recent Activity")
    # Fake some activity for the dashboard UI if no real activity log exists yet
    try:
        with open("history_log.json", "r") as f:
            history = json.load(f)
            for h in history[-5:]:
                st.info(f"{h.get('date')} - {h.get('action')}")
    except:
        st.write("No recent activity.")
        


if page in ["Publish Dashboard", "Content Framework"]:
    st.header("Post Content Framework")
    if profiles_data:
        profile_options = {p["id"]: p for p in profiles_data}
        
        # --- FIX: New Bulk Auto-Sync Button ---
        sync_accounts = st.multiselect(
            "Select accounts to auto-sync", 
            options=list(profile_options.keys()), 
            default=list(profile_options.keys())
        )
        fetch_triggered = st.button("Auto-Sync Selected Accounts", use_container_width=True)
        if fetch_triggered:
            if not sync_accounts:
                st.warning("Please select at least one account to sync.")
                time.sleep(2)
                st.rerun()
            with st.spinner(f"Fetching communities for {len(sync_accounts)} selected accounts... (Running 3 concurrent bots)"):
                full_cache = {}
                if os.path.exists("communities_cache.json"):
                    try:
                        with open("communities_cache.json", "r") as f:
                            full_cache = json.load(f)
                    except:
                        pass
                
                failed_accounts = []
                import concurrent.futures
                
                # Use the 3 bot chunking logic
                def process_sync_chunk(chunk):
                    chunk_results = []
                    for profile_id, prof in chunk:
                        try:
                            comms = fetch_joined_communities(prof)
                            chunk_results.append((profile_id, comms))
                        except Exception as e:
                            chunk_results.append((profile_id, None))
                    return chunk_results
                
                items = [(p_id, profile_options[p_id]) for p_id in sync_accounts]
                chunk_size = 10
                chunks = [items[i:i + chunk_size] for i in range(0, len(items), chunk_size)]
                
                with concurrent.futures.ThreadPoolExecutor(max_workers=3) as executor:
                    for chunk_res in executor.map(process_sync_chunk, chunks):
                        for profile_id, comms in chunk_res:
                            if comms:
                                full_cache[profile_id] = comms
                            elif profile_id in full_cache and full_cache[profile_id]:
                                pass # Retain valid cached communities without failing
                            else:
                                failed_accounts.append(profile_id)
                                
                with open("communities_cache.json", "w") as f: 
                    json.dump(full_cache, f, indent=4)
                    
                current_failed = st.session_state.get("sync_auth_failed", [])
                if not isinstance(current_failed, list):
                    current_failed = []
                for p_id in sync_accounts:
                    if p_id in current_failed:
                        current_failed.remove(p_id)
                current_failed.extend(failed_accounts)
                st.session_state.sync_auth_failed = current_failed
                
                if not failed_accounts:
                    st.success("Selected accounts synced successfully!")
                
                time.sleep(2)
                st.rerun()
                    
        # Filter out accounts from sync_auth_failed if they already have valid cached communities
        if st.session_state.get("sync_auth_failed"):
            c_cache = {}
            if os.path.exists("communities_cache.json"):
                try:
                    with open("communities_cache.json") as f:
                        c_cache = json.load(f)
                except Exception: pass
            real_failed = [aid for aid in st.session_state.sync_auth_failed if not c_cache.get(aid)]
            st.session_state.sync_auth_failed = real_failed
            if real_failed:
                st.warning(f"Auto-sync was blocked for: {', '.join(real_failed)}. Please use Manual Sync below.")
            
        st.divider()
        st.subheader("Manual Account Sync (Fallback)")
        selected_id = st.selectbox("Select Profile Handle for Manual Sync", options=list(profile_options.keys()))
        current_profile = profile_options[selected_id]
        
        manual_sync = st.button(f":material/visibility: Manual Sync via Visible Browser [{current_profile['id']}]")
        if manual_sync:
            with st.spinner(f"Opening browser for {current_profile['id']}... Please resolve the login/captcha, then wait for 60 seconds."):
                comms = fetch_joined_communities_manual(current_profile)
                if comms:
                    full_cache = {}
                    if os.path.exists("communities_cache.json"):
                        try:
                            with open("communities_cache.json", "r") as f:
                                full_cache = json.load(f)
                        except:
                            pass
                    full_cache[current_profile["id"]] = comms
                    with open("communities_cache.json", "w") as f: 
                        json.dump(full_cache, f, indent=4)
                    st.success(f"Manual sync successful for {current_profile['id']}! Loaded {len(comms)} targets.")
                    
                    if isinstance(st.session_state.get("sync_auth_failed"), list) and current_profile["id"] in st.session_state.sync_auth_failed:
                        st.session_state.sync_auth_failed.remove(current_profile["id"])
                        
                    time.sleep(2)
        if "pool_selections" not in st.session_state or not st.session_state.pool_selections:
            st.session_state.pool_selections = load_community_assignments()

        if not communities_cache:
            st.info("No communities synced yet. Please run the Sync tool to build your interface.")
        else:
            st.divider()
            st.subheader("Account-Specific Content Router")
            st.write("For each account, draft your message and select communities. The system will randomly pick 2 of your selected communities to post to.")
            
            with st.expander(":material/smart_toy: Auto-fill from JSON"):
                st.write("Paste a JSON object to instantly fill the message and comment boxes for your accounts.")
                st.code('''{
  "account 1": {
    "message": "My main post text",
    "comments": "Comment 1---Comment 2"
  }
}''', language="json")
                autofill_json = st.text_area("Auto-fill JSON Content", height=150, key="autofill_input")
                if st.button("Apply Auto-fill"):
                    if autofill_json.strip():
                        try:
                            import json
                            try:
                                parsed_fill = json.loads(autofill_json)
                            except json.JSONDecodeError:
                                # Fallback: User pasted multiple { } objects instead of one big object
                                fixed_json = "[" + re.sub(r'}\s*\{', '},{', autofill_json.strip()) + "]"
                                parsed_list = json.loads(fixed_json)
                                parsed_fill = {}
                                for item in parsed_list:
                                    parsed_fill.update(item)
                                    
                            for acct, data in parsed_fill.items():
                                if "message" in data:
                                    st.session_state.drafted_messages[acct] = data["message"]
                                    st.session_state[f"input_{acct}"] = data["message"]
                                if "comments" in data:
                                    st.session_state.drafted_comments[acct] = data["comments"]
                                    st.session_state[f"comment_{acct}"] = data["comments"]
                            st.success("Successfully applied Auto-fill!")
                            time.sleep(1)
                            st.rerun()
                        except Exception as e:
                            st.error(f"Invalid JSON format. Make sure it's a valid JSON object. Error: {e}")

            with st.expander(":material/save: Save & Load Drafts (Vault)"):
                st.write("Save your currently drafted messages/comments to a growing vault, and reload them later in a randomized order.")
                
                col_save, col_load, col_clear = st.columns(3)
                with col_save:
                    if st.button("Save to Vault"):
                        import os, json
                        drafts_to_save = []
                        for acct in communities_cache.keys():
                            msg = st.session_state.drafted_messages.get(acct, "")
                            cmt = st.session_state.drafted_comments.get(acct, "")
                            if msg or cmt:
                                drafts_to_save.append({"message": msg, "comments": cmt})
                        
                        if drafts_to_save:
                            try:
                                vault = []
                                if os.path.exists("saved_drafts.json"):
                                    with open("saved_drafts.json", "r") as f:
                                        try:
                                            old_data = json.load(f)
                                            if isinstance(old_data, dict):
                                                vault = list(old_data.values())
                                            elif isinstance(old_data, list):
                                                vault = old_data
                                        except: pass
                                
                                vault.extend(drafts_to_save)
                                with open("saved_drafts.json", "w") as f:
                                    json.dump(vault, f)
                                st.success(f"Added {len(drafts_to_save)} drafts! Vault total: {len(vault)}")
                            except Exception as e:
                                st.error(f"Failed to save drafts: {e}")
                        else:
                            st.warning("No drafts to save!")
                
                with col_load:
                    if st.button("Load & Reshuffle Vault"):
                        try:
                            import os, json, random
                            if os.path.exists("saved_drafts.json"):
                                with open("saved_drafts.json", "r") as f:
                                    try:
                                        data = json.load(f)
                                        if isinstance(data, dict):
                                            payloads = list(data.values())
                                        elif isinstance(data, list):
                                            payloads = data
                                        else:
                                            payloads = []
                                    except:
                                        payloads = []
                                
                                if payloads:
                                    random.shuffle(payloads)
                                    
                                    active_accts = list(communities_cache.keys())
                                    for idx, acct in enumerate(active_accts):
                                        data_idx = idx % len(payloads)
                                        data = payloads[data_idx]
                                        st.session_state.drafted_messages[acct] = data.get("message", "")
                                        st.session_state[f"input_{acct}"] = data.get("message", "")
                                        st.session_state.drafted_comments[acct] = data.get("comments", "")
                                        st.session_state[f"comment_{acct}"] = data.get("comments", "")
                                    
                                    st.success(f"Dealt {len(active_accts)} drafts from a vault of {len(payloads)}!")
                                    time.sleep(1)
                                    st.rerun()
                                else:
                                    st.warning("Vault is empty.")
                            else:
                                st.warning("No saved drafts found. Please save first.")
                        except Exception as e:
                            st.error(f"Failed to load drafts: {e}")
                            
                with col_clear:
                    if st.button("Clear Vault"):
                        import os
                        if os.path.exists("saved_drafts.json"):
                            os.remove("saved_drafts.json")
                            st.success("Vault cleared!")
                            time.sleep(1)
                            st.rerun()
                        else:
                            st.info("Vault is already empty.")

            with st.expander(":material/image: Image Vault"):
                st.write("Save images to a vault so the recurring auto-poster can pick them randomly.")
                
                image_vault_dir = "image_vault"
                os.makedirs(image_vault_dir, exist_ok=True)
                
                vault_images_uploaded = st.file_uploader("Upload Media to Vault", type=["jpg", "jpeg", "png", "mp4", "mov"], accept_multiple_files=True, key="vault_images_uploader")
                
                col_save_img, col_load_img, col_clear_img = st.columns(3)
                with col_save_img:
                    if st.button("Save to Image Vault"):
                        if vault_images_uploaded:
                            saved_count = 0
                            for img_file in vault_images_uploaded:
                                safe_name = "".join(c for c in img_file.name if c.isalnum() or c in "._-")
                                file_path = os.path.join(image_vault_dir, safe_name)
                                with open(file_path, "wb") as f:
                                    f.write(img_file.getbuffer())
                                saved_count += 1
                            st.success(f"Saved {saved_count} images to vault!")
                            import time
                            time.sleep(1)
                            st.rerun()
                        else:
                            st.warning("No images selected.")
                            
                with col_load_img:
                    if st.button("Load & Reshuffle Media"):
                        import random, os, time
                        vault_media = []
                        if os.path.exists("image_vault"):
                            vault_media = [os.path.join("image_vault", f) for f in os.listdir("image_vault") if os.path.isfile(os.path.join("image_vault", f))]
                        if vault_media:
                            random.shuffle(vault_media)
                            if "vault_media_assignments" not in st.session_state:
                                st.session_state.vault_media_assignments = {}
                                
                            active_accts = list(communities_cache.keys())
                            for idx, acct in enumerate(active_accts):
                                media_idx = idx % len(vault_media)
                                st.session_state.vault_media_assignments[acct] = LocalFileWrapper(vault_media[media_idx])
                                
                            st.success(f"Dealt {len(active_accts)} media files randomly!")
                            time.sleep(1)
                            st.rerun()
                        else:
                            st.warning("Media Vault is empty.")
                            
                with col_clear_img:
                    if st.button("Clear Image Vault"):
                        import shutil
                        if os.path.exists(image_vault_dir):
                            shutil.rmtree(image_vault_dir)
                        os.makedirs(image_vault_dir, exist_ok=True)
                        st.success("Image Vault cleared!")
                        import time
                        time.sleep(1)
                        st.rerun()
                        
                existing_images = os.listdir(image_vault_dir) if os.path.exists(image_vault_dir) else []
                if existing_images:
                    st.info(f"Image Vault contains {len(existing_images)} images.")
                    with st.expander("View Vault Images"):
                        for img_name in existing_images:
                            st.text(f":material/image: {img_name}")
                else:
                    st.warning("Image Vault is empty.")

            with st.expander(":material/campaign: Dedicated Promo Vault (Media + Post)"):
                st.write("This vault is completely separate from your general drafts and images. It loads the dedicated promo posts and media.")
                
                promo_vault_dir = "promo_vault_media"
                os.makedirs(promo_vault_dir, exist_ok=True)
                
                vault_promo_uploaded = st.file_uploader("Upload Promo Media to Vault", type=["mp4", "mov", "jpg", "jpeg", "png", "gif"], accept_multiple_files=True, key="vault_promo_uploader")
                
                col_save_promo, col_clear_promo = st.columns(2)
                with col_save_promo:
                    if st.button("Save Media to Promo Vault", use_container_width=True):
                        if vault_promo_uploaded:
                            saved_count = 0
                            for vid_file in vault_promo_uploaded:
                                safe_name = "".join(c for c in vid_file.name if c.isalnum() or c in "._-")
                                file_path = os.path.join(promo_vault_dir, safe_name)
                                with open(file_path, "wb") as f:
                                    f.write(vid_file.getbuffer())
                                saved_count += 1
                            st.success(f"Saved {saved_count} files to promo vault!")
                            import time
                            time.sleep(1)
                            st.rerun()
                        else:
                            st.warning("No media selected.")
                            
                with col_clear_promo:
                    if st.button("Clear Promo Media", use_container_width=True):
                        import shutil
                        if os.path.exists(promo_vault_dir):
                            shutil.rmtree(promo_vault_dir)
                        os.makedirs(promo_vault_dir, exist_ok=True)
                        st.success("Promo Media cleared!")
                        import time
                        time.sleep(1)
                        st.rerun()
                        
                existing_promos = os.listdir(promo_vault_dir) if os.path.exists(promo_vault_dir) else []
                if existing_promos:
                    st.info(f"Promo Vault contains {len(existing_promos)} media files.")
                else:
                    st.warning("Promo Vault has no media.")
                
                st.divider()
                
                st.write("**Promo Text & Comments (JSON)**")
                st.write("Paste a JSON array containing your messages and comments. Example format:")
                st.code('[\n  {\n    "message": "Your post text here",\n    "comments": "Comment 1---Comment 2"\n  }\n]', language='json')
                
                current_promo_json = "[]"
                if os.path.exists("promo_vault_drafts.json"):
                    try:
                        with open("promo_vault_drafts.json", "r") as f:
                            current_promo_json = f.read()
                    except: pass
                
                promo_json_input = st.text_area("Promo JSON", value=current_promo_json, height=200, key="promo_json_input")
                if st.button("Save Promo JSON", use_container_width=True):
                    try:
                        import json
                        parsed_json = json.loads(promo_json_input)
                        if isinstance(parsed_json, list):
                            with open("promo_vault_drafts.json", "w") as f:
                                json.dump(parsed_json, f, indent=4)
                            st.success(f"Saved {len(parsed_json)} promo texts to vault!")
                        else:
                            st.error("JSON must be a list of objects `[{...}, {...}]`.")
                    except Exception as e:
                        st.error(f"Invalid JSON format: {e}")
                
                st.divider()

                if st.button("Load & Reshuffle Promo Vault", use_container_width=True):
                    import os, json, random, time
                    promo_texts = []
                    if os.path.exists("promo_vault_drafts.json"):
                        try:
                            with open("promo_vault_drafts.json", "r") as f:
                                promo_texts = json.load(f)
                        except: pass
                    
                    promo_media = []
                    if os.path.exists("promo_vault_media"):
                        promo_media = [os.path.join("promo_vault_media", f) for f in os.listdir("promo_vault_media") if os.path.isfile(os.path.join("promo_vault_media", f))]
                    
                    if promo_texts and promo_media:
                        random.shuffle(promo_texts)
                        random.shuffle(promo_media)
                        
                        if "vault_media_assignments" not in st.session_state:
                            st.session_state.vault_media_assignments = {}
                        
                        active_accts = list(communities_cache.keys())
                        for idx, acct in enumerate(active_accts):
                            t_data = promo_texts[idx % len(promo_texts)]
                            m_file = promo_media[idx % len(promo_media)]
                            
                            st.session_state.drafted_messages[acct] = t_data.get("message", "")
                            st.session_state[f"input_{acct}"] = t_data.get("message", "")
                            st.session_state.drafted_comments[acct] = t_data.get("comments", "")
                            st.session_state[f"comment_{acct}"] = t_data.get("comments", "")
                            
                            st.session_state.vault_media_assignments[acct] = LocalFileWrapper(m_file)
                        
                        st.success(f"Assigned promo content across {len(active_accts)} accounts!")
                        time.sleep(1)
                        st.rerun()
                    else:
                        st.warning("Promo vault is missing texts or media. Ensure promo_vault_drafts.json and promo_vault_media/ exist.")

            with st.expander(":material/share: Booster / Cross-Promo Vault (Captions)"):
                st.write("Manage captions used by secondary booster accounts when quoting or sharing the lead account's post.")
                b_captions = []
                if os.path.exists("booster_vault_drafts.json"):
                    try:
                        with open("booster_vault_drafts.json", "r") as bf:
                            b_captions = json.load(bf)
                    except: pass
                if b_captions:
                    st.info(f"Booster Vault contains {len(b_captions)} captions.")
                else:
                    st.warning("Booster Vault is empty. Add captions below or in the 'Promo Automation' tab.")
                
                b_text_input = st.text_area("Edit Booster Captions (JSON)", value=json.dumps(b_captions, indent=4) if b_captions else "[]", height=150, key="dash_booster_json_input")
                if st.button("Save Booster Captions", key="save_dash_booster_btn", use_container_width=True):
                    try:
                        parsed_b = json.loads(b_text_input)
                        if isinstance(parsed_b, list):
                            with open("booster_vault_drafts.json", "w") as bf:
                                json.dump(parsed_b, bf, indent=4)
                            st.success(f"Saved {len(parsed_b)} captions to Booster Vault!")
                            time.sleep(1)
                            st.rerun()
                        else:
                            st.error("Must be a JSON list.")
                    except Exception as e:
                        st.error(f"Error: {e}")

            with st.expander(":material/chat: Booster Reply Comments Vault (Link Conversion)"):
                st.write("Manage organic comments posted by booster accounts under the lead post to drive viewers to click the link.")
                b_replies = []
                if os.path.exists("booster_reply_comments.json"):
                    try:
                        with open("booster_reply_comments.json", "r") as rf:
                            b_replies = json.load(rf)
                    except: pass
                if b_replies:
                    st.info(f"Reply Comments Vault contains {len(b_replies)} comments.")
                else:
                    st.warning("Reply Comments Vault is empty. Add comments below.")
                
                b_reply_text_input = st.text_area("Edit Booster Reply Comments (JSON)", value=json.dumps(b_replies, indent=4) if b_replies else "[]", height=150, key="dash_booster_replies_input")
                if st.button("Save Booster Reply Comments", key="save_dash_booster_replies_btn", use_container_width=True):
                    try:
                        parsed_r = json.loads(b_reply_text_input)
                        if isinstance(parsed_r, list):
                            with open("booster_reply_comments.json", "w") as rf:
                                json.dump(parsed_r, rf, indent=4)
                            st.success(f"Saved {len(parsed_r)} reply comments to Vault!")
                            time.sleep(1)
                            st.rerun()
                        else:
                            st.error("Must be a JSON list.")
                    except Exception as e:
                        st.error(f"Error: {e}")

            with st.expander(":material/mark_chat_unread: Multi-Link Telegram Vault (Posts & CTAs)"):
                st.write("Manage dedicated, high-converting posts for **Recurring Promo Vault Run (Multi-Link Auto-Poster)** to drive followers into your Telegram chat.")
                ml_drafts = []
                if os.path.exists("multilink_vault_drafts.json"):
                    try:
                        with open("multilink_vault_drafts.json", "r", encoding="utf-8") as mlf:
                            ml_drafts = json.load(mlf)
                    except: pass
                if ml_drafts:
                    st.info(f"Multi-Link Telegram Vault contains {len(ml_drafts)} high-converting drafts.")
                else:
                    st.warning("Multi-Link Telegram Vault is empty. Add drafts below.")
                
                if "dash_ml_json_input" in st.session_state and "amypuppies" in str(st.session_state["dash_ml_json_input"]):
                    st.session_state["dash_ml_json_input"] = json.dumps(ml_drafts, indent=4, ensure_ascii=False) if ml_drafts else "[]"
                ml_text_input = st.text_area("Edit Multi-Link Telegram Drafts (JSON)", value=json.dumps(ml_drafts, indent=4, ensure_ascii=False) if ml_drafts else "[]", height=180, key="dash_ml_json_input")
                if st.button("Save Multi-Link Telegram Drafts", key="save_dash_ml_btn", use_container_width=True):
                    try:
                        parsed_ml = json.loads(ml_text_input)
                        if isinstance(parsed_ml, list):
                            with open("multilink_vault_drafts.json", "w", encoding="utf-8") as mlf:
                                json.dump(parsed_ml, mlf, indent=4, ensure_ascii=False)
                            st.success(f"Saved {len(parsed_ml)} drafts to Multi-Link Telegram Vault!")
                            time.sleep(1)
                            st.rerun()
                        else:
                            st.error("Must be a JSON list.")
                    except Exception as e:
                        st.error(f"Error: {e}")

            st.divider()
            st.subheader(":material/group_add: Community Assignment Panel")
            st.write("Manage community targeting for your accounts in bulk.")
            
            # Gather all unique communities across all accounts
            all_unique_comms = set()
            unassigned_accts = []
            assigned_accts = []
            
            for p_id, profile_comms in communities_cache.items():
                if profile_comms:
                    all_unique_comms.update(list(profile_comms.keys()))
                
                # Auto-seed newly created accounts to match the user's active target community
                if p_id not in st.session_state.pool_selections and profile_comms:
                    valid_c = [c for c in profile_comms.keys() if c != "Show more" and not (isinstance(profile_comms[c], dict) and "suggested" in profile_comms[c].get("url", ""))]
                    existing_user_choices = []
                    for o_id, o_comms in st.session_state.pool_selections.items():
                        if o_id != p_id and o_comms:
                            existing_user_choices.extend(o_comms)

                    if existing_user_choices and valid_c:
                        from collections import Counter
                        top_comms = [c for c, _ in Counter(existing_user_choices).most_common()]
                        matched = [c for c in top_comms if c in valid_c]
                        # Match the exact number of communities user assigned per account (e.g. 1)
                        num_assigned = max(1, len([1 for k, v in st.session_state.pool_selections.items() if v]))
                        avg_len = max(1, int(round(len(existing_user_choices) / num_assigned)))
                        chosen_init = matched[:avg_len] if matched else valid_c[:avg_len]
                        st.session_state.pool_selections[p_id] = chosen_init
                        st.session_state[f"pool_{p_id}"] = chosen_init
                        save_community_assignments(st.session_state.pool_selections)
                    elif valid_c:
                        st.session_state.pool_selections[p_id] = valid_c[:1]
                        st.session_state[f"pool_{p_id}"] = valid_c[:1]
                        save_community_assignments(st.session_state.pool_selections)
                
                if st.session_state.pool_selections.get(p_id, []):
                    assigned_accts.append(p_id)
                else:
                    unassigned_accts.append(p_id)
                    
            all_unique_comms = sorted(list(all_unique_comms))
            
            # Summary Metrics
            c1, c2, c3, c4 = st.columns(4)
            c1.metric("Total Accounts", len(communities_cache))
            c2.metric("Assigned", len(assigned_accts))
            c3.metric("Unassigned", len(unassigned_accts))
            c4.metric("Available Communities", len(all_unique_comms))
            
            st.divider()
            
            import pandas as pd
            
            # Build DataFrame for data_editor
            if "account_checkboxes" not in st.session_state:
                st.session_state.account_checkboxes = {}
                
            df_data = []
            for p_id, profile_comms in communities_cache.items():
                assigned = st.session_state.pool_selections.get(p_id, [])
                comm_count = len(profile_comms) if profile_comms else 0
                df_data.append({
                    "Select": st.session_state.account_checkboxes.get(p_id, st.session_state.get("select_all_toggle", False)),
                    "Account": p_id,
                    "Communities Available": comm_count,
                    "Currently Assigned": ", ".join(assigned) if assigned else "None",
                    "Status": "Assigned" if assigned else "Unassigned"
                })
            
            df = pd.DataFrame(df_data)
            
            st.write("**Account Selection**")
            
            c_sel1, c_sel2, c_sel3 = st.columns([0.15, 0.15, 0.7])
            with c_sel1:
                if st.button("Select All", use_container_width=True):
                    st.session_state.select_all_toggle = True
                    st.session_state.account_checkboxes = {}
                    if "comm_data_editor" in st.session_state:
                        del st.session_state["comm_data_editor"]
                    st.rerun()
            with c_sel2:
                if st.button("Deselect All", use_container_width=True):
                    st.session_state.select_all_toggle = False
                    st.session_state.account_checkboxes = {}
                    if "comm_data_editor" in st.session_state:
                        del st.session_state["comm_data_editor"]
                    st.rerun()
            
            edited_df = st.data_editor(
                df,
                column_config={
                    "Select": st.column_config.CheckboxColumn(
                        "Select",
                        help="Select accounts for bulk actions",
                        default=False,
                    )
                },
                disabled=["Account", "Communities Available", "Currently Assigned", "Status"],
                hide_index=True,
                use_container_width=True,
                key="comm_data_editor"
            )
            
            selected_accounts = edited_df[edited_df["Select"] == True]["Account"].tolist()
            
            # Persist manual selections so they survive reruns
            for idx, row in edited_df.iterrows():
                st.session_state.account_checkboxes[row["Account"]] = row["Select"]
            
            st.write("**Bulk Actions**")
            col_ass1, col_ass2, col_ass3, col_ass4, col_ass5 = st.columns([0.28, 0.20, 0.18, 0.18, 0.16])
            with col_ass1:
                selected_master_comm = st.selectbox("Select a Community:", options=[""] + all_unique_comms, key="master_comm_select")
            with col_ass2:
                st.write("")
                st.write("")
                if st.button("Set Only Selected", help="Set selected accounts to ONLY this community (replaces any previous communities).", use_container_width=True):
                    if not selected_accounts:
                        st.warning("No accounts selected.")
                    elif not selected_master_comm:
                        st.warning("No community selected.")
                    else:
                        success_count = 0
                        for p_id in selected_accounts:
                            if selected_master_comm in communities_cache.get(p_id, {}):
                                st.session_state.pool_selections[p_id] = [selected_master_comm]
                                st.session_state[f"pool_{p_id}"] = [selected_master_comm]
                                success_count += 1
                        save_community_assignments(st.session_state.pool_selections)
                        st.session_state.select_all_toggle = False
                        st.session_state.account_checkboxes = {}
                        if "comm_data_editor" in st.session_state:
                            del st.session_state["comm_data_editor"]
                        st.success(f"Set {success_count} accounts to '{selected_master_comm}'!")
                        import time
                        time.sleep(1)
                        st.rerun()
            with col_ass3:
                st.write("")
                st.write("")
                if st.button("Fill Unassigned", help="Assign only to selected accounts that have NO communities assigned yet.", use_container_width=True):
                    if not selected_accounts:
                        st.warning("No accounts selected.")
                    elif not selected_master_comm:
                        st.warning("No community selected.")
                    else:
                        success_count = 0
                        for p_id in selected_accounts:
                            pool = list(st.session_state.pool_selections.get(p_id, []))
                            if len(pool) == 0:  # Only assign if they have nothing
                                if selected_master_comm in communities_cache.get(p_id, {}):
                                    pool.append(selected_master_comm)
                                    st.session_state.pool_selections[p_id] = pool
                                    st.session_state[f"pool_{p_id}"] = pool
                                    success_count += 1
                        save_community_assignments(st.session_state.pool_selections)
                        st.session_state.select_all_toggle = False
                        st.session_state.account_checkboxes = {}
                        if "comm_data_editor" in st.session_state:
                            del st.session_state["comm_data_editor"]
                        st.success(f"Filled {success_count} remaining accounts!")
                        import time
                        time.sleep(1)
                        st.rerun()
            with col_ass4:
                st.write("")
                st.write("")
                if st.button("Append to All", help="Add this community to all selected accounts, even if they already have others.", use_container_width=True):
                    if not selected_accounts:
                        st.warning("No accounts selected.")
                    elif not selected_master_comm:
                        st.warning("No community selected.")
                    else:
                        success_count = 0
                        for p_id in selected_accounts:
                            if selected_master_comm in communities_cache.get(p_id, {}):
                                pool = list(st.session_state.pool_selections.get(p_id, []))
                                if selected_master_comm not in pool:
                                    pool.append(selected_master_comm)
                                    st.session_state.pool_selections[p_id] = pool
                                    st.session_state[f"pool_{p_id}"] = pool
                                    success_count += 1
                        save_community_assignments(st.session_state.pool_selections)
                        st.session_state.select_all_toggle = False
                        st.session_state.account_checkboxes = {}
                        if "comm_data_editor" in st.session_state:
                            del st.session_state["comm_data_editor"]
                        st.success(f"Appended to {success_count} accounts!")
                        import time
                        time.sleep(1)
                        st.rerun()
            with col_ass5:
                st.write("")
                st.write("")
                if st.button("Clear Selected", use_container_width=True):
                    if not selected_accounts:
                        st.warning("No accounts selected.")
                    else:
                        for p_id in selected_accounts:
                            st.session_state.pool_selections[p_id] = []
                            st.session_state[f"pool_{p_id}"] = []
                        save_community_assignments(st.session_state.pool_selections)
                        st.session_state.select_all_toggle = False
                        st.session_state.account_checkboxes = {}
                        if "comm_data_editor" in st.session_state:
                            del st.session_state["comm_data_editor"]
                        st.success("Cleared assignments!")
                        import time
                        time.sleep(1)
                        st.rerun()
            
            st.divider()
            
            with st.expander(":material/library_add: Master Content Bulk Assigner"):
                st.write("Apply ONE media file, ONE post, and ONE comment across all accounts.")
                master_msg = st.text_area("Master Message (Post text)", key="master_msg_input")
                master_comment = st.text_area("Master Comments (Separate with '---')", key="master_cmt_input")
                master_media = st.file_uploader("Master Media (Image/Video)", type=["jpg", "jpeg", "png", "mp4", "mov"], accept_multiple_files=False, key="master_media_input")
                
                col_mc1, col_mc2 = st.columns(2)
                with col_mc1:
                    if st.button("Apply Text & Comments to All", use_container_width=True):
                        for p_id in communities_cache.keys():
                            if master_msg:
                                st.session_state.drafted_messages[p_id] = master_msg
                                st.session_state[f"input_{p_id}"] = master_msg
                            if master_comment:
                                st.session_state.drafted_comments[p_id] = master_comment
                                st.session_state[f"comment_{p_id}"] = master_comment
                        st.success("Applied text/comments to all accounts!")
                        import time
                        time.sleep(1)
                        st.rerun()
                with col_mc2:
                    if st.button("Apply Media to All", use_container_width=True):
                        if master_media:
                            st.session_state.master_media_assignment = master_media
                            st.success("Applied media to all accounts!")
                        else:
                            st.session_state.master_media_assignment = None
                            st.success("Cleared master media!")
                        import time
                        time.sleep(1)
                        st.rerun()

            uploaded_images = {}
            st.write("### Account Content Configuration")
            st.write("Click an account to edit its specific message, community pool, and media.")
            
            # Action bar + Pagination (prevents rendering 500+ widgets simultaneously)
            cols_action = st.columns([1, 1, 1.5, 1])
            with cols_action[0]:
                if st.button("Expand All", use_container_width=True): st.session_state.expand_all = True
            with cols_action[1]:
                if st.button("Collapse All", use_container_width=True): st.session_state.expand_all = False
            with cols_action[2]:
                _pub_search = st.text_input("Filter accounts", placeholder="Search account ID...", label_visibility="collapsed", key="pub_acct_search").strip().lower()
            _filtered_comm_items = [
                (k, v) for k, v in communities_cache.items()
                if not _pub_search or _pub_search in k.lower()
            ]
            _pub_page_size = 10
            _pub_total_pages = max(1, (len(_filtered_comm_items) + _pub_page_size - 1) // _pub_page_size)
            with cols_action[3]:
                _pub_page = st.number_input(f"Page (1-{_pub_total_pages})", min_value=1, max_value=_pub_total_pages, value=1, step=1, label_visibility="collapsed", key="pub_acct_page")
            _pub_start = (_pub_page - 1) * _pub_page_size
            _paged_comm_items = _filtered_comm_items[_pub_start:_pub_start + _pub_page_size]
            st.caption(f"Showing {len(_paged_comm_items)} of {len(_filtered_comm_items)} accounts (Page {_pub_page}/{_pub_total_pages})")
            
            df_data = []
            for p_id, profile_comms in _paged_comm_items:
                if profile_comms and isinstance(list(profile_comms.values())[0], dict):
                    sorted_comms = dict(sorted(profile_comms.items(), key=lambda item: item[1].get("members", 0), reverse=True))
                else:
                    sorted_comms = profile_comms
                
                comm_names = [k for k in sorted_comms.keys() if k != "Show more" and not (isinstance(sorted_comms[k], dict) and "suggested" in sorted_comms[k].get("url", ""))]
                
                # Header summary logic
                msg_len = len(st.session_state.drafted_messages.get(p_id, ""))
                pool_len = len(st.session_state.pool_selections.get(p_id, []))
                status_icon = ":material/check_circle:" if msg_len > 0 and pool_len > 0 else ":material/error:"
                
                with st.expander(f"{status_icon} {p_id} ({pool_len}/{len(comm_names)} communities in pool, {msg_len} chars)", expanded=st.session_state.get("expand_all", False)):
                    
                    col_l, col_r = st.columns([1,1])
                    
                    with col_l:
                        if f"pool_{p_id}" not in st.session_state:
                            raw_pool = st.session_state.pool_selections.get(p_id, [])
                            valid_defaults = []
                            for item in raw_pool:
                                if item in comm_names:
                                    if item not in valid_defaults: valid_defaults.append(item)
                                else:
                                    clean_item = item.replace(" Community", "").strip().lower()
                                    matched = next((c for c in comm_names if c.replace(" Community", "").strip().lower() == clean_item), None)
                                    if matched and matched not in valid_defaults:
                                        valid_defaults.append(matched)
                            st.session_state[f"pool_{p_id}"] = valid_defaults
                            st.session_state.pool_selections[p_id] = valid_defaults
                        else:
                            st.session_state[f"pool_{p_id}"] = [v for v in st.session_state[f"pool_{p_id}"] if v in comm_names]

                        chosen_pool = st.multiselect(
                            f"Community Pool (randomly picks 2)",
                            options=comm_names,
                            key=f"pool_{p_id}"
                        )
                        if chosen_pool != st.session_state.pool_selections.get(p_id):
                            st.session_state.pool_selections[p_id] = chosen_pool
                            save_community_assignments(st.session_state.pool_selections)

                        c_pool_btn1, c_pool_btn2 = st.columns([1, 1])
                        with c_pool_btn1:
                            if st.button("Select All", key=f"sel_all_pool_{p_id}", use_container_width=True):
                                st.session_state[f"pool_{p_id}"] = list(comm_names)
                                st.session_state.pool_selections[p_id] = list(comm_names)
                                save_community_assignments(st.session_state.pool_selections)
                                st.rerun()
                        with c_pool_btn2:
                            if st.button("Clear Pool", key=f"clr_all_pool_{p_id}", use_container_width=True):
                                st.session_state[f"pool_{p_id}"] = []
                                st.session_state.pool_selections[p_id] = []
                                save_community_assignments(st.session_state.pool_selections)
                                st.rerun()
                        
                        uploaded_images[p_id] = st.file_uploader(
                            f"Media Override", 
                            type=["jpg", "jpeg", "png", "mp4", "mov"], 
                            key=f"img_{p_id}"
                        )
                    
                    with col_r:
                        if f"input_{p_id}" not in st.session_state:
                            st.session_state[f"input_{p_id}"] = st.session_state.drafted_messages.get(p_id, "")
                        
                        st.session_state.drafted_messages[p_id] = st.text_area(
                            f"Post Message:", 
                            max_chars=280,
                            key=f"input_{p_id}"
                        )
                        
                        if f"comment_{p_id}" not in st.session_state:
                            st.session_state[f"comment_{p_id}"] = st.session_state.drafted_comments.get(p_id, "")
                            
                        st.session_state.drafted_comments[p_id] = st.text_area(
                            f"Comments (Separate with '---'):", 
                            height=100,
                            key=f"comment_{p_id}"
                        )
                        
            if st.session_state.get("master_media_assignment"):
                for p_id in communities_cache.keys():
                    if not uploaded_images.get(p_id):
                        uploaded_images[p_id] = st.session_state.master_media_assignment
                        
            if st.session_state.get("vault_media_assignments"):
                for p_id, media_file in st.session_state.vault_media_assignments.items():
                    if not uploaded_images.get(p_id):
                        uploaded_images[p_id] = media_file
                        
            def reshuffle_callback():
                pass

            st.divider()
            st.subheader("Bulk Media Upload (Optional)")
            st.write("Upload multiple media files here. Accounts that don't have a specific media assigned will randomly receive one of these!")
            bulk_images = st.file_uploader("Upload Bulk Media", type=["jpg", "jpeg", "png", "mp4", "mov"], accept_multiple_files=True, key="bulk_images_uploader")
            
            if "bulk_image_assignments" not in st.session_state:
                st.session_state.bulk_image_assignments = {}
            
            if bulk_images:
                col_btn1, col_btn2 = st.columns([0.5, 0.5])
                with col_btn1:
                    apply_btn = st.button("Apply Image Distribution", use_container_width=True)
                with col_btn2:
                    clear_btn = st.button("Clear Distribution", use_container_width=True)
                
                if clear_btn:
                    st.session_state.bulk_image_assignments = {}
                    st.success("Cleared all image auto-fills.")
                elif apply_btn:
                    import random
                    assignments = {}
                    for p_id in communities_cache.keys():
                        if not uploaded_images.get(p_id):
                            img = random.choice(bulk_images)
                            assignments[p_id] = img
                    st.session_state.bulk_image_assignments = assignments
                    st.success(f"Successfully distributed images across {len(assignments)} accounts!")
                
                for acct, img in st.session_state.bulk_image_assignments.items():
                    if not uploaded_images.get(acct) and img in bulk_images:
                        uploaded_images[acct] = img
                        
                if st.session_state.bulk_image_assignments:
                    with st.expander("View Image Distribution Map"):
                        for acct, img in st.session_state.bulk_image_assignments.items():
                            if img in bulk_images:
                                st.text(f":material/check_circle: {acct} -> {img.name}")
            else:
                st.session_state.bulk_image_assignments = {}

            st.divider()
            st.subheader("Bulk JSON Upload (Optional)")
            st.write("Paste a JSON list of messages (e.g. `[\"Post 1\", \"Post 2\"]`). If provided, the bot will randomly pick from this list instead of using the individual boxes above, ensuring every post gets a unique text!")
            
            bulk_json_input = st.text_area("Bulk JSON List", value="", height=150, help='Must be a valid JSON array like: ["Hello!", "Hi there!"]')
            bulk_json_drafts = []
            if bulk_json_input.strip():
                try:
                    import json
                    parsed_json = json.loads(bulk_json_input)
                    if isinstance(parsed_json, list) and len(parsed_json) > 0:
                        bulk_json_drafts = parsed_json
                        st.success(f"Successfully loaded {len(bulk_json_drafts)} unique drafts from JSON.")
                    else:
                        st.warning("JSON must be a list of strings.")
                except Exception as e:
                    st.error(f"Invalid JSON format. Make sure it looks like `[\"Text 1\", \"Text 2\"]`. Error: {e}")

            st.divider()
            with st.expander(":material/format_quote: Quick Quote Generator (Fill Drafts with Quoted Tweet)"):
                st.write("Generate quote captions referencing any Tweet URL across your accounts:")
                col_q_url, col_q_apply = st.columns([0.7, 0.3])
                with col_q_url:
                    quick_quote_url = st.text_input("Tweet URL to Quote", value="", key="single_run_quote_url", placeholder="https://x.com/username/status/...")
                with col_q_apply:
                    st.write("")
                    st.write("")
                    if st.button("Apply Quote to Active Accounts", key="apply_quote_drafts_btn", use_container_width=True):
                        if quick_quote_url.strip():
                            clean_q_url = quick_quote_url.split("?")[0].strip()
                            import random
                            b_caps = []
                            if os.path.exists("booster_vault_drafts.json"):
                                try:
                                    with open("booster_vault_drafts.json", "r") as bf:
                                        b_caps = json.load(bf)
                                except: pass
                            if not b_caps:
                                b_caps = ["Check this out: {link}", "Do not miss this: {link}", "Go check this out: {link}"]
                            
                            applied_count = 0
                            for acct in list(communities_cache.keys()):
                                cap = random.choice(b_caps)
                                if "{link}" in cap:
                                    text_payload = cap.replace("{link}", clean_q_url)
                                elif "{url}" in cap:
                                    text_payload = cap.replace("{url}", clean_q_url)
                                else:
                                    text_payload = f"{cap.strip()}\n\n{clean_q_url}"
                                st.session_state.drafted_messages[acct] = text_payload
                                st.session_state[f"input_{acct}"] = text_payload
                                applied_count += 1
                            st.success(f"Applied quote payload across {applied_count} accounts!")
                            import time
                            time.sleep(1)
                            st.rerun()
                        else:
                            st.warning("Please provide a Tweet URL to quote.")

            st.divider()
            st.subheader("Execution Settings")
            import datetime
            
            exec_mode = st.radio("Execution Mode", [
                "Single Run",
                "All Accounts Individual Promo (Lead Vault)",
                "Recurring Promo Vault Run (Auto-Poster)",
                "Recurring Promo Vault Run (Multi-Link Auto-Poster)",
                "Recurring Vault Run (Auto-Poster)",
                "Lead + Booster Quote Run (Auto-Poster)"
            ], help="Choose how the publishing run should be dispatched. Multi-Link Auto-Poster automatically reshuffles clean promotional links (e.g. bio/Telegram links) across participating accounts and scheduled waves.")
            
            selected_lead_account = None
            lead_interval_hours, lead_interval_minutes, lead_run_count, lead_media_freq = 2, 0, 7, 7
            boost_interval_hours, boost_interval_minutes, boost_run_count = 1, 0, 14
            first_booster_delay_mins = 30
            lead_pool_cap = 7
            
            if "Lead + Booster" in exec_mode:
                st.info("In **Lead + Booster Mode**, the Lead Account posts promo content on a rolling schedule (e.g. every 2 hours), maintaining a rolling pool of the **last 7 lead posts**. Booster Accounts run hourly waves to quote the newest post into communities while continuously dripping organic likes, bookmarks, and replies across the older active posts.")
                active_accts = [p['id'] for p in profiles_data if p.get('status') != 'Disabled']
                if active_accts:
                    selected_lead_account = st.selectbox("Select Lead / Primary Account", active_accts, key="selected_lead_acct")
                else:
                    st.warning("No active accounts found.")
                
                # Active Rolling Lead Posts Pool
                lead_pool_posts = []
                if os.path.exists("lead_posts_pool.json"):
                    try:
                        with open("lead_posts_pool.json", "r") as pf:
                            loaded = json.load(pf)
                            if isinstance(loaded, list):
                                lead_pool_posts = [p for p in loaded if isinstance(p, dict) and p.get("post_url")]
                    except: pass
                elif os.path.exists("latest_lead_post.json"):
                    try:
                        with open("latest_lead_post.json", "r") as lf:
                            d = json.load(lf)
                            if isinstance(d, dict) and d.get("post_url"):
                                lead_pool_posts = [d]
                    except: pass

                with st.expander(f":material/dynamic_feed: Rolling Lead Posts Pool ({len(lead_pool_posts)}/7 Active)", expanded=bool(lead_pool_posts)):
                    st.caption("The rolling pool holds up to 7 active lead posts. Hourly booster waves give maximum push to Post #1 (Newest) and continuously drip likes/bookmarks/replies across Posts #2-#7.")
                    if lead_pool_posts:
                        for p_i, p_info in enumerate(lead_pool_posts):
                            c_p1, c_p2, c_p3 = st.columns([0.22, 0.68, 0.1])
                            rank_badge = "**#1 [Newest]**" if p_i == 0 else f"**#{p_i+1} [Older]**"
                            c_p1.markdown(rank_badge)
                            c_p2.markdown(f"[`{p_info.get('post_url')}`]({p_info.get('post_url')})")
                            if c_p3.button("Remove", key=f"del_pool_p_{p_i}", help="Remove from pool"):
                                lead_pool_posts.pop(p_i)
                                with open("lead_posts_pool.json", "w") as pf:
                                    json.dump(lead_pool_posts, pf, indent=4)
                                if lead_pool_posts:
                                    with open("latest_lead_post.json", "w") as lf:
                                        json.dump(lead_pool_posts[0], lf, indent=4)
                                st.rerun()
                    else:
                        st.info("No lead posts in pool yet. Posts will be automatically added when the lead account publishes, or you can add one manually below.")
                    
                    st.markdown("---")
                    c_add1, c_add2 = st.columns([0.8, 0.2])
                    new_post_input = c_add1.text_input("Add Post URL to Pool manually", placeholder="https://x.com/username/status/...", key="input_add_to_lead_pool")
                    if c_add2.button("Add to Pool", key="btn_add_to_lead_pool", use_container_width=True):
                        if new_post_input.strip() and new_post_input.strip().startswith("http"):
                            clean_u = new_post_input.strip()
                            lead_pool_posts = [p for p in lead_pool_posts if p.get("post_url") != clean_u]
                            lead_pool_posts.insert(0, {
                                "post_url": clean_u,
                                "lead_account": selected_lead_account or "manual",
                                "timestamp": datetime.datetime.now().isoformat()
                            })
                            lead_pool_posts = lead_pool_posts[:7]
                            with open("lead_posts_pool.json", "w") as pf:
                                json.dump(lead_pool_posts, pf, indent=4)
                            with open("latest_lead_post.json", "w") as lf:
                                json.dump(lead_pool_posts[0], lf, indent=4)
                            st.success("Added post to rolling pool!")
                            time.sleep(1)
                            st.rerun()

                st.write("### 3. Booster Quoting Style")
                col_boost_style, col_cooldown_badge = st.columns([0.65, 0.35])
                with col_boost_style:
                    booster_posting_action = st.radio(
                        "Booster Posting Action",
                        [
                            "Engagement Pyramid (Quote Cards + Reposts/Likes + Replies) [Safest]",
                            "Quote Lead Post in Communities (Card)",
                            "Direct Link Share in Communities"
                        ],
                        index=0,
                        key="booster_posting_mode_radio",
                        help="Engagement Pyramid safely distributes boosters: 1-2 quote cards into distinct communities, 2-3 native reposts/likes/bookmarks, and natural replies to maximize engagement while preventing URL spam flags."
                    )
                with col_cooldown_badge:
                    st.info("**Cooldown Inactive**\n\n30-minute community cooldown is disabled. Accounts can post and quote freely.")

            st.write("### Start Timing")
            col_set1, col_set2 = st.columns(2)
            with col_set1:
                schedule_date = st.date_input("Schedule Date (Start)", value="today")
            with col_set2:
                schedule_time = st.time_input("Schedule Time (Start)", value="now")
                
            interval_hours, interval_minutes, run_count = 0, 0, 1
            image_frequency = 0
            my_promo_link = ""
            auto_pin_post = True
            auto_requote = True
            schedule_teasers = False
            teaser_count = 0
            teaser_interval_mins = 75
            teaser_media_pct = 0
            
            if exec_mode == "All Accounts Individual Promo (Lead Vault)":
                st.info("In **All Accounts Individual Promo Mode**, every active account posts directly into its assigned communities using the Lead Account's Promo Vault (`promo_vault_drafts.json` and `promo_vault_media`).")
                
                my_promo_link = st.text_input("My Link to Distribute (Optional)", value="", placeholder="e.g. https://yourlink.com", help="If specified, this link replaces or is embedded into every account's post. If empty, the link already in the Promo Vault is used.", key="ind_promo_link")
                
                # Check media files in promo_vault_media
                num_vids = len([f for f in os.listdir("promo_vault_media") if f.lower().endswith(('.mp4', '.mov', '.webm', '.mkv'))]) if os.path.exists("promo_vault_media") else 0
                num_imgs = len([f for f in os.listdir("promo_vault_media") if f.lower().endswith(('.jpg', '.jpeg', '.png', '.webp'))]) if os.path.exists("promo_vault_media") else 0

                col_pm1, col_pm2 = st.columns([0.65, 0.35])
                with col_pm1:
                    promo_media_filter = st.radio(
                        "Promo Media Source",
                        [
                            f"Videos & Images ({num_vids} Videos + {num_imgs} Images in Vault)",
                            f"Videos Only ({num_vids} Videos in Vault)",
                            f"Images Only ({num_imgs} Images in Vault)"
                        ],
                        index=0,
                        key="ind_promo_media_filter",
                        help="Choose whether each promo post should attach videos only, all media, or images only from promo_vault_media/."
                    )
                with col_pm2:
                    st.success(f"**Promo Vault Media Ready**\n\n**{num_vids} Videos** (.mp4)\n\n**{num_imgs} Images** (.jpg/.jpeg)")

                st.write("#### Funnel & Growth Automation")
                col_f1, col_f2 = st.columns(2)
                with col_f1:
                    auto_pin_post = st.checkbox("Auto-Pin Promo Post to Profile", value=True, help="Automatically pins the primary promo post with your link to the top of each account's profile timeline.")
                with col_f2:
                    auto_requote = st.checkbox("Re-Quote Pinned Post into Communities", value=True, help="Automatically queues follow-up quote posts into each account's assigned communities with interactive cards.")
                    
                schedule_teasers = st.checkbox("Daily Organic Teasers (Engagement Hooks Without Links)", value=False, help="Queues engagement hook posts throughout the day without external links, driving profile visitors to your pinned link.")
                
                if schedule_teasers:
                    col_t1, col_t2 = st.columns(2)
                    with col_t1:
                        teaser_count = st.number_input("Total Teaser Posts (Throughout the Day)", min_value=1, max_value=30, value=15, key="ind_teaser_count")
                    with col_t2:
                        teaser_interval_mins = st.number_input("Interval Between Teasers (Minutes)", min_value=15, max_value=180, value=75, key="ind_teaser_int_m", help="75 minutes evenly distributes 15 posts across the daytime hours.")
                    
                    col_t3, col_t4 = st.columns([0.55, 0.45])
                    with col_t3:
                        teaser_media_mode = st.radio(
                            "Organic Teaser Media Mode",
                            options=[
                                "Natural Mixed (~30% Media, ~70% Pure Text)",
                                "Pure Text Only (0% Media - Authentic Casual Hooks)",
                                "Balanced 50/50 (~50% Media, ~50% Pure Text)",
                                "Custom Media Percentage"
                            ],
                            index=0,
                            horizontal=False,
                            key="ind_teaser_media_mode",
                            help="Authentic casual thoughts & teaser questions perform best when mixed with text-only posts."
                        )
                    with col_t4:
                        if "Custom" in teaser_media_mode:
                            teaser_media_pct = st.slider("Media Percentage (%)", min_value=0, max_value=100, value=30, step=5, key="ind_teaser_media_custom_pct")
                        elif "Pure Text" in teaser_media_mode:
                            teaser_media_pct = 0
                        elif "Balanced" in teaser_media_mode:
                            teaser_media_pct = 50
                        else:  # Natural Mixed
                            teaser_media_pct = 30
                        
                        st.markdown("**Teaser Composition per Account:**")
                        m_posts = int(round(teaser_count * teaser_media_pct / 100))
                        txt_posts = int(teaser_count) - m_posts
                        st.caption(f"• **With Media:** ~{m_posts} posts ({teaser_media_pct}%)")
                        st.caption(f"• **Pure Text:** ~{txt_posts} posts ({100 - teaser_media_pct}%)")
                
                col_ind_sched1, col_ind_sched2 = st.columns(2)
                with col_ind_sched1:
                    ind_post_schedule = st.radio("Primary Promo Waves", ["Single Execution (Post Primary Once)", "Recurring Waves (Repeated on Interval)"], horizontal=True, key="ind_post_sched")
                
                if ind_post_schedule == "Recurring Waves (Repeated on Interval)":
                    col_ind1, col_ind2, col_ind3, col_ind4 = st.columns(4)
                    with col_ind1:
                        interval_hours = st.number_input("Interval (Hours)", min_value=0, value=1, key="ind_int_h")
                    with col_ind2:
                        interval_minutes = st.number_input("Interval (Minutes)", min_value=0, max_value=59, value=45, key="ind_int_m")
                    with col_ind3:
                        run_count = st.number_input("Total Runs", min_value=1, max_value=None, value=10, key="ind_tot_runs", help="Set as many recurring runs as desired (e.g. 10, 20, 50, 100+). No limit.")
                    with col_ind4:
                        image_frequency = st.number_input("Media Runs", min_value=0, max_value=None, value=run_count, key="ind_media_freq", help="How many runs should attach promo media from the vault?")
                else:
                    run_count = 1
                    interval_hours = 0
                    interval_minutes = 0
                    image_frequency = 1 if st.checkbox("Attach Media to Primary Promo Post", value=True, key="ind_single_media") else 0

            elif "Lead + Booster" in exec_mode:
                st.write("### 1. Lead Account Schedule (Rolling Conveyor Belt)")
                col_lead_t1, col_lead_t2, col_lead_t3, col_lead_t4, col_lead_t5 = st.columns(5)
                with col_lead_t1:
                    lead_interval_hours = st.number_input("Lead Interval (Hours)", min_value=0, value=2, key="lead_int_h", help="Hours between fresh lead posts")
                with col_lead_t2:
                    lead_interval_minutes = st.number_input("Lead Interval (Minutes)", min_value=0, max_value=59, value=0, key="lead_int_m")
                with col_lead_t3:
                    lead_run_count = st.number_input("Lead Total Runs", min_value=1, value=7, key="lead_tot_runs")
                with col_lead_t4:
                    lead_media_freq = st.number_input("Lead Media Runs", min_value=0, max_value=lead_run_count, value=lead_run_count, key="lead_media_freq")
                with col_lead_t5:
                    lead_pool_cap = st.number_input("Active Pool Cap", min_value=1, max_value=20, value=7, key="lead_pool_cap", help="Maximum active lead posts retained in rolling memory")

                st.write("### 2. Booster Accounts Schedule (Hourly Engagement Waves)")
                col_boost_t1, col_boost_t2, col_boost_t3, col_boost_t4, col_boost_t5 = st.columns(5)
                with col_boost_t1:
                    boost_interval_hours = st.number_input("Booster Interval (Hours)", min_value=0, value=1, key="boost_int_h", help="Interval between booster engagement waves")
                with col_boost_t2:
                    boost_interval_minutes = st.number_input("Booster Interval (Minutes)", min_value=0, max_value=59, value=0, key="boost_int_m")
                with col_boost_t3:
                    boost_run_count = st.number_input("Booster Total Runs", min_value=1, value=14, key="boost_tot_runs")
                with col_boost_t4:
                    first_booster_delay_mins = st.number_input("First Booster Delay (Mins)", min_value=0, value=30, key="boost_delay_mins", help="Delay after lead start before boosters begin")
                with col_boost_t5:
                    boost_quote_count = st.number_input("Quotes per Wave (0 = Auto-Scale)", min_value=0, max_value=50, value=0, key="boost_quote_count", help="0 enables automatic proportional scaling: as you add more accounts, the system automatically allocates ~40% to quote cards, ~25% to signal reposts, and ~35% to link-converting replies.")

            elif exec_mode == "Recurring Promo Vault Run (Auto-Poster)":
                st.write("### Recurring Promo Vault Configuration")
                st.info("In **Recurring Promo Vault Mode**, every participating account automatically schedules recurring promo waves using high-converting drafts from `promo_vault_drafts.json` and videos/media from `promo_vault_media/` alongside your tracked promotional link.")
                
                my_promo_link = st.text_input(
                    "My Link to Distribute (Optional)",
                    value="",
                    placeholder="e.g. https://yourlink.com",
                    help="If specified, this link replaces or is embedded into every account's post. If left empty, the link already in the Promo Vault drafts is used with unique per-post tracking.",
                    key="rec_promo_link"
                )
                
                # Check media files in promo_vault_media
                num_vids = len([f for f in os.listdir("promo_vault_media") if f.lower().endswith(('.mp4', '.mov', '.webm', '.mkv'))]) if os.path.exists("promo_vault_media") else 0
                num_imgs = len([f for f in os.listdir("promo_vault_media") if f.lower().endswith(('.jpg', '.jpeg', '.png', '.webp'))]) if os.path.exists("promo_vault_media") else 0
                
                col_rm1, col_rm2 = st.columns([0.65, 0.35])
                with col_rm1:
                    promo_media_filter = st.radio(
                        "Promo Media Source",
                        [
                            f"Videos & Images ({num_vids} Videos + {num_imgs} Images in Vault)",
                            f"Videos Only ({num_vids} Videos in Vault)",
                            f"Images Only ({num_imgs} Images in Vault)"
                        ],
                        index=0,
                        key="rec_promo_media_filter",
                        help="Choose whether each recurring promo post should attach videos only, all media, or images only from promo_vault_media/."
                    )
                with col_rm2:
                    st.success(f"**Promo Vault Media Ready**\n\n**{num_vids} Videos** (.mp4)\n\n**{num_imgs} Images** (.jpg/.jpeg)")
                    
                st.write("### Recurring Interval & Waves")
                col_rec1, col_rec2, col_rec3, col_rec4 = st.columns(4)
                with col_rec1:
                    interval_hours = st.number_input("Interval (Hours)", min_value=0, value=1, step=1, key="rec_promo_int_h")
                with col_rec2:
                    interval_minutes = st.number_input("Interval (Minutes)", min_value=0, max_value=59, value=45, step=1, key="rec_promo_int_m")
                with col_rec3:
                    run_count = st.number_input("Total Runs", min_value=1, max_value=None, value=10, step=1, key="rec_promo_tot_runs", help="Set as many recurring runs as desired (e.g. 10, 20, 50, 100+). No limit.")
                with col_rec4:
                    image_frequency = st.number_input("Media Runs", min_value=0, max_value=None, value=run_count, step=1, key="rec_promo_media_freq", help="How many runs should attach promo media from the vault?")

                st.write("#### Funnel & Growth Automation")
                col_rf1, col_rf2 = st.columns(2)
                with col_rf1:
                    auto_pin_post = st.checkbox("Auto-Pin Promo Post to Profile", value=True, key="rec_promo_auto_pin", help="Automatically pins the primary promo post with your link to the top of each account's profile timeline.")
                with col_rf2:
                    auto_requote = st.checkbox("Re-Quote Pinned Post into Communities", value=True, key="rec_promo_auto_requote", help="Automatically queues follow-up quote posts into each account's assigned communities with interactive cards.")
                schedule_teasers = False

            elif exec_mode == "Recurring Promo Vault Run (Multi-Link Auto-Poster)":
                st.write("### Recurring Promo Vault (Multi-Link Reshuffler)")
                st.info("In **Multi-Link Recurring Promo Mode**, **any profile** (Amy or otherwise) can participate. Recurring promo waves use high-converting drafts from `multilink_vault_drafts.json` and media from `promo_vault_media/`. The promotional links below are **automatically reshuffled and cycled as clean URLs** across all selected accounts and waves to maximize domain diversity and avoid spam flags.")
                
                default_links_text = "\n".join(DEFAULT_PROMO_LINKS)
                if "rec_multi_promo_links" in st.session_state and "amypuppies" in str(st.session_state["rec_multi_promo_links"]):
                    st.session_state["rec_multi_promo_links"] = default_links_text
                promo_links_input = st.text_area(
                    "Clean Promotional Links Pool (Reshuffled Among Posts)",
                    value=default_links_text,
                    height=200,
                    help="Enter one URL per line. Each post and wave will receive a different reshuffled link from this pool.",
                    key="rec_multi_promo_links"
                )
                
                with st.expander(":material/chat: Dedicated Telegram Chat Drafts (`multilink_vault_drafts.json`)", expanded=False):
                    st.caption("These convincing, high-converting hooks drive followers to click your Telegram chat link. You can edit or add new ones anytime below.")
                    cur_ml_json = "[]"
                    if os.path.exists("multilink_vault_drafts.json"):
                        try:
                            with open("multilink_vault_drafts.json", "r", encoding="utf-8") as mlf:
                                cur_ml_json = mlf.read()
                        except: pass
                    if "ml_vault_drafts_editor" in st.session_state and "amypuppies" in str(st.session_state["ml_vault_drafts_editor"]):
                        st.session_state["ml_vault_drafts_editor"] = cur_ml_json
                    ml_drafts_input = st.text_area("Telegram Vault JSON", value=cur_ml_json, height=220, key="ml_vault_drafts_editor")
                    if st.button("Save Telegram Vault Drafts", key="btn_save_ml_drafts", use_container_width=True):
                        try:
                            parsed_ml = json.loads(ml_drafts_input)
                            if isinstance(parsed_ml, list):
                                with open("multilink_vault_drafts.json", "w", encoding="utf-8") as mlf:
                                    json.dump(parsed_ml, mlf, indent=4, ensure_ascii=False)
                                st.success(f"Saved {len(parsed_ml)} Telegram promo drafts to multilink_vault_drafts.json!")
                                import time
                                time.sleep(1)
                                st.rerun()
                            else:
                                st.error("JSON must be a list of objects `[{\"message\": \"...\"}]`.")
                        except Exception as e:
                            st.error(f"Invalid JSON format: {e}")
                
                # Check media files in promo_vault_media
                num_vids = len([f for f in os.listdir("promo_vault_media") if f.lower().endswith(('.mp4', '.mov', '.webm', '.mkv'))]) if os.path.exists("promo_vault_media") else 0
                num_imgs = len([f for f in os.listdir("promo_vault_media") if f.lower().endswith(('.jpg', '.jpeg', '.png', '.webp'))]) if os.path.exists("promo_vault_media") else 0
                
                col_rm1, col_rm2 = st.columns([0.65, 0.35])
                with col_rm1:
                    promo_media_filter = st.radio(
                        "Promo Media Source",
                        [
                            f"Videos & Images ({num_vids} Videos + {num_imgs} Images in Vault)",
                            f"Videos Only ({num_vids} Videos in Vault)",
                            f"Images Only ({num_imgs} Images in Vault)"
                        ],
                        index=0,
                        key="multi_promo_media_filter",
                        help="Choose whether each recurring promo post should attach videos only, all media, or images only from promo_vault_media/."
                    )
                with col_rm2:
                    st.success(f"**Promo Vault Media Ready**\n\n**{num_vids} Videos** (.mp4)\n\n**{num_imgs} Images** (.jpg/.jpeg)")
                    
                st.write("### Recurring Interval & Waves")
                col_rec1, col_rec2, col_rec3, col_rec4 = st.columns(4)
                with col_rec1:
                    interval_hours = st.number_input("Interval (Hours)", min_value=0, value=1, step=1, key="multi_promo_int_h")
                with col_rec2:
                    interval_minutes = st.number_input("Interval (Minutes)", min_value=0, max_value=59, value=45, step=1, key="multi_promo_int_m")
                with col_rec3:
                    run_count = st.number_input("Total Runs", min_value=1, max_value=None, value=10, step=1, key="multi_promo_tot_runs", help="Set as many recurring runs as desired (e.g. 10, 20, 50, 100+). No limit.")
                with col_rec4:
                    image_frequency = st.number_input("Media Runs", min_value=0, max_value=None, value=run_count, step=1, key="multi_promo_media_freq", help="How many runs should attach promo media from the vault?")

                st.write("#### Funnel & Growth Automation")
                col_rf1, col_rf2 = st.columns(2)
                with col_rf1:
                    auto_pin_post = st.checkbox("Auto-Pin Promo Post to Profile", value=True, key="multi_promo_auto_pin", help="Automatically pins the primary promo post with your link to the top of each account's profile timeline.")
                with col_rf2:
                    auto_requote = st.checkbox("Re-Quote Pinned Post into Communities", value=True, key="multi_promo_auto_requote", help="Automatically queues follow-up quote posts into each account's assigned communities with interactive cards.")
                schedule_teasers = False

            elif "Recurring" in exec_mode:
                st.write("### Recurring Settings (No Links / Organic Ollama DM-Bait)")
                st.info("In **Recurring Vault Mode**, participating accounts automatically post flirty DM-bait captions generated dynamically by Ollama with **strictly no links attached**.")
                
                col_rec1, col_rec2, col_rec3 = st.columns(3)
                with col_rec1:
                    interval_hours = st.number_input("Interval (Hours)", min_value=0, value=1, step=1)
                with col_rec2:
                    interval_minutes = st.number_input("Interval (Minutes)", min_value=0, max_value=59, value=45, step=1)
                with col_rec3:
                    run_count = st.number_input("Total Runs", min_value=1, max_value=None, value=10, step=1, help="No run limit.")
                    
                image_frequency = st.number_input("Image Usage (Runs with Media)", min_value=0, max_value=None, value=run_count, step=1)
            
            publish_triggered = st.button("Execute Publish Sequence", type="primary", use_container_width=True)
            
            st.divider()
            col_q_title, col_q_sync = st.columns([0.7, 0.3])
            with col_q_title:
                st.subheader(":material/event: Scheduled Queue")
                st.write("Manage upcoming publishing jobs, recurring runs, and execution schedules.")
            with col_q_sync:
                if st.button(":material/sync: Sync Accounts to Queue", use_container_width=True, help="Immediately adds any newly added or active profiles into all pending scheduled jobs."):
                    synced_count = sync_accounts_to_queued_jobs()
                    st.success(f"Synchronized {synced_count} active accounts across all pending jobs!")
                    import time
                    time.sleep(1)
                    st.rerun()

            # Background Worker Daemon Health & Control Banner
            import worker_daemon
            is_worker_running = worker_daemon.is_worker_running()

            col_w_banner, col_w_ctrl = st.columns([0.72, 0.28])
            if is_worker_running:
                col_w_banner.success("● **Background Worker Daemon is Active** — Processing scheduled queue & auto-responder.")
                if col_w_ctrl.button(":material/stop: Stop Worker Daemon", key="btn_stop_worker_daemon", type="secondary", use_container_width=True, help="Terminates background_worker.py and stops all scheduled post processing."):
                    ok_stop, msg_stop = worker_daemon.stop_worker_daemon(os.path.dirname(os.path.abspath(__file__)))
                    if ok_stop:
                        st.toast(msg_stop)
                        time.sleep(0.5)
                        st.rerun()
                    else:
                        st.error(msg_stop)
            else:
                col_w_banner.warning("○ **Background Worker Daemon is Offline** — Scheduled jobs will not fire automatically.")
                if col_w_ctrl.button(":material/play_arrow: Start Worker Daemon", key="btn_start_worker_daemon", type="primary", use_container_width=True, help="Starts background_worker.py to process queued jobs."):
                    ok_start, msg_start = worker_daemon.start_worker_daemon(os.path.dirname(os.path.abspath(__file__)))
                    if ok_start:
                        st.toast(msg_start)
                        time.sleep(0.5)
                        st.rerun()
                    else:
                        st.error(msg_start)
            
            queue_data = []
            @st.dialog("Edit Scheduled Run Time")
            def edit_job_modal(job_id, current_dt_iso):
                import datetime
                current_dt = datetime.datetime.fromisoformat(current_dt_iso)
                st.write(f"Editing scheduled time for run `{job_id}`.")
                new_date = st.date_input("New Date", value=current_dt.date())
                new_time = st.time_input("New Time", value=current_dt.time())
                
                if st.button("Save New Time", use_container_width=True):
                    new_dt = datetime.datetime.combine(new_date, new_time)
                    fresh_q = []
                    for attempt in range(5):
                        try:
                            with open("scheduled_queue.json", "r") as f:
                                c = f.read().strip()
                                if not c: raise Exception()
                                fresh_q = json.loads(c)
                            break
                        except Exception:
                            import time
                            time.sleep(0.5)
                    
                    if fresh_q:
                        for j in fresh_q:
                            if j['id'] == job_id:
                                j['scheduled_datetime'] = new_dt.isoformat()
                        with open("scheduled_queue.json", "w") as f:
                            json.dump(fresh_q, f, indent=4)
                        st.success("Scheduled time updated!")
                        import time
                        time.sleep(0.5)
                        st.rerun()
                        
            if os.path.exists("scheduled_queue.json"):

                for attempt in range(5):
                    try:
                        with open("scheduled_queue.json", "r") as f:
                            c = f.read().strip()
                            if not c:
                                raise Exception("File temporarily empty")
                            queue_data = json.loads(c)
                        break
                    except Exception:
                        import time
                        time.sleep(0.5)
            
            if queue_data:
                import datetime
                import re
                now = datetime.datetime.now()
                
                # Active job detection from worker_state.json or recent worker.log
                active_job_id = None
                if os.path.exists("worker_state.json"):
                    try:
                        with open("worker_state.json", "r") as wf:
                            active_job_id = json.load(wf).get("active_job_id")
                    except Exception:
                        pass
                if not active_job_id and os.path.exists("worker.log"):
                    try:
                        with open("worker.log", "rb") as wf:
                            wf.seek(max(0, os.path.getsize("worker.log") - 50000))
                            tail = wf.read().decode("utf-8", errors="ignore")
                            matches = re.findall(r"Executing job (\S+)", tail)
                            if matches:
                                active_job_id = matches[-1]
                    except Exception:
                        pass

                # Parse times and sort
                for job in queue_data:
                    try:
                        job['dt'] = datetime.datetime.fromisoformat(job['scheduled_datetime'])
                    except:
                        job['dt'] = now
                queue_data = sorted(queue_data, key=lambda x: x['dt'])
                
                # Metrics calculation
                def get_job_posts_count(j):
                    if j.get('job_type') == 'lead_post':
                        return 1
                    elif j.get('job_type') == 'booster_post':
                        return len(j.get('booster_accounts', []))
                    elif j.get('job_type') == 'lead_booster':
                        return len(j.get('active_drafts', {})) + len(j.get('booster_accounts', []))
                    return len(j.get('active_drafts', {}))

                total_posts = sum(get_job_posts_count(j) for j in queue_data)
                
                # Unique accounts mapped across all jobs
                unique_accounts = set()
                for job in queue_data:
                    unique_accounts.update(job.get('active_drafts', {}).keys())
                    if job.get('lead_account'):
                        unique_accounts.add(job.get('lead_account'))
                    if job.get('booster_accounts'):
                        unique_accounts.update(job.get('booster_accounts', []))
                
                # Next / Active run calculation
                active_job = next((j for j in queue_data if j['id'] == active_job_id), None)
                if active_job:
                    next_job = active_job
                    time_diff = next_job['dt'] - now
                    relative_time = "Running / In Progress"
                else:
                    next_job = next((j for j in queue_data if j['dt'] > now), queue_data[0])
                    time_diff = next_job['dt'] - now
                    if time_diff.total_seconds() > 0:
                        minutes = int(time_diff.total_seconds() / 60)
                        if minutes > 1440:
                            relative_time = f"in {minutes // 1440} days"
                        elif minutes > 60:
                            relative_time = f"in {minutes // 60} hrs {minutes % 60} mins"
                        else:
                            relative_time = f"in {minutes} mins"
                    else:
                        relative_time = "Next Up"
                    
                col_m1, col_m2, col_m3, col_m4 = st.columns(4)
                col_m1.metric("Queued Jobs", len(queue_data))
                col_m2.metric("Total Posts", total_posts)
                col_m3.metric("Accounts", len(unique_accounts))
                col_m4.metric("Next Run", next_job['dt'].strftime("%H:%M"), relative_time)
                
                st.divider()
                
                # Highlight Next Run
                st.write("**NEXT RUN**")
                with st.container(border=True):
                    c_n1, c_n2, c_n3 = st.columns([2, 2, 1])
                    try:
                        batch_id, run_idx = next_job['id'].split('_')
                        c_n1.write(f"### Batch #{batch_id[-4:]}")
                        c_n1.write(f"Run {run_idx}")
                    except:
                        c_n1.write(f"### Job {next_job['id'][-6:]}")
                        
                    target_epoch_ms = int(next_job['dt'].timestamp() * 1000)
                    formatted_time = next_job['dt'].strftime('%H:%M')
                    post_count = len(next_job.get('active_drafts', {}))
                    is_next_running = (next_job['id'] == active_job_id)
                    status_color = "#fbbf24" if is_next_running else "#93c5fd"
                    status_bg = "rgba(251, 191, 36, 0.2)" if is_next_running else "#1e3a8a"
                    status_text = "Running" if is_next_running else ("Next Up" if time_diff.total_seconds() <= 0 else "Queued")

                    c_n2.html(f"""
                    <div style="font-family: inherit;">
                        <div style="font-size: 1.15rem; font-weight: 700; margin-bottom: 2px;">
                            <span>{formatted_time}</span>
                            <span id="next-run-countdown" style="font-size: 0.85rem; font-weight: 600; color: #38bdf8; background: rgba(56, 189, 248, 0.12); padding: 3px 10px; border-radius: 9999px; margin-left: 6px; display: inline-block;">
                                ({relative_time})
                            </span>
                        </div>
                        <div style="color: #94a3b8; font-size: 0.9rem;">
                            {post_count} posts queued
                        </div>
                    </div>
                    <script>
                    (function() {{
                        const targetMs = {target_epoch_ms};
                        function updateTimer() {{
                            const now = Date.now();
                            const diff = targetMs - now;
                            const badge = document.getElementById("next-run-countdown");
                            const statusBadge = document.getElementById("next-run-status-badge");
                            
                            let deltaText = "";
                            let isRunning = false;
                            if (diff <= 0) {{
                                deltaText = "Running / Starting";
                                isRunning = true;
                            }} else {{
                                const totalSecs = Math.floor(diff / 1000);
                                const hrs = Math.floor(totalSecs / 3600);
                                const mins = Math.floor((totalSecs % 3600) / 60);
                                const secs = totalSecs % 60;
                                if (hrs > 0) {{
                                    deltaText = `in ${{hrs}}h ${{mins}}m ${{secs}}s`;
                                }} else if (mins > 0) {{
                                    deltaText = `in ${{mins}}m ${{secs}}s`;
                                }} else {{
                                    deltaText = `in ${{secs}}s`;
                                }}
                            }}
                            
                            if (badge) {{
                                badge.innerText = isRunning ? deltaText : `(${{deltaText}})`;
                                if (isRunning) {{
                                    badge.style.color = "#fbbf24";
                                    badge.style.background = "rgba(251, 191, 36, 0.15)";
                                }}
                            }}
                            if (statusBadge && isRunning) {{
                                statusBadge.innerText = "Running";
                                statusBadge.style.color = "#fbbf24";
                                statusBadge.style.background = "rgba(251, 191, 36, 0.2)";
                            }}
                            
                            try {{
                                const metrics = document.querySelectorAll('[data-testid="stMetric"]');
                                for (const m of metrics) {{
                                    const label = m.querySelector('[data-testid="stMetricLabel"]');
                                    if (label && label.innerText.includes("Next Run")) {{
                                        const delta = m.querySelector('[data-testid="stMetricDelta"] span') || m.querySelector('[data-testid="stMetricDelta"]');
                                        if (delta) {{
                                            delta.innerText = deltaText;
                                        }}
                                    }}
                                }}
                            }} catch(e) {{}}
                        }}
                        
                        updateTimer();
                        if (window._nextRunTimerInterval) {{
                            clearInterval(window._nextRunTimerInterval);
                        }}
                        window._nextRunTimerInterval = setInterval(updateTimer, 1000);
                    }})();
                    </script>
                    """, unsafe_allow_javascript=True)
                    
                    c_n3.markdown(f"<span id='next-run-status-badge' style='background:{status_bg};color:{status_color};padding:4px 12px;border-radius:12px;font-size:0.85rem;font-weight:600;'>{status_text}</span>", unsafe_allow_html=True)
                
                st.write("")
                st.write("**UPCOMING JOBS**")
                
                # Group by Batch
                batches = {}
                for job in queue_data:
                    parts = job['id'].split('_')
                    b_id = parts[0] if len(parts) >= 2 else job['id']
                    if b_id not in batches: batches[b_id] = []
                    batches[b_id].append(job)
                    
                for b_id, jobs in batches.items():
                    with st.expander(f":material/layers: BATCH #{b_id[-6:]} ({len(jobs)} scheduled runs)", expanded=True):
                        # Table Header
                        col_h1, col_h2, col_h3, col_h4, col_h5 = st.columns([1, 2, 2, 1.5, 1.5])
                        col_h1.caption("RUN")
                        col_h2.caption("SCHEDULED TIME")
                        col_h3.caption("VOLUME")
                        col_h4.caption("STATUS")
                        col_h5.caption("ACTIONS")
                        st.write("")
                        
                        for job in jobs:
                            col_q1, col_q2, col_q3, col_q4, col_q5 = st.columns([1, 2, 2, 1.5, 1.5])
                            
                            parts = job['id'].split('_')
                            if job.get('job_type') == 'lead_post':
                                col_q1.write(f"Lead #{parts[-1]}")
                            elif job.get('job_type') == 'booster_post':
                                col_q1.write(f"Boost #{parts[-1]}")
                            elif job.get('job_type') == 'individual_promo':
                                col_q1.write(f"Promo #{parts[-1]}")
                            elif job.get('job_type') == 'self_quote_pinned':
                                col_q1.write(f"Re-Quote #{parts[-1]}")
                            elif job.get('job_type') == 'organic_teaser':
                                col_q1.write(f"Teaser #{parts[-1]}")
                            elif len(parts) >= 2:
                                col_q1.write(f"Run {parts[-1]}")
                            else:
                                col_q1.write("Single")
                                
                            dt = job['dt']
                            diff = dt - now
                            is_running_now = (job['id'] == active_job_id)

                            if is_running_now:
                                rel = "Processing"
                                status_badge = "<span style='color:#fbbf24;font-weight:600;'>Running</span>"
                            elif diff.total_seconds() <= 0:
                                rel = "Next Up"
                                status_badge = "<span style='color:#38bdf8;font-weight:600;'>Queued (Pending)</span>"
                            else:
                                mins = int(diff.total_seconds() / 60)
                                if mins > 1440: rel = f"in {mins // 1440} days"
                                elif mins > 60: rel = f"in {mins // 60} hrs"
                                else: rel = f"in {mins} mins"
                                status_badge = "<span style='color:#94a3b8;'>Queued</span>"
                                
                            col_q2.markdown(f"**{dt.strftime('%H:%M')}**<br><span style='color:#71717a;font-size:0.8rem;'>{dt.strftime('%b %d, %Y')} ({rel})</span>", unsafe_allow_html=True)
                            
                            if job.get('job_type') == 'lead_post':
                                col_q3.write(f"1 post ({job.get('lead_account')})")
                            elif job.get('job_type') == 'booster_post':
                                num_boosters = len(job.get('booster_accounts', []))
                                col_q3.write(f"{num_boosters} booster quote posts")
                            elif job.get('job_type') == 'lead_booster':
                                num_posts = len(job.get('active_drafts', {})) + len(job.get('booster_accounts', []))
                                col_q3.write(f"{num_posts} posts (Lead + Boosters)")
                            elif job.get('job_type') == 'individual_promo':
                                num_posts = len(job.get('active_drafts', {}))
                                pin_tag = " (Pinned)" if job.get("pin_post") else ""
                                has_vids = any(str(p).lower().endswith(('.mp4', '.mov', '.webm', '.mkv')) for p in job.get('uploaded_images', {}).values())
                                media_tag = " (Videos & Links)" if has_vids else (" (Media & Links)" if job.get('uploaded_images') else " (Links)")
                                multi_tag = " [Multi-Link]" if job.get('multi_links') else ""
                                col_q3.write(f"{num_posts} promo posts{media_tag}{pin_tag}{multi_tag}")
                            elif job.get('job_type') == 'self_quote_pinned':
                                num_posts = len(job.get('active_drafts', {}))
                                col_q3.write(f"{num_posts} re-quote pinned cards")
                            elif job.get('job_type') == 'organic_teaser':
                                num_posts = len(job.get('active_drafts', {}))
                                m_cnt = len(job.get('uploaded_images', {}))
                                if m_cnt == 0:
                                    col_q3.write(f"{num_posts} organic teasers (Pure Text)")
                                elif m_cnt == num_posts:
                                    col_q3.write(f"{num_posts} organic teasers (All Media)")
                                else:
                                    col_q3.write(f"{num_posts} organic teasers ({m_cnt} Media, {num_posts - m_cnt} Text)")
                            elif job.get('amy_only'):
                                num_posts = len(job.get('active_drafts', {}))
                                col_q3.write(f"{num_posts} vault posts (Amy Only)")
                            else:
                                num_posts = len(job.get('active_drafts', {}))
                                col_q3.write(f"{num_posts} posts")
                            
                            col_q4.markdown(status_badge, unsafe_allow_html=True)
                            
                            a1, a2 = col_q5.columns(2)
                            if a1.button(":material/edit:", key=f"edit_job_{job['id']}", help="Edit Scheduled Time"):
                                edit_job_modal(job['id'], job['scheduled_datetime'])
                            
                            if a2.button(f":material/close:", key=f"del_job_{job['id']}", help="Cancel Job"):
                                # Ensure we load fresh queue to avoid race conditions
                                fresh_q = []
                                for attempt in range(5):
                                    try:
                                        with open("scheduled_queue.json", "r") as f:
                                            c = f.read().strip()
                                            if not c:
                                                raise Exception("File temporarily empty")
                                            fresh_q = json.loads(c)
                                        break
                                    except Exception:
                                        import time
                                        time.sleep(0.5)
                                
                                if fresh_q:
                                    fresh_q = [j for j in fresh_q if j['id'] != job['id']]
                                    with open("scheduled_queue.json", "w") as f:
                                        json.dump(fresh_q, f, indent=4)
                                st.rerun()
                                
                        st.write("")
            else:
                st.info("There are currently no publishing jobs waiting in the queue.")
            
            # --- PHASE 3: SEQUENTIAL EXECUTION (Index-Based Distribution) ---
            if publish_triggered:
                all_keys = list(communities_cache.keys())
                loaded_assignments = load_community_assignments()
                pool_selections = {k: (st.session_state.pool_selections.get(k) or loaded_assignments.get(k) or []) for k in all_keys}
                scheduled_datetime = datetime.datetime.combine(schedule_date, schedule_time)
                now = datetime.datetime.now()
                
                if "Lead + Booster" in exec_mode:
                    if not selected_lead_account:
                        st.error("Please select a Lead Account first.")
                    else:
                        vault_file = "promo_vault_drafts.json"
                        media_dir = "promo_vault_media"
                        vault_payloads = []
                        if os.path.exists(vault_file):
                            try:
                                with open(vault_file, "r", encoding="utf-8") as f:
                                    data = json.load(f)
                                    vault_payloads = list(data.values()) if isinstance(data, dict) else data
                            except Exception:
                                pass
                            
                        booster_captions = []
                        if os.path.exists("booster_vault_drafts.json"):
                            try:
                                with open("booster_vault_drafts.json", "r", encoding="utf-8") as bf:
                                    booster_captions = json.load(bf)
                            except Exception:
                                pass
                            
                        if not vault_payloads:
                            st.error(f"Your Promo Vault ({vault_file}) is empty! Add promo content first before running.")
                        elif not booster_captions:
                            st.error("Your Booster Vault (booster_vault_drafts.json) is empty! Add captions first before running.")
                        else:
                            import random, shutil
                            base_job_id = str(int(time.time()))
                            os.makedirs("scheduled_uploads", exist_ok=True)
                            
                            runs_with_images = set(random.sample(range(lead_run_count), min(int(lead_media_freq), lead_run_count)))
                            booster_accts = [
                                k for k in all_keys 
                                if k != selected_lead_account 
                                and pool_selections.get(k)
                            ]
                            
                            new_lead_boost_jobs = []
                            # 1. Queue Lead Account Jobs
                            for i in range(lead_run_count):
                                lead_job_dt = scheduled_datetime + datetime.timedelta(hours=lead_interval_hours * i, minutes=lead_interval_minutes * i)
                                
                                lead_choice = random.choice(vault_payloads)
                                lead_msg = lead_choice.get("message", "")
                                lead_cmts = lead_choice.get("comments", "").strip()
                                if not lead_cmts:
                                    import string
                                    lead_cmts = "---".join("".join(random.choices(string.ascii_lowercase, k=5)) for _ in range(14))
                                    
                                job_active_drafts = {selected_lead_account: lead_msg}
                                job_active_comments = {selected_lead_account: lead_cmts}
                                uploaded_images_paths = {}
                                
                                if i in runs_with_images:
                                    vault_img_files = []
                                    if os.path.exists(media_dir):
                                        vault_img_files = [f for f in os.listdir(media_dir) if os.path.isfile(os.path.join(media_dir, f))]
                                        
                                    if vault_img_files:
                                        chosen_img = random.choice(vault_img_files)
                                        comm_img_path = os.path.join(media_dir, chosen_img)
                                        safe_pid = "".join([c for c in selected_lead_account if c.isalnum()]).rstrip()
                                        img_name = os.path.basename(comm_img_path)
                                        dest_path = os.path.join("scheduled_uploads", f"{base_job_id}_lead_{i}_{safe_pid}_{img_name}")
                                        shutil.copy2(comm_img_path, dest_path)
                                        uploaded_images_paths[selected_lead_account] = dest_path
                                
                                lead_job = {
                                    "id": f"{base_job_id}_lead_{i}",
                                    "scheduled_datetime": lead_job_dt.isoformat(),
                                    "job_type": "lead_post",
                                    "lead_account": selected_lead_account,
                                    "active_drafts": job_active_drafts,
                                    "active_comments": job_active_comments,
                                    "pool_selections": {selected_lead_account: pool_selections.get(selected_lead_account, [])},
                                    "bulk_json_drafts": [],
                                    "uploaded_images": uploaded_images_paths,
                                    "pool_cap": int(lead_pool_cap) if 'lead_pool_cap' in locals() else 7
                                }
                                new_lead_boost_jobs.append(lead_job)

                            # 2. Queue Booster Account Jobs
                            booster_start_dt = scheduled_datetime + datetime.timedelta(minutes=first_booster_delay_mins)
                            is_quote_post = ("Quote" in booster_posting_action) if 'booster_posting_action' in locals() else True
                            for j in range(boost_run_count):
                                boost_job_dt = booster_start_dt + datetime.timedelta(hours=boost_interval_hours * j, minutes=boost_interval_minutes * j)
                                
                                booster_cmts = {}
                                for b_acct in booster_accts:
                                    import string
                                    booster_cmts[b_acct] = "---".join("".join(random.choices(string.ascii_lowercase, k=5)) for _ in range(14))
                                    
                                boost_job = {
                                    "id": f"{base_job_id}_boost_{j}",
                                    "scheduled_datetime": boost_job_dt.isoformat(),
                                    "job_type": "booster_post",
                                    "lead_account": selected_lead_account,
                                    "booster_accounts": booster_accts,
                                    "quote_mode": is_quote_post,
                                    "quote_limit": int(boost_quote_count) if 'boost_quote_count' in locals() else 4,
                                    "wave_index": j,
                                    "pool_cap": int(lead_pool_cap) if 'lead_pool_cap' in locals() else 7,
                                    "active_drafts": {},
                                    "active_comments": booster_cmts,
                                    "pool_selections": {k: pool_selections.get(k, []) for k in booster_accts},
                                    "bulk_json_drafts": [],
                                    "uploaded_images": {},
                                    "booster_captions": booster_captions
                                }
                                new_lead_boost_jobs.append(boost_job)

                            import queue_syncer
                            fresh_q = []
                            with open("scheduled_queue.json", "a+") as fq:
                                queue_syncer._flock_ex(fq)
                                try:
                                    fq.seek(0)
                                    raw_q = fq.read().strip()
                                    if raw_q:
                                        fresh_q = json.loads(raw_q)
                                    fresh_q.extend(new_lead_boost_jobs)
                                    for j in fresh_q:
                                        j.pop('dt', None)
                                    fq.seek(0)
                                    fq.truncate()
                                    json.dump(fresh_q, fq, indent=4)
                                    fq.flush()
                                    os.fsync(fq.fileno())
                                finally:
                                    queue_syncer._flock_un(fq)
                                
                            st.success(f"Queued {lead_run_count} Lead Posts (every {lead_interval_hours}h {lead_interval_minutes}m) and {boost_run_count} Booster Runs (every {boost_interval_hours}h {boost_interval_minutes}m) starting from {scheduled_datetime.strftime('%Y-%m-%d %H:%M:%S')}.")
                            st.info("Please make sure the background worker is running. (Run `./start_worker.sh` in your terminal)")
                            time.sleep(2)
                            st.rerun()

                elif exec_mode == "All Accounts Individual Promo (Lead Vault)" or "Recurring" in exec_mode:
                    is_individual_promo = (exec_mode == "All Accounts Individual Promo (Lead Vault)") or ("Promo" in exec_mode)
                    is_multi_link_promo = (exec_mode == "Recurring Promo Vault Run (Multi-Link Auto-Poster)")
                    multi_promo_links = []
                    if is_multi_link_promo:
                        raw_links_str = st.session_state.get("rec_multi_promo_links", "")
                        if raw_links_str:
                            multi_promo_links = [l.strip() for l in raw_links_str.splitlines() if l.strip()]
                        if not multi_promo_links:
                            multi_promo_links = list(DEFAULT_PROMO_LINKS)

                    vault_file = "multilink_vault_drafts.json" if exec_mode == "Recurring Promo Vault Run (Multi-Link Auto-Poster)" else ("promo_vault_drafts.json" if is_individual_promo else "saved_drafts.json")
                    media_dir = "promo_vault_media" if is_individual_promo else "image_vault"
                    
                    vault_payloads = []
                    vault_read_err = None
                    if os.path.exists(vault_file):
                        try:
                            with open(vault_file, "r", encoding="utf-8") as f:
                                data = json.load(f)
                                vault_payloads = list(data.values()) if isinstance(data, dict) else data
                        except Exception as ve:
                            vault_read_err = ve
                    
                    # For Recurring Vault Run (Auto-Poster), captions are generated dynamically via Ollama.
                    # If saved_drafts.json is empty or not yet created, auto-populate from ai_responder caption bank.
                    if not vault_payloads and exec_mode == "Recurring Vault Run (Auto-Poster)":
                        try:
                            from ai_responder import CAPTION_FALLBACKS
                            vault_payloads = [{"message": c, "comments": ""} for c in CAPTION_FALLBACKS]
                            with open(vault_file, "w", encoding="utf-8") as f:
                                json.dump({f"draft_{idx+1}": p for idx, p in enumerate(vault_payloads)}, f, indent=4, ensure_ascii=False)
                        except Exception:
                            vault_payloads = [{"message": "dms wide open if u wanna trade or chat", "comments": ""}]

                    if vault_read_err and not vault_payloads:
                        st.error(f"Failed to load Vault ({vault_file}): {vault_read_err}")
                    elif not vault_payloads:
                        st.error(f"Your Vault ({vault_file}) is empty! Please save some drafts to the Vault first before running.")
                    else:
                        import random
                        base_job_id = str(int(time.time()))
                        os.makedirs("scheduled_uploads", exist_ok=True)
                        
                        runs_with_images = set(random.sample(range(run_count), min(int(image_frequency), run_count)))
                        
                        # Prepare media file pool respecting user filter (Videos Only, Images Only, or All Media)
                        media_filter_code = "all"
                        vault_media_pool = []
                        if os.path.exists(media_dir):
                            all_vault_files = [f for f in os.listdir(media_dir) if os.path.isfile(os.path.join(media_dir, f))]
                            if is_individual_promo and 'promo_media_filter' in locals():
                                if "Videos Only" in promo_media_filter:
                                    media_filter_code = "videos_only"
                                    vault_media_pool = [f for f in all_vault_files if f.lower().endswith(('.mp4', '.mov', '.webm', '.mkv'))]
                                elif "Images Only" in promo_media_filter:
                                    media_filter_code = "images_only"
                                    vault_media_pool = [f for f in all_vault_files if f.lower().endswith(('.jpg', '.jpeg', '.png', '.webp', '.gif'))]
                                else:
                                    media_filter_code = "all"
                                    vault_media_pool = [f for f in all_vault_files if f.lower().endswith(('.mp4', '.mov', '.webm', '.mkv', '.jpg', '.jpeg', '.png', '.webp', '.gif'))]
                            else:
                                vault_media_pool = all_vault_files
                        if not vault_media_pool and media_filter_code == "all" and os.path.exists(media_dir):
                            vault_media_pool = [f for f in os.listdir(media_dir) if os.path.isfile(os.path.join(media_dir, f))]

                        is_organic_vault_run = (exec_mode == "Recurring Vault Run (Auto-Poster)")
                        is_amy_only_run = False

                        eligible_accounts = [p_id for p_id in all_keys if pool_selections.get(p_id)]
                        if not eligible_accounts:
                            st.error("No accounts have assigned communities in the Pool. Please select at least one community for your accounts in the Account-Specific Content Router above.")
                            st.stop()

                        new_scheduled_jobs = []
                        for i in range(run_count):
                            job_dt = scheduled_datetime + datetime.timedelta(hours=interval_hours * i, minutes=interval_minutes * i)
                            
                            job_active_drafts = {}
                            job_active_comments = {}
                            uploaded_images_paths = {}
                            
                            shuffled_vault = list(vault_payloads)
                            random.shuffle(shuffled_vault)
                            vault_cursor = 0
                            
                            shuffled_media = list(vault_media_pool)
                            random.shuffle(shuffled_media)
                            media_cursor = 0

                            if is_multi_link_promo and multi_promo_links:
                                shuffled_links = list(multi_promo_links)
                                random.shuffle(shuffled_links)
                                link_cursor = 0
                            
                            for p_id in all_keys:
                                if not pool_selections.get(p_id): continue
                                
                                import female_profile_vault
                                p_prof = next((p for p in profiles_data if p.get("id") == p_id), None)
                                
                                choice = shuffled_vault[vault_cursor % len(shuffled_vault)]
                                vault_cursor += 1
                                raw_msg = choice.get("message", "")
                                if is_organic_vault_run:
                                    # Recurring Vault Run: use AI-generated DM-bait caption (strictly NO links)
                                    try:
                                        from ai_responder import generate_ai_caption
                                        ai_cap = generate_ai_caption()
                                        final_msg = ai_cap if ai_cap else raw_msg
                                    except Exception:
                                        final_msg = raw_msg
                                    import re
                                    final_msg = re.sub(r'https?://\S+', '', final_msg).strip()
                                elif is_multi_link_promo and multi_promo_links:
                                    assigned_link = shuffled_links[link_cursor % len(shuffled_links)]
                                    link_cursor += 1
                                    final_msg = format_promo_message(raw_msg, assigned_link, clean=True)
                                elif is_individual_promo:
                                    final_msg = format_promo_message(raw_msg, my_promo_link)
                                else:
                                    final_msg = raw_msg
                                final_msg = community_variator.resolve_name_placeholders(final_msg, p_id)
                                    
                                job_active_drafts[p_id] = final_msg
                                import string
                                job_active_comments[p_id] = choice.get("comments", "").strip() or "---".join("".join(random.choices(string.ascii_lowercase, k=5)) for _ in range(14))
                                
                                if i in runs_with_images:
                                    comm_img = None
                                    comm_img_path = None
                                    
                                    if shuffled_media:
                                        chosen_vault_img = shuffled_media[media_cursor % len(shuffled_media)]
                                        media_cursor += 1
                                        comm_img_path = os.path.join(media_dir, chosen_vault_img)
                                    elif 'bulk_images' in locals() and bulk_images:
                                        comm_img = random.choice(bulk_images)
                                    else:
                                        comm_img = uploaded_images.get(p_id)
                                        
                                    if comm_img_path:
                                        import shutil
                                        safe_pid = "".join([c for c in p_id if c.isalnum()]).rstrip()
                                        img_name = os.path.basename(comm_img_path)
                                        dest_path = os.path.join("scheduled_uploads", f"{base_job_id}_promo_{i}_{safe_pid}_{img_name}" if is_individual_promo else f"{base_job_id}_{i}_{safe_pid}_{img_name}")
                                        shutil.copy2(comm_img_path, dest_path)
                                        uploaded_images_paths[p_id] = dest_path
                                    elif comm_img:
                                        safe_pid = "".join([c for c in p_id if c.isalnum()]).rstrip()
                                        img_path = os.path.join("scheduled_uploads", f"{base_job_id}_promo_{i}_{safe_pid}_{comm_img.name}" if is_individual_promo else f"{base_job_id}_{i}_{safe_pid}_{comm_img.name}")
                                        with open(img_path, "wb") as f: 
                                            f.write(comm_img.getbuffer())
                                        uploaded_images_paths[p_id] = img_path
                                    
                            job_tag = "promo" if is_individual_promo else "vault"
                            if is_multi_link_promo and multi_promo_links:
                                formatted_bulk_vault = [format_promo_message(x.get("message", ""), multi_promo_links[idx % len(multi_promo_links)], clean=True) for idx, x in enumerate(vault_payloads) if isinstance(x, dict) and x.get("message")]
                            else:
                                formatted_bulk_vault = [format_promo_message(x.get("message", ""), my_promo_link) if is_individual_promo else x.get("message", "") for x in vault_payloads if isinstance(x, dict) and x.get("message")]
                            new_job = {
                                "id": f"{base_job_id}_{job_tag}_{i}",
                                "scheduled_datetime": job_dt.isoformat(),
                                "job_type": "individual_promo" if is_individual_promo else "standard_post",
                                "ai_vault_run": is_organic_vault_run,
                                "amy_only": is_amy_only_run,
                                "pin_post": auto_pin_post if is_individual_promo else False,
                                "has_media": (i in runs_with_images),
                                "media_filter": media_filter_code,
                                # Amy-only (Recurring Vault Run) must NEVER append tracking links
                                "clean_links": False if is_amy_only_run else (True if is_multi_link_promo else False),
                                "multi_links": multi_promo_links if is_multi_link_promo else [],
                                "active_drafts": job_active_drafts,
                                "active_comments": job_active_comments,
                                "pool_selections": {k: pool_selections.get(k, []) for k in job_active_drafts.keys()},
                                "bulk_json_drafts": formatted_bulk_vault,
                                "uploaded_images": uploaded_images_paths
                            }
                            new_scheduled_jobs.append(new_job)
                            
                        # If Individual Promo mode, queue follow-up re-quote and daily organic teaser jobs
                        if is_individual_promo and auto_requote:
                            requote_dt = scheduled_datetime + datetime.timedelta(minutes=25)
                            requote_drafts = {
                                p_id: "quote" for p_id in all_keys 
                                if pool_selections.get(p_id)
                            }
                            requote_job = {
                                "id": f"{base_job_id}_requote_0",
                                "scheduled_datetime": requote_dt.isoformat(),
                                "job_type": "self_quote_pinned",
                                "active_drafts": requote_drafts,
                                "active_comments": {},
                                "pool_selections": {k: pool_selections.get(k, []) for k in requote_drafts.keys()},
                                "bulk_json_drafts": [],
                                "uploaded_images": {}
                            }
                            new_scheduled_jobs.append(requote_job)
                            
                        if exec_mode == "All Accounts Individual Promo (Lead Vault)" and schedule_teasers:
                            teaser_drafts_pool = []
                            if os.path.exists("teaser_vault_drafts.json"):
                                try:
                                    with open("teaser_vault_drafts.json", "r") as tf:
                                        t_data = json.load(tf)
                                        teaser_drafts_pool = list(t_data.values()) if isinstance(t_data, dict) else t_data
                                except Exception:
                                    pass
                            if not teaser_drafts_pool:
                                teaser_drafts_pool = [{"message": "so horny today, come check my profile before i take it down <3 #nsfwtwt"}]
                                
                            teaser_vault_media = []
                            if teaser_media_pct > 0 and os.path.exists("promo_vault_media"):
                                teaser_vault_media = [os.path.join("promo_vault_media", f) for f in os.listdir("promo_vault_media") if os.path.isfile(os.path.join("promo_vault_media", f))]
                            
                            flat_teaser_strings = [x.get("message", "") if isinstance(x, dict) else str(x) for x in teaser_drafts_pool if x]

                            for t_idx in range(int(teaser_count)):
                                t_dt = scheduled_datetime + datetime.timedelta(minutes=45 + (int(teaser_interval_mins) * t_idx))
                                t_active_drafts = {}
                                t_active_comments = {}
                                t_uploaded_images = {}
                                
                                shuffled_teasers = list(teaser_drafts_pool)
                                random.shuffle(shuffled_teasers)
                                teaser_cursor = 0
                                
                                for p_id in all_keys:
                                    if not pool_selections.get(p_id):
                                        continue
                                    t_choice = shuffled_teasers[teaser_cursor % len(shuffled_teasers)]
                                    teaser_cursor += 1
                                    t_msg = t_choice.get("message", "") if isinstance(t_choice, dict) else str(t_choice)
                                    t_active_drafts[p_id] = t_msg
                                    import string
                                    t_active_comments[p_id] = "---".join("".join(random.choices(string.ascii_lowercase, k=5)) for _ in range(14))
                                    
                                    # Attach media only if chosen within teaser_media_pct probability
                                    should_attach = (random.random() < (teaser_media_pct / 100.0)) if (teaser_media_pct > 0 and teaser_vault_media) else False
                                    if should_attach:
                                        chosen_t_img = random.choice(teaser_vault_media)
                                        safe_pid = "".join([c for c in p_id if c.isalnum()]).rstrip()
                                        img_name = os.path.basename(chosen_t_img)
                                        dest_path = os.path.join("scheduled_uploads", f"{base_job_id}_teaser_{t_idx}_{safe_pid}_{img_name}")
                                        import shutil
                                        shutil.copy2(chosen_t_img, dest_path)
                                        t_uploaded_images[p_id] = dest_path
                                        
                                teaser_job = {
                                    "id": f"{base_job_id}_teaser_{t_idx}",
                                    "scheduled_datetime": t_dt.isoformat(),
                                    "job_type": "organic_teaser",
                                    "has_media": bool(t_uploaded_images),
                                    "active_drafts": t_active_drafts,
                                    "active_comments": t_active_comments,
                                    "pool_selections": {k: pool_selections.get(k, []) for k in t_active_drafts.keys()},
                                    "bulk_json_drafts": flat_teaser_strings,
                                    "uploaded_images": t_uploaded_images
                                }
                                new_scheduled_jobs.append(teaser_job)
                                
                        import queue_syncer
                        fresh_q = []
                        with open("scheduled_queue.json", "a+") as fq:
                            queue_syncer._flock_ex(fq)
                            try:
                                fq.seek(0)
                                raw_q = fq.read().strip()
                                if raw_q:
                                    fresh_q = json.loads(raw_q)
                                fresh_q.extend(new_scheduled_jobs)
                                for j in fresh_q:
                                    j.pop('dt', None)
                                fq.seek(0)
                                fq.truncate()
                                json.dump(fresh_q, fq, indent=4)
                                fq.flush()
                                os.fsync(fq.fileno())
                            finally:
                                queue_syncer._flock_un(fq)
                            
                        if is_individual_promo:
                            req_text = "1 Re-Quote job, " if auto_requote else ""
                            teas_text = f"{teaser_count} Organic Teasers ({teaser_media_pct}% Media)" if schedule_teasers else ""
                            multi_text = f" across {len(multi_promo_links)} reshuffled clean links" if is_multi_link_promo else ""
                            st.success(f"Queued {run_count} Primary Promo post(s){multi_text} (Auto-Pin: {auto_pin_post}), {req_text}{teas_text} starting from {scheduled_datetime.strftime('%Y-%m-%d %H:%M:%S')}.")
                        elif is_organic_vault_run:
                            st.success(f"Queued {run_count} Recurring Vault run(s) with pure Ollama captions (No links) starting from {scheduled_datetime.strftime('%Y-%m-%d %H:%M:%S')}.")
                        else:
                            st.success(f"Queued {run_count} recurring jobs starting from {scheduled_datetime.strftime('%Y-%m-%d %H:%M:%S')}.")
                        st.info("Please make sure the background worker is running. (Run `./start_worker.sh` in your terminal)")
                        time.sleep(2)
                        st.rerun()
                        
                else:
                    active_drafts = {
                        k: st.session_state.drafted_messages.get(k, "") 
                        for k in all_keys 
                        if (st.session_state.drafted_messages.get(k, "").strip() or uploaded_images.get(k) is not None)
                    }
                    active_comments = {k: st.session_state.drafted_comments.get(k, "") for k in active_drafts.keys()}
                    
                    if not active_drafts and not bulk_json_drafts:
                        st.warning("Please draft at least one message or provide a Bulk JSON list before executing.")
                    else:
                        if scheduled_datetime > now:
                            job_id = str(int(time.time()))
                            
                            uploaded_images_paths = {}
                            os.makedirs("scheduled_uploads", exist_ok=True)
                            for p_id, comm_img in uploaded_images.items():
                                if comm_img:
                                    safe_pid = "".join([c for c in p_id if c.isalnum()]).rstrip()
                                    img_path = os.path.join("scheduled_uploads", f"{job_id}_{safe_pid}_{comm_img.name}")
                                    with open(img_path, "wb") as f: 
                                        f.write(comm_img.getbuffer())
                                    uploaded_images_paths[p_id] = img_path
                                    
                            new_job = {
                                "id": job_id,
                                "scheduled_datetime": scheduled_datetime.isoformat(),
                                "job_type": "standard_post",
                                "has_media": bool(uploaded_images_paths),
                                "active_drafts": active_drafts,
                                "active_comments": active_comments,
                                "pool_selections": pool_selections,
                                "bulk_json_drafts": bulk_json_drafts,
                                "uploaded_images": uploaded_images_paths
                            }
                            
                            import queue_syncer
                            fresh_q = []
                            with open("scheduled_queue.json", "a+") as fq:
                                queue_syncer._flock_ex(fq)
                                try:
                                    fq.seek(0)
                                    raw_q = fq.read().strip()
                                    if raw_q:
                                        fresh_q = json.loads(raw_q)
                                    fresh_q.append(new_job)
                                    for j in fresh_q:
                                        j.pop('dt', None)
                                    fq.seek(0)
                                    fq.truncate()
                                    json.dump(fresh_q, fq, indent=4)
                                    fq.flush()
                                    os.fsync(fq.fileno())
                                finally:
                                    queue_syncer._flock_un(fq)
                                
                            st.success(f"Post sequence queued for {scheduled_datetime.strftime('%Y-%m-%d %H:%M:%S')}.")
                            st.info("Please make sure the background worker is running. (Run `./start_worker.sh` in your terminal)")
                            
                            time.sleep(2)
                            st.rerun()
                            
                        else:
                            st.divider()
                            st.subheader("Execution Log")
                            
                            # Get accounts to post to (must have drafts and selected pool)
                            keys_to_process = list(active_drafts.keys()) + (list(communities_cache.keys()) if bulk_json_drafts else [])
                            unique_keys = []
                            for k in keys_to_process:
                                if k not in unique_keys:
                                    unique_keys.append(k)
                                    
                            for p_id in unique_keys:
                                if p_id not in active_drafts and not bulk_json_drafts: continue
                                prof_data = next((p for p in profiles_data if p["id"] == p_id), None)
                                
                                st.markdown(f"### Initiating Profile: {p_id}")
                                if not prof_data: continue
                                
                                pool = pool_selections.get(p_id, [])
                                if not pool:
                                    st.warning(f"No communities selected for {p_id}.")
                                    continue
                                    
                                to_post = random.sample(pool, min(2, len(pool)))
                                profile_comms = communities_cache.get(p_id, {})
                                
                                if bulk_json_drafts:
                                    chosen_b = random.choice(bulk_json_drafts)
                                    initial_draft = chosen_b.get("message", "") if isinstance(chosen_b, dict) else str(chosen_b)
                                else:
                                    initial_draft = active_drafts.get(p_id, "")
                                initial_comment = active_comments.get(p_id, "")
                                comm_img = uploaded_images.get(p_id)
                                
                                used_drafts_immediate = set()
                                used_media_immediate = set()
                                if initial_draft:
                                    used_drafts_immediate.add(initial_draft.strip())

                                for i, comm_name in enumerate(to_post):
                                    target_url = profile_comms.get(comm_name, {}).get("url") if isinstance(profile_comms.get(comm_name), dict) else profile_comms.get(comm_name)
                                    if not target_url or "suggested" in target_url:
                                        continue
                                    
                                    current_draft = community_variator.get_unique_community_draft(
                                        p_id, i, initial_draft,
                                        job={"bulk_json_drafts": bulk_json_drafts, "job_type": "standard_post"},
                                        used_drafts=used_drafts_immediate
                                    )
                                    current_comm = community_variator.get_unique_community_comment(i, initial_comment)
                                    
                                    st.write(f"Posting to '{comm_name}' (Community #{i+1} - Unique Content Ensured)...")
                                    temp_file_path = None
                                    if comm_img:
                                        os.makedirs("temp_uploads", exist_ok=True)
                                        safe_pid = "".join([c for c in p_id if c.isalnum()]).rstrip()
                                        temp_file_path = os.path.join("temp_uploads", f"{safe_pid}_{comm_img.name}")
                                        with open(temp_file_path, "wb") as f: 
                                            f.write(comm_img.getbuffer())
                                        temp_file_path = community_variator.get_unique_community_media(
                                            p_id, i, temp_file_path, used_media=used_media_immediate
                                        )
                                    
                                    success = process_profile(prof_data, current_draft, temp_file_path, target_url, current_comm)
                                    if success:
                                        record_community_post(p_id, target_url)
                                    else:
                                        st.warning(f"Post failed for '{comm_name}', skipping record.")
                                    
                                    if temp_file_path and os.path.exists(temp_file_path) and "temp_uploads" in temp_file_path: 
                                        try:
                                            os.remove(temp_file_path)
                                        except Exception:
                                            pass
                                    
                                    wait_time = random.randint(15, 30)
                                    p_bar = st.progress(0)
                                    for secs in range(wait_time):
                                        time.sleep(random.uniform(0.8, 1.5))
                                        p_bar.progress((secs + 1) / wait_time, text=f":material/hourglass_empty: Pacing: Waiting {wait_time - secs}s before next post...")
                                        
                            st.success("Random Publish Complete.")
    else:
        st.info("Configure a user record target inside the 'Manage Accounts' tab first.")

# TAB 2: ACCOUNT CONFIGURATION ADMIN
if page == "Manage Accounts":
    st.header(":material/manage_accounts: Account Management")
    st.write("Manage account profiles, login sessions, community memberships, and account security status.")
    
    # Calculate Metrics
    total_profiles = len(profiles_data) if profiles_data else 0
    active = len([p for p in profiles_data if p.get("status") != "Disabled"])
    disabled = len([p for p in profiles_data if p.get("status") == "Disabled"])
    
    needs_attention = 0
    if "cf_check_results" in st.session_state:
        needs_attention = len([r for r in st.session_state.cf_check_results if r[1] != "OK"])
    elif "sync_auth_failed" in st.session_state and isinstance(st.session_state.sync_auth_failed, list):
        needs_attention = len(st.session_state.sync_auth_failed)
        
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Total Profiles", total_profiles)
    m2.metric("Active", active)
    m3.metric("Needs Attention", needs_attention)
    m4.metric("Disabled", disabled)
    
    st.divider()

    with st.expander(":material/cloud_sync: Remote Phone Relay (Vercel + Supabase)", expanded=False):
        import relay_syncer
        r_cfg = relay_syncer.load_relay_config()
        st.caption("Automatically pull accounts created on your phone via your Vercel + Supabase relay into `profiles.json`.")
        def _regen_relay_token():
            new_tok = relay_syncer.generate_user_token()
            cfg = relay_syncer.load_relay_config()
            cfg["user_token"] = new_tok
            relay_syncer.save_relay_config(cfg)
            st.session_state["relay_cfg_token"] = new_tok

        r_col1, r_col2, r_col_regen = st.columns([0.5, 0.35, 0.15])
        with r_col1:
            r_url = st.text_input("Vercel Relay URL", value=r_cfg.get("relay_url", ""), placeholder="https://your-app.vercel.app", key="relay_cfg_url")
        with r_col2:
            r_token = st.text_input("Your User Token (Auto-Generated)", value=r_cfg.get("user_token", ""), key="relay_cfg_token")
        with r_col_regen:
            st.markdown("<div style='height: 28px;'></div>", unsafe_allow_html=True)
            st.button("Regenerate", key="btn_regen_relay_token", use_container_width=True, on_click=_regen_relay_token)
        if r_token.strip():
            st.caption("Copy this token into your phone userscript:")
            st.code(r_token.strip(), language=None)
        r_col3, r_col4, r_col5 = st.columns([0.35, 0.35, 0.3])
        with r_col3:
            r_enabled = st.checkbox("Auto-Sync in Background Worker", value=bool(r_cfg.get("enabled", False)), key="relay_cfg_enabled")
        with r_col4:
            if st.button("Save Relay Settings", key="btn_save_relay_cfg", use_container_width=True):
                relay_syncer.save_relay_config({
                    "enabled": r_enabled,
                    "relay_url": r_url.strip().rstrip("/"),
                    "user_token": r_token.strip(),
                    "poll_interval_seconds": int(r_cfg.get("poll_interval_seconds", 30)),
                })
                st.success("Relay settings saved to relay_config.json!")
        with r_col5:
            if st.button("Pull Now", key="btn_pull_relay_now", use_container_width=True):
                relay_syncer.save_relay_config({
                    "enabled": r_enabled,
                    "relay_url": r_url.strip().rstrip("/"),
                    "user_token": r_token.strip(),
                    "poll_interval_seconds": int(r_cfg.get("poll_interval_seconds", 30)),
                })
                cnt, err = relay_syncer.sync_from_relay(force=True)
                if err:
                    st.error(f"Relay pull failed: {err}")
                elif cnt > 0:
                    st.success(f"Imported {cnt} new account(s)!")
                    time.sleep(1)
                    st.rerun()
                else:
                    st.info("No new accounts waiting in relay.")

    # Add Profile Dialog
    @st.dialog("Add New Profile")
    def add_profile_modal():
        import import_account
        st.write("Create a new account profile using credentials, an `auth_token`, or a Cookie-Editor JSON export.")
        suggested_id = import_account.get_next_account_id()
        p_id = st.text_input("Profile ID (e.g. account 25)", value=suggested_id)
        username = st.text_input("Username/Email Address (Optional if importing cookies)")
        password = st.text_input("Password (Optional if importing cookies)", type="password")
        auth_token = st.text_input("Account Session Key (auth_token or Cookie JSON)", type="password", help="Optional: Paste auth_token or a Cookie JSON array to bypass login")
        cookies_json = st.text_area(
            "Cookies JSON (Optional — Cookie-Editor / Extension Export)",
            height=130,
            placeholder='[{"name": "auth_token", "value": "...", "domain": ".x.com", ...}]',
            help="Paste the full JSON cookie list from Cookie-Editor or Playwright. Automatically extracts auth_token & ct0 and injects all cookies."
        )
        user_data_dir = st.text_input("Storage Isolation Path", value=f"./user_data/{p_id}" if p_id else "./user_data/")
        
        if st.button("Save Profile", use_container_width=True):
            clean_pid = p_id.strip()
            has_creds = bool(username.strip() and password)
            has_session_input = bool(auth_token.strip() or cookies_json.strip())
            if not clean_pid or (not has_creds and not has_session_input):
                st.error("Provide a Profile ID along with either Username & Password or an auth_token / Cookies JSON.")
            else:
                new_token = ""
                new_ct0 = ""
                if has_session_input:
                    with st.spinner("Injecting session cookies..."):
                        try:
                            ok, err, new_token, new_ct0, cookie_cnt = import_account.resolve_and_inject_session_cookies(
                                user_data_dir,
                                raw_token_input=auth_token,
                                raw_cookies_json=cookies_json,
                            )
                        except ValueError as ve:
                            st.error(str(ve))
                            return
                        if not ok:
                            st.error(f"Failed to inject session cookies: {err}")
                            return
                        if cookie_cnt > 1:
                            st.info(f"Injected {cookie_cnt} cookies into `{user_data_dir}`.")

                new_entry = {
                    "id": clean_pid, 
                    "username": username.strip() or clean_pid, 
                    "password": password, 
                    "user_data_dir": user_data_dir,
                    "auth_token": new_token,
                    "auth_token_added": bool(new_token),
                    "status": "Active"
                }
                if new_ct0:
                    new_entry["ct0"] = new_ct0
                updated_profiles = [p for p in profiles_data if p["id"] != clean_pid]
                updated_profiles.append(new_entry)
                save_profiles(updated_profiles)
                st.success("Profile created successfully!")
                import time
                time.sleep(1)
                st.rerun()

    # Edit Profile Dialog
    @st.dialog("Edit Profile")
    def edit_profile_modal(prof_id):
        prof = next((p for p in profiles_data if p["id"] == prof_id), None)
        if not prof: return
        
        st.subheader(f":material/badge: Profile Configuration: **{prof_id}**")
        st.info("**Profile Status:** This account is actively registered and saved in `profiles.json`. Use this form only if you need to manually modify its attributes.")
        username = st.text_input("Username/Email Address", value=prof.get("username", ""))
        password = st.text_input("Password", value=prof.get("password", ""), type="password")
        
        # Load existing auth_token, fallback to browser cookies if not already in profile dict
        saved_auth_token = prof.get("auth_token", "")
        if not saved_auth_token and prof.get("user_data_dir"):
            saved_auth_token = extract_auth_token_from_cookies(prof.get("user_data_dir"))
            if saved_auth_token:
                prof["auth_token"] = saved_auth_token
                prof["auth_token_added"] = True
                save_profiles(profiles_data)

        auth_token = st.text_input(
            "Account Session Key (auth_token or Cookie JSON)", 
            value=saved_auth_token, 
            type="password", 
            help="Optional: Paste auth_token or a Cookie JSON array to bypass login"
        )
        if saved_auth_token:
            st.caption(f":material/key: Active Session Key: `{saved_auth_token[:8]}...{saved_auth_token[-6:]}`" if len(saved_auth_token) > 14 else ":material/key: Session Key is configured")

        cookies_json = st.text_area(
            "Import / Replace Cookies JSON (Optional — Cookie-Editor / Extension Export)",
            height=120,
            key=f"edit_cookies_json_{prof_id}",
            placeholder='[{"name": "auth_token", "value": "...", "domain": ".x.com", ...}]',
            help="Paste a Cookie-Editor or Playwright JSON cookie array to extract auth_token/ct0 and inject all cookies into this profile."
        )
            
        user_data_dir = st.text_input("Storage Isolation Path", value=prof.get("user_data_dir", f"./user_data/{prof_id}"))
        
        status_opts = ["Active", "Disabled"]
        default_idx = status_opts.index(prof.get("status", "Active")) if prof.get("status", "Active") in status_opts else 0
        status = st.selectbox("Account Status", options=status_opts, index=default_idx)
        
        # Joined Communities section for this account
        acc_comms = communities_cache.get(prof_id, {})
        st.write(f"**Joined Communities ({len(acc_comms)}):**")
        if acc_comms:
            with st.expander(f"View {len(acc_comms)} Joined Communities", expanded=False):
                for c_name, c_info in acc_comms.items():
                    c_url = c_info.get("url", "")
                    st.markdown(f"- **{c_name}** (`{c_url}`)")
        else:
            st.caption("No communities cached for this account yet. Join communities below or sync from X.")
            
        if st.button(":material/sync: Sync Communities from X", key=f"sync_comm_modal_{prof_id}", use_container_width=True):
            with st.spinner("Scraping joined communities from X..."):
                scraped_comms = fetch_joined_communities(prof)
                if scraped_comms:
                    try:
                        with open("communities_cache.json", "r") as f:
                            c_cache = json.load(f)
                        c_cache[prof_id] = scraped_comms
                        with open("communities_cache.json", "w") as f:
                            json.dump(c_cache, f, indent=4)
                        communities_cache[prof_id] = scraped_comms
                        st.success(f"Successfully synced {len(scraped_comms)} communities!")
                        import time
                        time.sleep(1)
                        st.rerun()
                    except Exception as e:
                        st.error(f"Failed to update cache: {e}")
                else:
                    st.warning("No communities found on X, or session needs verification.")

        st.write("---")
        st.write("**:material/badge: Profile Presentation on X (Display Name, Bio & Website)**")
        x_col1, x_col2 = st.columns([0.45, 0.55])
        target_disp_name = x_col1.text_input("Display Name on X", value=prof.get("display_name", ""), key=f"x_disp_name_{prof_id}")
        target_website = x_col1.text_input("Website Link on X", value=prof.get("website", ""), placeholder="https://yourlink.com", key=f"x_web_{prof_id}")
        target_bio = x_col2.text_area("Bio on X", value=prof.get("bio", ""), key=f"x_bio_{prof_id}", height=128)
        
        if st.button(":material/publish: Push Name, Bio & Link to X Profile", key=f"btn_update_x_profile_{prof_id}", use_container_width=True):
            with st.spinner("Connecting to X and updating profile presentation..."):
                import account_login
                import importlib
                importlib.reload(account_login)
                ok, res_msg = account_login.update_account_profile_standalone(
                    prof_id,
                    display_name=target_disp_name,
                    bio=target_bio,
                    website=target_website
                )
                if ok:
                    st.success(res_msg)
                    prof["display_name"] = target_disp_name
                    prof["bio"] = target_bio
                    prof["website"] = target_website
                    save_profiles(profiles_data)
                    import time
                    time.sleep(1)
                    st.rerun()
                else:
                    st.error(res_msg)

        c_save, c_del = st.columns(2)
        if c_save.button("Save Changes", use_container_width=True):
            has_session_input = bool(auth_token.strip() or cookies_json.strip())
            if not username.strip() or (not password and not has_session_input):
                st.error("Provide a Username and either a Password or an auth_token / Cookies JSON.")
            else:
                import import_account
                new_token = prof.get("auth_token", "")
                new_ct0 = prof.get("ct0", "")
                token_is_json = auth_token.strip().startswith("[") or auth_token.strip().startswith("{")

                if cookies_json.strip() or token_is_json:
                    with st.spinner("Updating browser session cookies..."):
                        try:
                            ok, err, parsed_tok, parsed_ct0, cookie_cnt = import_account.resolve_and_inject_session_cookies(
                                user_data_dir,
                                raw_token_input=auth_token,
                                raw_cookies_json=cookies_json,
                            )
                        except ValueError as ve:
                            st.error(str(ve))
                            return
                        if not ok:
                            st.error(f"Could not inject session cookies: {err}")
                            return
                        if parsed_tok:
                            new_token = parsed_tok
                        if parsed_ct0:
                            new_ct0 = parsed_ct0
                        if cookie_cnt:
                            st.info(f"Injected {cookie_cnt} cookies into `{user_data_dir}`.")
                else:
                    new_token = auth_token.strip()
                    if new_token and (new_token != prof.get("auth_token", "") or not prof.get("auth_token_added")):
                        with st.spinner("Updating browser session cookie..."):
                            ok, err = inject_auth_token_cookie(user_data_dir, new_token)
                            if not ok:
                                st.warning(f"Could not inject session cookie: {err}")
                    elif new_token:
                        inject_auth_token_cookie(user_data_dir, new_token)

                updated_profiles = []
                for p in profiles_data:
                    if p["id"] == prof_id:
                        p["username"] = username.strip()
                        p["password"] = password
                        p["auth_token"] = new_token
                        p["auth_token_added"] = bool(new_token)
                        if new_ct0:
                            p["ct0"] = new_ct0
                        p["user_data_dir"] = user_data_dir
                        p["status"] = status
                        p["display_name"] = target_disp_name
                        p["bio"] = target_bio
                        p["website"] = target_website
                    updated_profiles.append(p)
                save_profiles(updated_profiles)
                st.success("Changes saved!")
                import time
                time.sleep(1)
                st.rerun()
                
        if c_del.button("Delete Profile", type="primary", use_container_width=True):
            prof_to_delete = next((p for p in profiles_data if p["id"] == prof_id), None)
            if prof_to_delete and prof_to_delete.get("user_data_dir"):
                import shutil
                import os
                udd = prof_to_delete["user_data_dir"]
                if os.path.exists(udd):
                    shutil.rmtree(udd, ignore_errors=True)
            updated_profiles = [p for p in profiles_data if p["id"] != prof_id]
            save_profiles(updated_profiles)
            st.success("Profile deleted!")
            import time
            time.sleep(1)
            st.rerun()

        st.caption("*Note: Newly created accounts are automatically saved in `profiles.json`. 'Save Changes' is only required when manually editing fields above.*")
            
    # Setup Dialog
    @st.dialog("Initial Account Setup")
    def setup_profile_modal(prof_id):
        prof = next((p for p in profiles_data if p["id"] == prof_id), None)
        st.write("Open this account's persistent browser session to review or manually manage its state on X.")
        has_token = bool(prof.get("auth_token"))
        if has_token:
            st.success(":material/check_circle: **Session Status:** Authenticated (Saved `auth_token` detected).")
        else:
            st.info(":material/info: **Session Status:** Setup Required. Please log in manually inside the browser.")
            
        if st.button(f":material/open_in_new: Open Browser Session for {prof_id}", use_container_width=True):
            with st.spinner("Opening browser session on display :0..."):
                udd = prof.get("user_data_dir", "")
                if prof.get("auth_token"):
                    try:
                        inject_auth_token_cookie(udd, prof["auth_token"])
                    except Exception: pass
                success, message = setup_persistent_session(udd, "https://x.com")
                if success:
                    tok = extract_auth_token_from_cookies(udd)
                    if tok:
                        prof["auth_token"] = tok
                        prof["auth_token_added"] = True
                        save_profiles(profiles_data)
                    st.success("Browser closed. Session state saved!")
                else: st.error(message)

    c_hdr1, c_hdr2, c_hdr3 = st.columns([0.55, 0.22, 0.23])
    c_hdr1.subheader("Profile Database")
    if c_hdr2.button(":material/person_add: Add New Profile", use_container_width=True):
        add_profile_modal()
    if c_hdr3.button(":material/smart_toy: Auto-Create (HeroSMS)", use_container_width=True):
        st.session_state.current_page = "Account Creator"
        st.rerun()
        
    if profiles_data:
        _ma_f1, _ma_f2, _ma_f3 = st.columns([0.55, 0.25, 0.20])
        _ma_search = _ma_f1.text_input("Search profiles", placeholder="Filter by profile ID or username...", label_visibility="collapsed", key="ma_profile_search").strip().lower()
        _filtered_profiles = [
            p for p in profiles_data
            if not _ma_search or _ma_search in p.get("id", "").lower() or _ma_search in p.get("username", "").lower()
        ]
        _ma_page_size = _ma_f2.selectbox("Per page", [15, 30, 60], index=0, label_visibility="collapsed", key="ma_page_size")
        _ma_total_pages = max(1, (len(_filtered_profiles) + _ma_page_size - 1) // _ma_page_size)
        _ma_page = _ma_f3.number_input(f"Page (1-{_ma_total_pages})", min_value=1, max_value=_ma_total_pages, value=1, step=1, label_visibility="collapsed", key="ma_page_num")
        _ma_start = (_ma_page - 1) * _ma_page_size
        _paged_profiles = _filtered_profiles[_ma_start:_ma_start + _ma_page_size]
        st.caption(f"Showing {len(_paged_profiles)} of {len(_filtered_profiles)} profiles (Page {_ma_page}/{_ma_total_pages})")

        # Build Table
        col_t1, col_t2, col_t3, col_t4, col_t5 = st.columns([1.5, 1, 1.5, 1, 2])
        col_t1.caption("PROFILE")
        col_t2.caption("STATUS")
        col_t3.caption("COMMUNITIES")
        col_t4.caption("SESSION")
        col_t5.caption("ACTIONS")
        st.write("")
        
        for p in _paged_profiles:
            p_id = p["id"]
            c1, c2, c3, c4, c5 = st.columns([1.5, 1, 1.5, 1, 2])
            
            c1.write(f"**{p_id}**")
            
            status = p.get("status", "Active")
            color = "#10b981" if status == "Active" else "#94a3b8"
            c2.markdown(f"<span style='color:{color};font-weight:600;'>{status}</span>", unsafe_allow_html=True)
            
            comms = communities_cache.get(p_id, {})
            with c3:
                if comms:
                    with st.popover(f"{len(comms)} communities"):
                        st.caption(f"Joined Communities for **{p_id}**:")
                        for c_name, c_info in comms.items():
                            st.markdown(f"- **{c_name}** (`{c_info.get('url', '')}`)")
                else:
                    st.write("0 communities")
            
            session_status = "Valid"
            if "cf_check_results" in st.session_state:
                res = next((r for r in st.session_state.cf_check_results if r[0] == p_id), None)
                if res and res[1] != "OK": session_status = "Attention"
            elif "sync_auth_failed" in st.session_state and p_id in st.session_state.sync_auth_failed:
                session_status = "Failed"
                
            has_auth = bool(p.get("auth_token") or p.get("auth_token_added"))
            c4.write(f"{session_status} (Auth)" if has_auth else session_status)
            
            # Action buttons
            a1, a2 = c5.columns(2)
            if a1.button(":material/edit: Edit", key=f"edit_{p_id}", use_container_width=True):
                edit_profile_modal(p_id)
            if a2.button(":material/verified_user: Setup", key=f"setup_{p_id}", use_container_width=True):
                setup_profile_modal(p_id)
    else:
        st.info("No profiles found. Add a new profile to get started.")

    st.divider()
    
    # Community Management
    st.subheader(":material/group: Community Management")
    st.write("Manage community memberships: Select accounts and choose communities to join in bulk, or browse missing accounts per community.")
    
    all_communities = {}
    try:
        if communities_cache:
            for acc_id, comms in communities_cache.items():
                for c_name, c_info in comms.items():
                    c_url = c_info.get("url")
                    if not c_url or "/suggested" in c_url or c_name == "Show more":
                        continue
                    if c_url not in all_communities:
                        all_communities[c_url] = {"name": c_name, "url": c_url, "members": []}
                    if acc_id not in all_communities[c_url]["members"]:
                        all_communities[c_url]["members"].append(acc_id)
    except Exception: pass

    active_profiles = [p for p in profiles_data if p.get("status") != "Disabled"]
    active_profile_ids = [p["id"] for p in active_profiles]
    
    _comm_tabs = [
        ":material/person_add: Select Accounts -> Choose Communities",
        ":material/filter_alt: Select Community -> Find Missing Accounts"
    ]
    _comm_active_tab = st.segmented_control("Community Management Mode", _comm_tabs, default=_comm_tabs[0], label_visibility="collapsed", key="comm_mgmt_active_tab") or _comm_tabs[0]
    
    if _comm_active_tab == _comm_tabs[0]:
        st.write("Select one or more accounts and pick which communities they should join.")
        
        c_acc1, c_acc2 = st.columns([3, 1])
        with c_acc1:
            selected_acc_ids = st.multiselect(
                "Target Account(s)",
                options=active_profile_ids,
                default=active_profile_ids,
                help="Choose which accounts will execute the join action."
            )
        with c_acc2:
            st.write("")
            st.write("")
            if st.button("Select All Accounts", key="btn_sel_all_acc_tab1", use_container_width=True):
                selected_acc_ids = active_profile_ids
                
        st.markdown("**Choose Communities to Join:**")
        
        # 1. From known cached communities
        comm_options = {c_url: f"{info['name']} ({c_url})" for c_url, info in all_communities.items()}
        selected_cached_comms = st.multiselect(
            "Select from Known Communities",
            options=list(comm_options.keys()),
            format_func=lambda u: comm_options.get(u, u),
            help="Choose from existing communities cached across accounts."
        )
        
        # 2. Or paste custom community URLs
        custom_comms_input = st.text_area(
            "Or Paste Custom Community URLs (one per line)",
            placeholder="https://x.com/i/communities/1855279306299085191\n/i/communities/1806977501140570599",
            help="Paste any additional X.com community URLs, paths, or IDs."
        )
        
        parsed_custom_comms = []
        if custom_comms_input.strip():
            for line in custom_comms_input.strip().splitlines():
                norm = normalize_comm_url(line)
                if norm and norm not in selected_cached_comms and norm not in parsed_custom_comms:
                    parsed_custom_comms.append(norm)
                    
        target_comm_urls = list(dict.fromkeys(selected_cached_comms + parsed_custom_comms))
        
        if selected_acc_ids and target_comm_urls:
            st.divider()
            st.subheader("Join Plan Preview")
            
            join_tasks = []
            for acc_id in selected_acc_ids:
                acc_comms = communities_cache.get(acc_id, {})
                if isinstance(acc_comms, dict):
                    comm_items = acc_comms.values()
                elif isinstance(acc_comms, list):
                    comm_items = acc_comms
                else:
                    comm_items = []
                joined_urls = {c.get("url") for c in comm_items if isinstance(c, dict)}
                
                for c_url in target_comm_urls:
                    c_name = all_communities.get(c_url, {}).get("name", c_url)
                    already = c_url in joined_urls
                    join_tasks.append({
                        "Account": acc_id,
                        "Community": c_name,
                        "URL": c_url,
                        "Status": "Already Member (Skip)" if already else "Ready to Join"
                    })
                    
            import pandas as pd
            tasks_df = pd.DataFrame(join_tasks)
            pending_count = len(tasks_df[tasks_df["Status"] == "Ready to Join"])
            skip_count = len(tasks_df[tasks_df["Status"] != "Ready to Join"])
            
            m_col1, m_col2, m_col3 = st.columns(3)
            m_col1.metric("Selected Accounts", len(selected_acc_ids))
            m_col2.metric("Pending Joins", pending_count)
            m_col3.metric("Already Member (Will Skip)", skip_count)
            
            with st.expander("Inspect Detailed Join Matrix", expanded=(pending_count <= 8)):
                st.dataframe(tasks_df, hide_index=True, use_container_width=True)
                
            skip_existing = st.checkbox("Automatically skip accounts that are already members", value=True)
            
            if st.button(":material/group_add: Start Joining Communities (3 Bots)", type="primary", use_container_width=True):
                tasks_to_run = tasks_df[tasks_df["Status"] == "Ready to Join"] if skip_existing else tasks_df
                if len(tasks_to_run) == 0:
                    st.info("All selected accounts are already members of all selected communities! Nothing to do.")
                else:
                    import concurrent.futures
                    import threading
                    import queue

                    progress_bar = st.progress(0)
                    status_placeholder = st.empty()
                    results_log = []
                    
                    total = len(tasks_to_run)
                    progress_queue = queue.Queue()
                    file_lock = threading.Lock()
                    
                    # Group tasks by account so an account's profile is never opened by multiple bots concurrently
                    tasks_by_account = {}
                    for _, row in tasks_to_run.iterrows():
                        acc_id = row["Account"]
                        tasks_by_account.setdefault(acc_id, []).append({
                            "Community": row["Community"],
                            "URL": row["URL"]
                        })

                    def worker_join_account(account_id, comm_list):
                        acc = next((p for p in profiles_data if p["id"] == account_id), None)
                        if not acc:
                            for item in comm_list:
                                progress_queue.put({
                                    "type": "result",
                                    "account": account_id,
                                    "community": item["Community"],
                                    "url": item["URL"],
                                    "success": False,
                                    "message": "Account profile not found",
                                    "badge": "Error"
                                })
                            return

                        for i, item in enumerate(comm_list):
                            c_name = item["Community"]
                            c_url = item["URL"]
                            
                            progress_queue.put({
                                "type": "start",
                                "account": account_id,
                                "community": c_name
                            })
                            
                            try:
                                success, message = force_join_community(acc, c_url)
                            except Exception as ex:
                                success, message = False, str(ex)

                            if c_url in all_communities and all_communities[c_url].get("name"):
                                c_name = all_communities[c_url]["name"]
                            elif success and message and message not in ["Successfully joined!", "Already joined"]:
                                c_name = re.sub(r'\s+Community$', '', message.strip(), flags=re.IGNORECASE)

                            badge = "Success" if success else ("Skipped" if "already" in (message or "").lower() else "Error")
                            res_text = "Joined Successfully" if success else ("Already a Member" if badge == "Skipped" else f"Failed: {message}")

                            if success or badge == "Skipped":
                                with file_lock:
                                    try:
                                        cache_file = {}
                                        if os.path.exists("communities_cache.json"):
                                            try:
                                                with open("communities_cache.json", "r") as f:
                                                    cache_file = json.load(f)
                                            except Exception:
                                                cache_file = {}
                                        if account_id not in cache_file:
                                            cache_file[account_id] = {}
                                        cache_file[account_id][c_name] = {"url": c_url, "members": 0}
                                        with open("communities_cache.json", "w") as f:
                                            json.dump(cache_file, f, indent=4)
                                    except Exception:
                                        pass

                            progress_queue.put({
                                "type": "result",
                                "account": account_id,
                                "community": c_name,
                                "url": c_url,
                                "success": success,
                                "message": res_text,
                                "badge": badge
                            })

                            if i < len(comm_list) - 1:
                                time.sleep(random.uniform(3.0, 5.0))

                    completed = 0
                    active_bots = {}
                    
                    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as executor:
                        futures = [
                            executor.submit(worker_join_account, acc_id, comm_list)
                            for acc_id, comm_list in tasks_by_account.items()
                        ]
                        
                        while completed < total:
                            try:
                                msg = progress_queue.get(timeout=0.2)
                            except queue.Empty:
                                if all(f.done() for f in futures) and progress_queue.empty():
                                    break
                                continue

                            if msg.get("type") == "start":
                                active_bots[msg["account"]] = msg["community"]
                                bots_desc = " | ".join([f"{acc} -> {comm}" for acc, comm in active_bots.items()])
                                status_placeholder.markdown(f"**[{completed}/{total}]** **Active Workers (3 Concurrent):** {bots_desc}")
                            elif msg.get("type") == "result":
                                completed += 1
                                acc_id = msg["account"]
                                c_name = msg["community"]
                                c_url = msg["url"]
                                badge = msg["badge"]
                                res_text = msg["message"]
                                results_log.append((acc_id, c_name, res_text, badge))

                                if acc_id in active_bots:
                                    del active_bots[acc_id]

                                # Update in-memory cache and session state safely on main thread
                                if msg.get("success") or badge == "Skipped":
                                    if acc_id not in communities_cache:
                                        communities_cache[acc_id] = {}
                                    communities_cache[acc_id][c_name] = {"url": c_url, "members": 0}
                                    if "pool_selections" in st.session_state:
                                        if acc_id not in st.session_state.pool_selections:
                                            st.session_state.pool_selections[acc_id] = []
                                        if c_name not in st.session_state.pool_selections[acc_id]:
                                            st.session_state.pool_selections[acc_id].append(c_name)
                                        st.session_state[f"pool_{acc_id}"] = st.session_state.pool_selections[acc_id]

                                progress_bar.progress(min(1.0, completed / total))
                                bots_desc = " | ".join([f"{acc} -> {comm}" for acc, comm in active_bots.items()]) if active_bots else "Finalizing..."
                                status_placeholder.markdown(f"**[{completed}/{total}]** **Active Workers (3 Concurrent):** {bots_desc}")

                    status_placeholder.empty()
                    progress_bar.progress(1.0)
                    st.success(f"Bulk Community Join Finished! Processed {completed} join tasks with 3 concurrent bots.")
                    
                    res_df = pd.DataFrame([{"Account": r[0], "Community": r[1], "Result": r[2]} for r in results_log])
                    st.dataframe(res_df, hide_index=True, use_container_width=True)
                    
                    time.sleep(2)
                    st.rerun()
        elif not selected_acc_ids:
            st.info("Select at least one account to proceed.")
        elif not target_comm_urls:
            st.info("Select or paste at least one community URL to proceed.")

    elif _comm_active_tab == _comm_tabs[1]:
        st.write("Select a single community from the catalog to see which active accounts are currently missing from it.")
        if all_communities:
            comm_options_tab2 = {c_url: f"{info['name']} ({c_url})" for c_url, info in all_communities.items()}
            selected_comm_url = st.selectbox("Select Community", options=[""] + list(comm_options_tab2.keys()), format_func=lambda x: comm_options_tab2[x] if x else "Choose a community...", key="tab2_comm_select")
            
            if selected_comm_url:
                members = all_communities[selected_comm_url]["members"]
                missing_accounts = [p for p in profiles_data if p["id"] not in members and p.get("status") != "Disabled"]
                
                st.write(f"**Community Name:** {all_communities[selected_comm_url]['name']}")
                st.write(f"**Accounts Already Joined:** {len(members)} | **Accounts Missing:** {len(missing_accounts)}")
                
                if missing_accounts:
                    import pandas as pd
                    c_data = [{"Select": False, "Account": p["id"], "Membership Status": "Missing"} for p in missing_accounts]
                    c_df = pd.DataFrame(c_data)
                    
                    c_sel_df = st.data_editor(
                        c_df,
                        column_config={"Select": st.column_config.CheckboxColumn("Select", default=False)},
                        disabled=["Account", "Membership Status"],
                        hide_index=True,
                        use_container_width=True,
                        key=f"join_comm_{selected_comm_url}"
                    )
                    
                    selected_for_join = c_sel_df[c_sel_df["Select"] == True]["Account"].tolist()
                    
                    if st.button(":material/group_add: Join Selected Accounts to Community (3 Bots)", type="primary", key=f"btn_join_tab2_{selected_comm_url}", use_container_width=True):
                        if not selected_for_join:
                            st.warning("No accounts selected.")
                        else:
                            import concurrent.futures
                            import threading
                            import queue

                            progress_bar = st.progress(0)
                            status_placeholder = st.empty()
                            results_log = []
                            total = len(selected_for_join)
                            progress_queue = queue.Queue()
                            file_lock = threading.Lock()
                            c_title_default = all_communities.get(selected_comm_url, {}).get("name", selected_comm_url)

                            def worker_join_single(missing_id, comm_url, default_title):
                                acc = next((p for p in profiles_data if p["id"] == missing_id), None)
                                if not acc:
                                    progress_queue.put({
                                        "type": "result",
                                        "account": missing_id,
                                        "community": default_title,
                                        "url": comm_url,
                                        "success": False,
                                        "message": "Account profile not found",
                                        "badge": "Error"
                                    })
                                    return

                                progress_queue.put({
                                    "type": "start",
                                    "account": missing_id,
                                    "community": default_title
                                })

                                try:
                                    success, message = force_join_community(acc, comm_url)
                                except Exception as ex:
                                    success, message = False, str(ex)

                                c_title = default_title
                                if comm_url in all_communities and all_communities[comm_url].get("name"):
                                    c_title = all_communities[comm_url]["name"]
                                elif success and message and message not in ["Successfully joined!", "Already joined"]:
                                    c_title = re.sub(r'\s+Community$', '', message.strip(), flags=re.IGNORECASE)

                                badge = "Success" if success else ("Skipped" if "already" in (message or "").lower() else "Error")
                                res_text = "Joined Successfully" if success else ("Already a Member" if badge == "Skipped" else f"Failed: {message}")

                                if success or badge == "Skipped":
                                    with file_lock:
                                        try:
                                            cache = {}
                                            if os.path.exists("communities_cache.json"):
                                                try:
                                                    with open("communities_cache.json", "r") as f:
                                                        cache = json.load(f)
                                                except Exception:
                                                    cache = {}
                                            if missing_id not in cache: cache[missing_id] = {}
                                            cache[missing_id][c_title] = {"url": comm_url, "members": 0}
                                            with open("communities_cache.json", "w") as f:
                                                json.dump(cache, f, indent=4)
                                        except Exception:
                                            pass

                                progress_queue.put({
                                    "type": "result",
                                    "account": missing_id,
                                    "community": c_title,
                                    "url": comm_url,
                                    "success": success,
                                    "message": res_text,
                                    "badge": badge
                                })

                            completed = 0
                            active_bots = {}

                            with concurrent.futures.ThreadPoolExecutor(max_workers=3) as executor:
                                futures = [
                                    executor.submit(worker_join_single, m_id, selected_comm_url, c_title_default)
                                    for m_id in selected_for_join
                                ]

                                while completed < total:
                                    try:
                                        msg = progress_queue.get(timeout=0.2)
                                    except queue.Empty:
                                        if all(f.done() for f in futures) and progress_queue.empty():
                                            break
                                        continue

                                    if msg.get("type") == "start":
                                        active_bots[msg["account"]] = msg["community"]
                                        bots_desc = " | ".join([f"{acc}" for acc in active_bots.keys()])
                                        status_placeholder.markdown(f"**[{completed}/{total}]** **Active Workers (3 Concurrent):** Joining with accounts: {bots_desc}...")
                                    elif msg.get("type") == "result":
                                        completed += 1
                                        acc_id = msg["account"]
                                        c_name = msg["community"]
                                        c_url = msg["url"]
                                        badge = msg["badge"]
                                        res_text = msg["message"]
                                        results_log.append((acc_id, c_name, res_text, badge))

                                        if acc_id in active_bots:
                                            del active_bots[acc_id]

                                        if msg.get("success") or badge == "Skipped":
                                            if acc_id not in communities_cache:
                                                communities_cache[acc_id] = {}
                                            communities_cache[acc_id][c_name] = {"url": c_url, "members": 0}
                                            if "pool_selections" in st.session_state:
                                                if acc_id not in st.session_state.pool_selections:
                                                    st.session_state.pool_selections[acc_id] = []
                                                if c_name not in st.session_state.pool_selections[acc_id]:
                                                    st.session_state.pool_selections[acc_id].append(c_name)
                                                st.session_state[f"pool_{acc_id}"] = st.session_state.pool_selections[acc_id]

                                        progress_bar.progress(min(1.0, completed / total))
                                        bots_desc = " | ".join([f"{acc}" for acc in active_bots.keys()]) if active_bots else "Finalizing..."
                                        status_placeholder.markdown(f"**[{completed}/{total}]** **Active Workers (3 Concurrent):** Joining with accounts: {bots_desc}...")

                            status_placeholder.empty()
                            progress_bar.progress(1.0)
                            st.success(f"Bulk join operation completed for {completed} accounts using 3 concurrent bots!")
                            res_df = pd.DataFrame([{"Account": r[0], "Community": r[1], "Result": r[2]} for r in results_log])
                            st.dataframe(res_df, hide_index=True, use_container_width=True)
                            time.sleep(2)
                            st.rerun()
                else:
                    st.info("All eligible active accounts are already members of this community.")
        else:
            st.info("No communities cached yet. Please sync accounts first.")

    st.divider()
    
    # Cloudflare Security Monitor
    st.subheader(":material/security: Security Verification Monitor")
    st.write("Run a bulk check to determine whether accounts are currently showing a security verification screen.")
    
    if profiles_data:
        if st.button("Run Bulk Security Check", use_container_width=True):
            with st.spinner("Checking all accounts... (Running 3 concurrent bots)"):
                def process_cf_chunk(chunk):
                    results = []
                    for profile_id, prof in chunk:
                        status = check_cloudflare_status(prof)
                        results.append((profile_id, status))
                    return results

                items = [(p["id"], p) for p in profiles_data if p.get("status") != "Disabled"]
                chunk_size = 10
                chunks = [items[i:i + chunk_size] for i in range(0, len(items), chunk_size)]
                
                all_results = []
                import concurrent.futures
                with concurrent.futures.ThreadPoolExecutor(max_workers=3) as executor:
                    for chunk_res in executor.map(process_cf_chunk, chunks):
                        all_results.extend(chunk_res)
                        
                st.session_state.cf_check_results = all_results
                st.rerun()

        if "cf_check_results" in st.session_state:
            st.write("**Security Check Results**")
            
            res_data = []
            for p_id, status in st.session_state.cf_check_results:
                badge = "Clear" if status == "OK" else "Verification Detected"
                res_data.append({"Account": p_id, "Security Status": badge, "Details": status})
                
            import pandas as pd
            st.dataframe(pd.DataFrame(res_data), hide_index=True, use_container_width=True)
            
            blocked = [r for r in res_data if r["Security Status"] == "Verification Detected"]
            if blocked:
                st.info(f"Total Blocked Accounts: {len(blocked)}. Use the 'Setup' button in the Profile Database to manually solve the challenge.")
            
    st.divider()
    

    st.divider()
    
    # Suspension Monitor
    st.subheader(":material/gavel: Suspension Monitor")
    st.write("Run a bulk 3-bot check to determine whether accounts have been suspended or restricted by Twitter / X.")
    
    if profiles_data:
        col_run1, col_run2 = st.columns([0.7, 0.3])
        run_susp_check = col_run1.button(
            ":material/manage_search: Run Bulk Suspension Check",
            type="primary",
            use_container_width=True,
            key="btn_run_bulk_suspension"
        )
        if "suspension_check_results" in st.session_state and col_run2.button(":material/clear_all: Clear Results", use_container_width=True, key="btn_clear_susp_results"):
            del st.session_state["suspension_check_results"]
            if "last_suspension_cleanup" in st.session_state:
                del st.session_state["last_suspension_cleanup"]
            st.rerun()

        if run_susp_check:
            with st.spinner("Checking all accounts... (Running 3 concurrent bots)"):
                def process_suspension_chunk(chunk):
                    results = []
                    for profile_id, prof in chunk:
                        status = check_suspension_status(prof)
                        results.append((profile_id, status))
                    return results

                items = [(p["id"], p) for p in profiles_data if p.get("status") != "Disabled"]
                chunk_size = 10
                chunks = [items[i:i + chunk_size] for i in range(0, len(items), chunk_size)]
                
                all_results = []
                import concurrent.futures
                with concurrent.futures.ThreadPoolExecutor(max_workers=3) as executor:
                    for chunk_res in executor.map(process_suspension_chunk, chunks):
                        all_results.extend(chunk_res)

                st.session_state.suspension_check_results = all_results
                st.rerun()

        # Display Cleanup Notification if just cleaned
        if "last_suspension_cleanup" in st.session_state:
            c_res = st.session_state.last_suspension_cleanup
            st.success(
                f":material/check_circle: **Cleaned up {c_res['count']} suspended profile(s)!** "
                f"Archived to `suspended_profiles_archive.json` and reclaimed **{c_res['freed_mb']:.1f} MB** disk space."
            )

        if "suspension_check_results" in st.session_state:
            st.write("**Suspension Check Results**")
            
            res_data = []
            for p_id, status in st.session_state.suspension_check_results:
                badge = status
                res_data.append({"Account": p_id, "Status": badge, "Details": status})
                
            import pandas as pd
            st.dataframe(pd.DataFrame(res_data), hide_index=True, use_container_width=True)
            
            suspended = [r for r in res_data if r["Status"] == "Suspended/Restricted"]
            
            if suspended:
                st.error(f"Total Suspended/Restricted Accounts Detected: **{len(suspended)}**.")
                
                st.subheader(":material/delete_forever: Delete Suspended Accounts")
                st.write("Safely archive and delete all detected suspended accounts from `profiles.json`.")
                
                col_del_all, col_del_purge = st.columns([0.6, 0.4])
                purge_cb = col_del_purge.checkbox(
                    "Purge user_data browser folder from disk (reclaims storage)",
                    value=True,
                    help="Deletes the local Chromium profile directory in user_data/ to reclaim gigabytes of disk cache.",
                    key="cb_manual_purge_udd"
                )
                
                if col_del_all.button(
                    f":material/delete_sweep: Delete All Profiles of Listed Suspended Accounts ({len(suspended)})",
                    type="primary",
                    use_container_width=True,
                    key="btn_delete_all_flagged_suspended"
                ):
                    susp_ids = [r["Account"] for r in suspended]
                    clean_res = delete_and_archive_suspended_profiles(susp_ids, purge_user_data=purge_cb)
                    st.session_state.last_suspension_cleanup = clean_res
                    st.session_state.suspension_check_results = [
                        (p_id, "Archived & Deleted" if p_id in susp_ids else st)
                        for p_id, st in st.session_state.suspension_check_results
                    ]
                    st.rerun()

                with st.expander(":material/tune: Selective Deletion (Pick specific profiles to delete)"):
                    sel_to_del = st.multiselect(
                        "Choose suspended profiles to delete",
                        options=[r["Account"] for r in suspended],
                        default=[r["Account"] for r in suspended],
                        key="ms_selective_del_susp"
                    )
                    if st.button(":material/delete: Delete Selected Profiles", disabled=len(sel_to_del) == 0, key="btn_del_sel_susp"):
                        clean_res = delete_and_archive_suspended_profiles(sel_to_del, purge_user_data=purge_cb)
                        st.session_state.last_suspension_cleanup = clean_res
                        st.session_state.suspension_check_results = [
                            (p_id, "Archived & Deleted" if p_id in sel_to_del else st)
                            for p_id, st in st.session_state.suspension_check_results
                        ]
                        st.rerun()

        # Archive Viewer Expander
        with st.expander(":material/archive: View Suspended Profiles Archive (`suspended_profiles_archive.json`)"):
            if os.path.exists("suspended_profiles_archive.json"):
                try:
                    with open("suspended_profiles_archive.json", "r") as af:
                        arch_data = json.load(af)
                    if arch_data:
                        import pandas as pd
                        arch_rows = []
                        for ap in arch_data:
                            arch_rows.append({
                                "Account ID": ap.get("id"),
                                "Handle": f"@{ap.get('username')}" if ap.get("username") else "",
                                "Archived At": ap.get("archived_at", "Historical"),
                                "Reason": ap.get("archive_reason", "Suspended"),
                                "Phone": ap.get("phone", ""),
                                "Email": ap.get("email", "")
                            })
                        st.dataframe(pd.DataFrame(arch_rows), hide_index=True, use_container_width=True)
                    else:
                        st.caption("No archived profiles found.")
                except Exception as ae:
                    st.caption(f"Error reading archive: {ae}")
            else:
                st.caption("Archive file does not exist yet.")
    
    # Account Activity
    st.subheader(":material/history: Account Activity")
    try:
        if os.path.exists("history_log.json"):
            with open("history_log.json", "r") as f:
                history = json.load(f)
                if history:
                    import pandas as pd
                    st.dataframe(pd.DataFrame(history[-20:]), hide_index=True, use_container_width=True)
                else:
                    st.write("No historical activity recorded yet.")
        else:
            st.write("No historical activity recorded yet.")
    except:
        st.write("No historical activity recorded yet.")
        

if page == "Auto-Responder":
    st.header(":material/chat: Automated Message Responder")
    st.write("Automatically reply to messages in your **Priority** and **Other (Hidden)** message tabs on X for **Amy profiles only**.")
    
    if not profiles_data:
        st.info("Configure a user record target inside the 'Manage Accounts' tab first.")
    else:
        saved_cfg = {}
        if os.path.exists("auto_responder_config.json"):
            try:
                with open("auto_responder_config.json", "r") as _f:
                    saved_cfg = json.load(_f)
            except: pass

        import female_profile_vault
        amy_profiles = [p for p in profiles_data if female_profile_vault.is_amy_profile(p)]
        run_all = st.checkbox("Run for ALL Amy Profiles", value=saved_cfg.get("run_all", True), help="Runs auto-responder across all accounts with the name 'Amy'.")
        
        profile_options = {p["id"]: p for p in (amy_profiles if amy_profiles else profiles_data)}
        if not run_all:
            saved_prof = saved_cfg.get("selected_profile")
            default_idx = list(profile_options.keys()).index(saved_prof) if saved_prof in profile_options else 0
            selected_responder_id = st.selectbox("Select Amy Profile for Auto-Responder", options=list(profile_options.keys()), index=default_idx, key="responder_profile_select")
        else:
            selected_responder_id = None
        
        chat_password = st.text_input("Chat Unlock Password", value=saved_cfg.get("unlock_password", "2004"), type="password", help="The password to unlock your chats when opening X messages for the first time.")

        st.subheader(":material/smart_toy: AI Dynamic Responder (Ollama)")
        use_ollama = st.checkbox(
            "Enable Ollama Dynamic AI Responses", 
            value=saved_cfg.get("use_ollama", True),
            help="When enabled, local AI on the server reads what the user said in DMs and sends an intelligent, personalized, flirty reply."
        )

        col_promo1, col_promo2 = st.columns([0.65, 0.35])
        with col_promo1:
            promo_link = st.text_input(
                "Primary / Fallback Promotional Link",
                value=saved_cfg.get("promo_link", DEFAULT_PROMO_LINKS[0]),
                help="Primary link used if the pool is empty or as a fallback."
            )
        with col_promo2:
            model_options = ["llama3.2:3b", "qwen2.5:3b"]
            saved_model = saved_cfg.get("ollama_model", "llama3.2:3b")
            model_idx = model_options.index(saved_model) if saved_model in model_options else 0
            ollama_model = st.selectbox(
                "AI Model",
                options=model_options,
                index=model_idx,
                help="Local model running on your server."
            )

        default_links_text = "\n".join(saved_cfg.get("promo_links", DEFAULT_PROMO_LINKS))
        promo_links_input = st.text_area(
            "Promotional Links Pool (Reshuffled Across Chats)",
            value=default_links_text,
            height=160,
            help="Enter one URL per line. Each DM conversation sent will receive a different reshuffled link from this pool."
        )
        active_promo_links = [l.strip() for l in promo_links_input.splitlines() if l.strip()]
        if not active_promo_links:
            active_promo_links = list(DEFAULT_PROMO_LINKS)

        with st.expander("Customize AI Persona / System Prompt (Optional)", expanded=False):
            system_prompt_input = st.text_area(
                "Persona Prompt (Use {link} where promotional link will be injected)",
                value=saved_cfg.get("system_prompt", ""),
                height=120,
                placeholder="Leave blank to use default Judy flirty creator persona."
            )

        universal_message = st.text_area(
            "Fallback Universal Reply Message", 
            value=saved_cfg.get("universal_msg", "Hey❤️\nTryna send u something but this app won't let me \nthere's something i really wanna show u, but i can't post it here...\nsooo i put it on my free chat instead \ncome join me there and tell me what u think. Don’t keep mama waiting now😊\nhttps://yourlink.com"), 
            height=90,
            help="Sent if Ollama is disabled, offline, or returns empty. Links in this message are automatically formatted with the reshuffled link."
        )
        
        col_chk1, col_chk2 = st.columns(2)
        with col_chk1:
            process_priority = st.checkbox("Check 'Priority' tab", value=saved_cfg.get("check_priority", True))
        with col_chk2:
            process_hidden = st.checkbox("Check 'Other' (Hidden) tab", value=saved_cfg.get("check_hidden", True))
            
        skip_older_than_hours = st.number_input("Skip messages older than (hours)", min_value=0.0, value=float(saved_cfg.get("skip_older_than_hours", 21.0)), step=0.5, help="Messages older than this will be skipped automatically. Set to 0 to process all.")
        
        if st.button("Start Auto-Responder Sequence (Foreground)", type="primary", use_container_width=True):
            if not process_priority and not process_hidden:
                st.warning("Please select at least one tab to check (Priority or Other).")
            else:
                import female_profile_vault
                raw_to_run = profiles_data if run_all else [profile_options[selected_responder_id]]
                profiles_to_run = [p for p in raw_to_run if female_profile_vault.is_amy_profile(p)]
                
                if not profiles_to_run:
                    st.error("No active profiles with the name 'Amy' (e.g. '@amy_*' or Display Name 'Amy') were found. Auto-responder is restricted to Amy accounts.")
                else:
                    with st.spinner(f"Running auto-responder for {len(profiles_to_run)} Amy profile(s)... This will open a browser session."):
                        for prof in profiles_to_run:
                            st.write(f"Processing profile: {prof['id']}...")
                            process_auto_responder(
                                profile=prof, 
                                universal_msg=universal_message, 
                                check_priority=process_priority, 
                                check_hidden=process_hidden,
                                unlock_password=chat_password,
                                skip_older_than_hours=skip_older_than_hours,
                                use_ollama=use_ollama,
                                ollama_model=ollama_model,
                                promo_links=active_promo_links,
                                promo_link=promo_link,
                                system_prompt=system_prompt_input
                            )
                        st.success("Auto-responder sequence complete.")
        
        st.divider()
        st.subheader("Background Scheduling")
        st.write("Schedule the auto-responder to check automatically in the background using the background worker.")
        
        col_sch1, col_sch2 = st.columns(2)
        with col_sch1:
            check_interval = st.number_input("Check Interval (minutes)", min_value=1, value=saved_cfg.get("interval_minutes", 25))
        with col_sch2:
            max_checks = st.number_input("Max Checks (0 = Infinite)", min_value=0, value=saved_cfg.get("max_checks", 0))
            
        if st.button("Schedule in Background", type="secondary", use_container_width=True):
            if not process_priority and not process_hidden:
                st.warning("Please select at least one tab to check (Priority or Other).")
            else:
                config = {
                    "interval_minutes": check_interval,
                    "max_checks": max_checks,
                    "run_all": run_all,
                    "selected_profile": selected_responder_id if not run_all else None,
                    "universal_msg": universal_message,
                    "use_ollama": use_ollama,
                    "ollama_model": ollama_model,
                    "promo_links": active_promo_links,
                    "promo_link": promo_link,
                    "system_prompt": system_prompt_input,
                    "check_priority": process_priority,
                    "check_hidden": process_hidden,
                    "unlock_password": chat_password,
                    "skip_older_than_hours": skip_older_than_hours,
                    "checks_completed": saved_cfg.get("checks_completed", 0),
                    "last_checked_iso": saved_cfg.get("last_checked_iso"),
                    "is_active": True
                }
                with open("auto_responder_config.json", "w") as f:
                    json.dump(config, f, indent=4)
                st.success(f"Background Auto-Responder Scheduled. (Interval: {check_interval}m)")
                st.info("Make sure `./start_worker.sh` is running.")
                time.sleep(2)
                st.rerun()

        if os.path.exists("auto_responder_config.json"):
            try:
                with open("auto_responder_config.json", "r") as f:
                    cfg = json.load(f)
                if cfg.get("is_active"):
                    st.success(f"Currently active in background! Checked {cfg.get('checks_completed', 0)} times.")
                    if st.button(":material/stop: Stop Background Auto-Responder", type="primary"):
                        cfg["is_active"] = False
                        with open("auto_responder_config.json", "w") as f:
                            json.dump(cfg, f, indent=4)
                        st.toast("Background Auto-Responder stopped.")
                        time.sleep(0.5)
                        st.rerun()
                else:
                    st.info("Auto-Responder is currently inactive in the background.")
            except:
                pass
if page == "Promo Media":
    st.header("Promo Automation & Media Manager")
    st.write("Upload, manage, and assign promo media (videos/images) and texts.")
    
    promo_vault_dir = "promo_vault_media"
    os.makedirs(promo_vault_dir, exist_ok=True)
    
    st.subheader("1. Upload Promo Media")
    vault_promo_uploaded = st.file_uploader("Upload Promo Media to Vault", type=["mp4", "mov", "jpg", "jpeg", "png", "gif"], accept_multiple_files=True, key="promo_tab_uploader")
    
    col_save_promo, col_clear_promo = st.columns(2)
    with col_save_promo:
        if st.button("Save Media to Promo Vault", use_container_width=True):
            if vault_promo_uploaded:
                saved_count = 0
                for vid_file in vault_promo_uploaded:
                    safe_name = "".join(c for c in vid_file.name if c.isalnum() or c in "._-")
                    file_path = os.path.join(promo_vault_dir, safe_name)
                    with open(file_path, "wb") as f:
                        f.write(vid_file.getbuffer())
                    saved_count += 1
                st.success(f"Saved {saved_count} files to promo vault!")
                import time
                time.sleep(1)
                st.rerun()
            else:
                st.warning("No media selected.")
                
    with col_clear_promo:
        if st.button("Clear Promo Media", use_container_width=True):
            import shutil
            if os.path.exists(promo_vault_dir):
                shutil.rmtree(promo_vault_dir)
            os.makedirs(promo_vault_dir, exist_ok=True)
            st.success("Promo Media cleared!")
            import time
            time.sleep(1)
            st.rerun()
            
    st.divider()
    
    st.subheader("2. Promo Text & Comments (JSON)")
    st.write("Paste a JSON array containing your messages and comments.")
    
    current_promo_json = "[]"
    if os.path.exists("promo_vault_drafts.json"):
        try:
            with open("promo_vault_drafts.json", "r") as f:
                current_promo_json = f.read()
        except: pass
    
    promo_json_input = st.text_area("Promo JSON", value=current_promo_json, height=200, key="promo_tab_json_input")
    if st.button("Save Promo JSON", use_container_width=True):
        try:
            import json
            parsed_json = json.loads(promo_json_input)
            if isinstance(parsed_json, list):
                with open("promo_vault_drafts.json", "w") as f:
                    json.dump(parsed_json, f, indent=4)
                st.success(f"Saved {len(parsed_json)} promo texts to vault!")
            else:
                st.error("JSON must be a list of objects `[{...}, {...}]`.")
        except Exception as e:
            st.error(f"Invalid JSON format: {e}")
            
    st.divider()
    
    st.subheader("3. Existing Promo Media")
    existing_promos = os.listdir(promo_vault_dir) if os.path.exists(promo_vault_dir) else []
    if not existing_promos:
        st.info("No promo media found in the vault.")
    else:
        for vid_name in existing_promos:
            col1, col2 = st.columns([0.8, 0.2])
            with col1:
                try:
                    ext = os.path.splitext(vid_name)[1].lower()
                    if ext in [".mp4", ".mov"]:
                        st.video(os.path.join(promo_vault_dir, vid_name))
                    elif ext in [".jpg", ".jpeg", ".png", ".gif"]:
                        st.image(os.path.join(promo_vault_dir, vid_name))
                except Exception as e:
                    st.error(f"Could not load media {vid_name}: {e}")
                st.write(f"**{vid_name}**")
            with col2:
                if st.button("Delete", key=f"del_promo_tab4_{vid_name}"):
                    try:
                        import os
                        os.remove(os.path.join(promo_vault_dir, vid_name))
                        st.success(f"Deleted {vid_name}")
                        import time
                        time.sleep(1)
                        st.rerun()
                    except Exception as e:
                        st.error(f"Failed to delete {vid_name}: {e}")
            st.divider()

    st.subheader("4. Booster / Cross-Promo Captions (JSON)")
    st.write("These captions are used by secondary booster accounts to promote the lead account's post. Use `{link}` or `{url}` to place the link anywhere in your caption, or leave it out to have the link automatically appended.")
    
    current_booster_json = "[]"
    if os.path.exists("booster_vault_drafts.json"):
        try:
            with open("booster_vault_drafts.json", "r") as f:
                current_booster_json = f.read()
        except: pass
        
    booster_json_input = st.text_area("Booster Captions JSON", value=current_booster_json, height=200, key="promo_tab_booster_json_input")
    if st.button("Save Booster Captions JSON", use_container_width=True, key="btn_save_booster_tab"):
        try:
            import json
            parsed_b_json = json.loads(booster_json_input)
            if isinstance(parsed_b_json, list):
                with open("booster_vault_drafts.json", "w") as f:
                    json.dump(parsed_b_json, f, indent=4)
                st.success(f"Saved {len(parsed_b_json)} booster captions to vault!")
                import time
                time.sleep(1)
                st.rerun()
            else:
                st.error("JSON must be a list of strings or objects `[\"Caption 1\", \"Caption 2\"]`.")
        except Exception as e:
            st.error(f"Invalid JSON format: {e}")

    st.divider()
    st.subheader("5. Daily Organic Teasers (Pinned Post Funnel)")
    st.write("These teaser hooks are posted throughout the day without links by Funnel & Growth Automation to drive profile visits directly to your pinned post.")
    
    current_teaser_json = "[]"
    if os.path.exists("teaser_vault_drafts.json"):
        try:
            with open("teaser_vault_drafts.json", "r") as f:
                current_teaser_json = f.read()
        except: pass
        
    teaser_json_input = st.text_area("Teaser Captions JSON", value=current_teaser_json, height=220, key="promo_tab_teaser_json_input")
    if st.button("Save Teaser Captions JSON", use_container_width=True, key="btn_save_teaser_tab"):
        try:
            import json
            parsed_t_json = json.loads(teaser_json_input)
            if isinstance(parsed_t_json, list):
                with open("teaser_vault_drafts.json", "w") as f:
                    json.dump(parsed_t_json, f, indent=4)
                st.success(f"Saved {len(parsed_t_json)} teaser captions to vault!")
                import time
                time.sleep(1)
                st.rerun()
            else:
                st.error("JSON must be a list of objects `[{\"message\": \"...\"}]` or strings.")
        except Exception as e:
            st.error(f"Invalid JSON format: {e}")

    st.divider()
    st.subheader("6. Multi-Link Telegram Promo Vault (multilink_vault_drafts.json)")
    st.write("Dedicated high-converting Telegram chat hooks used by **Recurring Promo Vault Run (Multi-Link Auto-Poster)**. Designed to drive clicks directly to your Telegram chat and rotated bio links.")
    
    current_ml_vault_json = "[]"
    if os.path.exists("multilink_vault_drafts.json"):
        try:
            with open("multilink_vault_drafts.json", "r", encoding="utf-8") as f:
                current_ml_vault_json = f.read()
        except: pass
        
    if "promo_tab_ml_vault_input" in st.session_state and "amypuppies" in str(st.session_state["promo_tab_ml_vault_input"]):
        st.session_state["promo_tab_ml_vault_input"] = current_ml_vault_json
    ml_vault_json_input = st.text_area("Multi-Link Telegram Drafts JSON", value=current_ml_vault_json, height=250, key="promo_tab_ml_vault_input")
    if st.button("Save Multi-Link Telegram JSON", use_container_width=True, key="btn_save_ml_tab"):
        try:
            import json
            parsed_ml_json = json.loads(ml_vault_json_input)
            if isinstance(parsed_ml_json, list):
                with open("multilink_vault_drafts.json", "w", encoding="utf-8") as f:
                    json.dump(parsed_ml_json, f, indent=4, ensure_ascii=False)
                st.success(f"Saved {len(parsed_ml_json)} Telegram promo drafts to multilink_vault_drafts.json!")
                import time
                time.sleep(1)
                st.rerun()
            else:
                st.error("JSON must be a list of objects `[{\"message\": \"...\"}]`.")
        except Exception as e:
            st.error(f"Invalid JSON format: {e}")

if page == "Creator Leads":
    import leads_ui
    leads_ui.render_leads_dashboard()

if page == "Threads Engine":
    import threads_ui
    threads_ui.render_threads_dashboard()

if page == "Account Creator":
    import account_creator
    import account_login
    import account_creator_email
    import email_alias_manager
    from herosms_client import HeroSMSClient
    
    def render_batch_creator_ui(default_method="email_alias", key_prefix="batch_"):
        import batch_account_creator
        import multi_email_manager
        runner = batch_account_creator.BatchAccountRunner.get_instance()
        b_status = runner.get_status()
        is_running = b_status.get("is_running", False)
        
        col_bc1, col_bc2 = st.columns([0.55, 0.45])
        
        with col_bc1:
            st.subheader(":material/tune: Batch Execution Parameters")
            b_count = st.number_input(
                "Total Accounts to Create",
                min_value=1,
                max_value=None,
                value=int(b_status.get("target_count") or 10) if is_running else 10,
                step=1,
                help="Set as many accounts to create as desired. No limit.",
                disabled=is_running,
                key=f"{key_prefix}acc_count_input"
            )
            
            b_method_choice = st.radio(
                "Provisioning Engine",
                options=["Email Alias (Gmail Dot Trick / Plus)", "Multi-Master Alias File (.txt)", "HeroSMS (Automated Phone Rental)"],
                index=0 if default_method == "email_alias" else (1 if default_method == "multi_alias_file" else 2),
                horizontal=True,
                disabled=is_running,
                key=f"{key_prefix}method_radio"
            )
            if "Multi-Master" in b_method_choice:
                method_key = "multi_alias_file"
            elif "Email" in b_method_choice:
                method_key = "email_alias"
            else:
                method_key = "herosms"

            c_int1, c_int2 = st.columns(2)
            b_interval = c_int1.slider(
                "Base Interval (Minutes)",
                min_value=0,
                max_value=120,
                value=60,
                step=5,
                help="Base cooldown time between each account creation. Set to 0 for consecutive execution immediately one after the other.",
                disabled=is_running,
                key=f"{key_prefix}base_interval_slider"
            )
            b_jitter = c_int2.slider(
                "Random Human Jitter (± Minutes)",
                min_value=0,
                max_value=20,
                value=10 if b_interval > 0 else 0,
                step=1,
                help="Adds random variance so intervals are not exact robotic intervals. E.g. 60m ± 10m = 50 to 70 mins. (Ignored if base interval is 0).",
                disabled=is_running,
                key=f"{key_prefix}jitter_slider"
            )
            b_retries = c_int1.number_input(
                "Max Retries per Account on Transient Failure",
                min_value=1,
                max_value=5,
                value=3,
                step=1,
                help="If registration encounters a network timeout or missing dialog, automatically retries up to this many times (with 15s backoff) before entering cooldown.",
                disabled=is_running,
                key=f"{key_prefix}retries_input"
            )
            if b_interval == 0:
                st.caption(f"**Consecutive Mode Active:** Accounts will be provisioned **immediately one after the other** (15s browser switch buffer) with **up to {b_retries} automatic retries** per account.")
            else:
                st.caption(f"**Wave Pacing Active:** In sequence mode, all browsers run **immediately back-to-back** (15s buffer). Once the wave completes, it rests for **{max(1, b_interval - b_jitter)} to {b_interval + b_jitter} minutes** before repeating the next wave!")

        with col_bc2:
            b_cooldown_mins = 60
            if method_key == "multi_alias_file":
                st.subheader(":material/upload_file: Multi-Master Alias Queue")
                multi_sched = multi_email_manager.MultiMasterScheduler()
                m_summary = multi_sched.get_summary()

                st.caption("Upload your `.txt` file containing your master emails and aliases. The bot shuffles among eligible master mailboxes and enforces a 1-hour cooldown per master.")

                up_file = st.file_uploader("Upload Aliases File (.txt)", type=["txt"], disabled=is_running, key=f"{key_prefix}txt_uploader")
                if up_file is not None:
                    txt_content = up_file.read().decode("utf-8", errors="ignore")
                    n_m, n_a, unmatched = multi_sched.import_from_text(txt_content)
                    if unmatched:
                        st.warning(f"Loaded {n_m} master mailbox(es) and {n_a} alias(es). Warning: {len(unmatched)} aliases could not be matched to a master email in the vault.")
                    else:
                        st.success(f"Loaded {n_m} master mailbox(es) and {n_a} new alias(es) from file!")
                    m_summary = multi_sched.get_summary()

                b_cooldown_mins = st.slider(
                    "Master Mailbox Cooldown (Minutes)",
                    min_value=15,
                    max_value=180,
                    value=60,
                    step=5,
                    help="Time required before any master email can be reused. Default is 60 minutes.",
                    disabled=is_running,
                    key=f"{key_prefix}master_cooldown_slider"
                )

                col_ms1, col_ms2, col_ms3 = st.columns(3)
                col_ms1.metric("Active Masters", m_summary["total_masters"])
                col_ms2.metric("Pending Aliases", m_summary["total_pending"])
                col_ms3.metric("Completed", m_summary["total_completed"])

                with st.expander(":material/inbox: Master Mailboxes & Cooldown Status", expanded=(m_summary["total_masters"] > 0)):
                    if m_summary["masters"]:
                        st.dataframe(
                            [
                                {
                                    "Master Mailbox": m["master_email"],
                                    "Pending": m["pending"],
                                    "Completed": m["completed"],
                                    "Cooldown Remaining": f"{m['cooldown_remaining_sec'] // 60}m {m['cooldown_remaining_sec'] % 60}s" if m['cooldown_remaining_sec'] > 0 else "Ready",
                                    "Status": "READY" if m["is_ready"] else ("ON COOLDOWN" if m['cooldown_remaining_sec'] > 0 else "EMPTY")
                                }
                                for m in m_summary["masters"]
                            ],
                            use_container_width=True
                        )
                    else:
                        st.info("No master mailboxes loaded yet. Upload a `.txt` file above.")

                # Check if any active masters lack an App Password in vault
                vault_check = multi_email_manager.load_master_vault()
                unconfigured_masters = [m["master_email"] for m in m_summary.get("masters", []) if not vault_check.get(m["master_email"], {}).get("password")]
                if unconfigured_masters:
                    st.warning(f"**Google App Password Required:** {len(unconfigured_masters)} master mailbox(es) lack an App Password. The bot needs this to autonomously fetch Twitter verification codes.")
                    for unc_m in unconfigured_masters:
                        with st.form(key=f"{key_prefix}batch_save_pw_{unc_m}"):
                            st.caption(f"Enter 16-character Google App Password for **{unc_m}** (saved permanently to vault):")
                            c_bpw1, c_bpw2 = st.columns([0.75, 0.25])
                            quick_bp = c_bpw1.text_input("App Password", type="password", placeholder="e.g. abcd efgh ijkl mnop", label_visibility="collapsed", key=f"{key_prefix}in_bpw_{unc_m}")
                            if c_bpw2.form_submit_button("Save Password", use_container_width=True):
                                if quick_bp.strip():
                                    multi_email_manager.update_master_password(unc_m, quick_bp.strip())
                                    multi_sched.sync_with_vault()
                                    st.success(f"App Password permanently saved for {unc_m}!")
                                    st.rerun()
                                else:
                                    st.warning("Password cannot be empty.")
                elif m_summary.get("total_masters", 0) > 0:
                    st.success("All master mailboxes have App Passwords permanently saved in vault.")

                b_base_email = "multi_master_pool"
                strat_val = "dot"
                b_gmail_app_pwd = ""
            elif method_key == "email_alias":
                st.subheader(":material/alternate_email: Alias Blueprint Settings")
                b_base_email = st.text_input(
                    "Primary Base Gmail Address",
                    value=st.session_state.get("email_base_address", ""),
                    placeholder="e.g. your_email@gmail.com",
                    help="Incoming verification emails will land in this inbox.",
                    disabled=is_running,
                    key=f"{key_prefix}base_email_input"
                )
                st.session_state.email_base_address = b_base_email

                b_strat = st.radio(
                    "Email Alias Strategy",
                    options=["Gmail Dot Trick (d.avido...)", "Gmail Plus Addressing (+tag)"],
                    index=0,
                    horizontal=True,
                    disabled=is_running,
                    key=f"{key_prefix}strat_radio"
                )
                strat_val = "dot" if "Dot" in b_strat else "plus"

                clean_b_base = b_base_email.strip().lower()
                vault_curr = multi_email_manager.load_master_vault()
                saved_vault_pwd = vault_curr.get(clean_b_base, {}).get("password", "")

                b_gmail_app_pwd = st.text_input(
                    "Gmail App Password (Saved permanently in vault)",
                    value=saved_vault_pwd,
                    type="password",
                    placeholder="16-character App Password (e.g. abcd efgh ijkl mnop)",
                    help="Saved permanently to master_mailboxes.json so you never have to re-enter it.",
                    disabled=is_running,
                    key=f"{key_prefix}app_pwd_input"
                )
                if b_gmail_app_pwd.strip() and b_gmail_app_pwd.strip() != saved_vault_pwd:
                    multi_email_manager.update_master_password(clean_b_base, b_gmail_app_pwd.strip())
            else:
                b_base_email = ""
                strat_val = "dot"
                b_gmail_app_pwd = ""
                st.subheader(":material/settings_suggest: HeroSMS Settings")
                st.info("Service Target: Twitter / X (US virtual line). Enforces 20s minimum wait and automatic SMS polling.")

            st.subheader(":material/tune: Profile Customization & Stealth Stack")
            b_engine_choice = st.selectbox(
                "Browser Engine",
                [
                    "Google Chrome (Default)",
                    "Full Multi-Browser Sequence (Chrome → Firefox → Camoufox → Brave → Edge → Opera Mini → WebKit → Safari Mobile → Chrome Mobile [All Incognito])",
                    "Tri-Browser Sequence (Chrome → Firefox → Opera Mini [All Incognito])",
                    "Mozilla Firefox",
                    "Camoufox (Stealth Anti-Detect Firefox)",
                    "Opera Mini (Private Mobile)",
                    "Opera Desktop",
                    "Microsoft Edge",
                    "Brave Browser",
                    "WebKit / Safari Engine (Desktop)",
                    "Safari Mobile (Apple iPhone 15 Pro Max)",
                    "Google Chrome Mobile (Pixel 7)",
                    "Kiwi Mobile (Chromium 124 / Android)",
                    "Auto-Rotate across available browsers"
                ],
                index=0,
                disabled=is_running,
                key=f"{key_prefix}browser_engine_sb"
            )
            b_engine_map = {
                "Google Chrome (Default)": "chrome",
                "Full Multi-Browser Sequence (Chrome → Firefox → Camoufox → Brave → Edge → Opera Mini → WebKit → Safari Mobile → Chrome Mobile [All Incognito])": "multi_sequence",
                "Multi-Browser Sequence (Chrome → Firefox → Camoufox → Brave → Edge → Opera Mini [All Incognito])": "multi_sequence",
                "Tri-Browser Sequence (Chrome → Firefox → Opera Mini [All Incognito])": "tri_sequence",
                "Mozilla Firefox": "firefox",
                "Camoufox (Stealth Anti-Detect Firefox)": "camoufox",
                "Opera Mini (Private Mobile)": "opera_mini",
                "Opera Desktop": "opera",
                "Microsoft Edge": "msedge",
                "Brave Browser": "brave",
                "WebKit / Safari Engine (Desktop)": "webkit",
                "Safari Mobile (Apple iPhone 15 Pro Max)": "safari_mobile",
                "Google Chrome Mobile (Pixel 7)": "chrome_mobile",
                "Kiwi Mobile (Chromium 124 / Android)": "kiwi_mobile",
                "Auto-Rotate across available browsers": "rotate"
            }
            selected_b_engine = b_engine_map.get(b_engine_choice, "chrome")
            b_incognito = st.checkbox("Strict Incognito / Private Browsing Mode", value=True, help="Enforces incognito / private window isolation across all browsers (Chrome, Firefox, Opera Mini).", disabled=is_running, key=f"{key_prefix}incognito_cb")
            b_vault = st.checkbox("Auto-pick Name & Bio from Female Vault", value=True, disabled=is_running, key=f"{key_prefix}vault_cb")
            b_attach_web = st.checkbox("Attach Promo Website Link", value=True, disabled=is_running, key=f"{key_prefix}attach_web_cb")
            b_web_url = st.text_input("Website URL", value="", placeholder="https://yourlink.com", disabled=is_running or not b_attach_web, help="Website for accounts. You can also paste multiple URLs.", key=f"{key_prefix}web_url_input")
            b_rotate_vpn = st.checkbox("Rotate VPN Location via Windscribe CLI between accounts (Optional)", value=False, disabled=is_running, key=f"{key_prefix}rotate_vpn_cb")
            
            st.info(f"**Display Pipeline**: Executes {b_engine_choice} via Patchright / Playwright on display :0 (Hardware GPU) in Incognito mode.")

        st.divider()

        # Action Buttons
        col_btn_start, col_btn_stop = st.columns([0.65, 0.35])
        current_phase = b_status.get("current_phase", "idle")
        
        if not is_running:
            if method_key == "multi_alias_file":
                disp_method_tag = "Multi-Master Alias File"
            elif "Email" in b_method_choice:
                disp_method_tag = "Email Alias"
            else:
                disp_method_tag = "HeroSMS"
            if col_btn_start.button(f":material/rocket_launch: Start Hourly Batch Creation ({b_count} Accounts via {disp_method_tag})", type="primary", use_container_width=True, key=f"{key_prefix}btn_start"):
                import importlib
                import browser_manager
                importlib.reload(browser_manager)
                import batch_account_creator
                importlib.reload(batch_account_creator)
                runner = batch_account_creator.BatchAccountRunner.get_instance()
                extra_batch_args = {}
                if method_key == "multi_alias_file":
                    extra_batch_args["multi_email_cooldown"] = b_cooldown_mins * 60
                ok, msg = runner.start_batch(
                    count=b_count,
                    base_interval_mins=b_interval,
                    jitter_mins=b_jitter,
                    method=method_key,
                    base_email=b_base_email,
                    strategy=strat_val,
                    use_female_vault=b_vault,
                    website_url=b_web_url if b_attach_web else "",
                    gmail_app_password=b_gmail_app_pwd,
                    rotate_vpn=b_rotate_vpn,
                    max_retries=b_retries,
                    browser_engine=selected_b_engine,
                    incognito=b_incognito,
                    **extra_batch_args
                )
                if ok:
                    st.success(msg)
                    st.rerun()
                else:
                    st.error(msg)

            if col_btn_stop.button(":material/restart_alt: Reset Cooldowns", type="secondary", use_container_width=True, key=f"{key_prefix}btn_reset_idle"):
                runner.reset_cooldown()
                st.success("All master mailbox cooldowns have been reset to READY.")
                st.rerun()
                    
            # 1-Click Multi-Browser Sequence (9 Accounts: Chrome → Firefox → Camoufox → Brave → Edge → Opera Mini → WebKit → Safari Mobile → Chrome Mobile [All Incognito])
            if st.button(":material/all_inclusive: Quick Launch: Full 9-Browser Sequence (Chrome → Firefox → Camoufox → Brave → Edge → Opera Mini → WebKit → Safari Mobile → Chrome Mobile [All Incognito])", type="primary", use_container_width=True, key=f"{key_prefix}btn_quick_multi"):
                import importlib
                import browser_manager
                importlib.reload(browser_manager)
                import batch_account_creator
                importlib.reload(batch_account_creator)
                runner = batch_account_creator.BatchAccountRunner.get_instance()
                extra_batch_args = {}
                if method_key == "multi_alias_file":
                    extra_batch_args["multi_email_cooldown"] = b_cooldown_mins * 60
                ok, msg = runner.start_batch(
                    count=9,
                    base_interval_mins=0,
                    jitter_mins=0,
                    method=method_key,
                    base_email=b_base_email,
                    strategy=strat_val,
                    use_female_vault=b_vault,
                    website_url=b_web_url if b_attach_web else "",
                    gmail_app_password=b_gmail_app_pwd,
                    rotate_vpn=b_rotate_vpn,
                    max_retries=b_retries,
                    browser_engine="multi_sequence",
                    incognito=True,
                    **extra_batch_args
                )
                if ok:
                    st.success("Full 9-Browser Sequence successfully launched in consecutive mode!")
                    st.rerun()
                else:
                    st.error(msg)

            # 1-Click Tri-Browser Preset Action (Immediate Consecutive Execution)
            if st.button(":material/dynamic_feed: Quick Launch: Tri-Browser Sequence (3 Accounts: Chrome → Firefox → Opera Mini [All Incognito])", type="secondary", use_container_width=True, key=f"{key_prefix}btn_quick_tri"):
                import importlib
                import browser_manager
                importlib.reload(browser_manager)
                import batch_account_creator
                importlib.reload(batch_account_creator)
                runner = batch_account_creator.BatchAccountRunner.get_instance()
                extra_batch_args = {}
                if method_key == "multi_alias_file":
                    extra_batch_args["multi_email_cooldown"] = b_cooldown_mins * 60
                ok, msg = runner.start_batch(
                    count=3,
                    base_interval_mins=0,
                    jitter_mins=0,
                    method=method_key,
                    base_email=b_base_email,
                    strategy=strat_val,
                    use_female_vault=b_vault,
                    website_url=b_web_url if b_attach_web else "",
                    gmail_app_password=b_gmail_app_pwd,
                    rotate_vpn=b_rotate_vpn,
                    max_retries=b_retries,
                    browser_engine="tri_sequence",
                    incognito=True,
                    **extra_batch_args
                )
                if ok:
                    st.success("Tri-Browser Sequence (Chrome → Firefox → Opera Mini [All Incognito]) successfully launched in consecutive mode!")
                    st.rerun()
                else:
                    st.error(msg)
        else:
            if current_phase == "cooldown":
                if col_btn_start.button(":material/fast_forward: Skip Cooldown & Run Now", type="primary", use_container_width=True, key=f"{key_prefix}btn_skip_cool_top"):
                    runner.reset_cooldown()
                    st.success("Cooldown reset! Running next account immediately...")
                    st.rerun()
            if col_btn_stop.button(":material/stop_circle: Stop / Cancel Batch Runner", type="secondary", use_container_width=True, key=f"{key_prefix}btn_stop"):
                runner.stop()
                st.warning("Cancellation requested. Stopping...")
                time.sleep(1)
                st.rerun()

        # Live Monitor Card
        st.subheader(":material/monitoring: Batch Execution Monitor")
        current_phase = b_status.get("current_phase", "idle")
        phase_color = {
            "idle": "IDLE",
            "starting": "STARTING",
            "creating": "CREATING ACCOUNT",
            "awaiting_code": "AWAITING VERIFICATION CODE",
            "cooldown": "RESTING / COOLDOWN",
            "completed": "COMPLETED",
            "stopped": "STOPPED",
            "error": "ERROR"
        }.get(current_phase, current_phase.upper())
        
        m_col1, m_col2, m_col3, m_col4 = st.columns(4)
        m_col1.metric("Current State", phase_color)
        m_col2.metric("Target Total", f"{b_status.get('target_count', 0)} accounts")
        m_col3.metric("Successfully Created", f"{b_status.get('completed_count', 0)}")
        m_col4.metric("Failed", f"{b_status.get('failed_count', 0)}")
        
        tot = b_status.get("target_count", 1) or 1
        comp = b_status.get("completed_count", 0)
        prog_ratio = min(1.0, max(0.0, comp / tot))
        st.progress(prog_ratio, text=f"Overall Progress: {comp} / {tot} accounts provisioned ({int(prog_ratio * 100)}%)")
        
        st.info(f"**Status Message:** {b_status.get('status_message', '')}")
        
        curr_screen = b_status.get("current_screenshot")
        if curr_screen and os.path.exists(curr_screen):
            with st.expander(":material/screenshot: Current Browser Step Screen Capture", expanded=(current_phase == "awaiting_code")):
                st.image(curr_screen, caption=f"Live capture: {curr_screen}", use_container_width=True)
        
        # INTERACTIVE CODE ENTRY CARD WHEN AWAITING CODE
        if current_phase == "awaiting_code":
            c_type = b_status.get("code_type", "email")
            code_recipient = b_status.get("code_recipient") or b_status.get("current_alias") or "your email"
            if c_type == "sms":
                st.warning(":material/sms: **SMS Verification Code Dispatched!**")
                st.markdown(f"Twitter / X dispatched an SMS confirmation code to rented phone: **`+1 {code_recipient}`** (HeroSMS).")
                st.caption(":material/smart_toy: **Autonomous Monitoring Active:** Bot is polling HeroSMS every 2 seconds. As soon as HeroSMS receives the code, it will submit it automatically.")
            else:
                st.warning(":material/mark_email_unread: **Interactive Verification Code Required!**")
                st.markdown(f"Twitter / X has dispatched a 6-digit confirmation code to: **`{code_recipient}`** (arriving in primary inbox **`{b_status.get('base_email', 'your configured inbox')}`**).")
            st.markdown("**Enter the code below (or wait for automatic capture) to finalize this account:**")
            
            c_code1, c_code2, c_code3 = st.columns([0.5, 0.3, 0.2])
            interactive_code_input = c_code1.text_input("6-Digit Code", placeholder="e.g. 849201", max_chars=10, key=f"{key_prefix}interactive_code_input")
            if c_code2.button(":material/send: Submit Code", type="primary", use_container_width=True, key=f"{key_prefix}btn_submit_code"):
                if interactive_code_input.strip():
                    ok, msg = runner.submit_verification_code(interactive_code_input.strip())
                    if ok:
                        st.success(msg)
                        st.rerun()
                    else:
                        st.error(msg)
                else:
                    st.error("Please enter the verification code first.")
            if c_code3.button(":material/cancel: Cancel Batch", use_container_width=True, key=f"{key_prefix}btn_cancel_code"):
                runner.stop()
                st.rerun()

        # COOLDOWN COUNTDOWN CARD (Client-Side JS - Uses Chrome's Internal Clock)
        if current_phase == "cooldown":
            import streamlit.components.v1 as components
            target_ts = b_status.get("next_run_timestamp")
            if not target_ts:
                target_ts = time.time() + b_status.get("cooldown_seconds_remaining", 0)
            target_ms = int(target_ts * 1000)
            
            c_cd1, c_cd2 = st.columns([0.72, 0.28])
            with c_cd1:
                countdown_html = f"""
                <div style="
                    background: rgba(255, 170, 0, 0.12);
                    border: 1px solid rgba(255, 170, 0, 0.4);
                    border-radius: 8px;
                    padding: 12px 18px;
                    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
                    display: flex;
                    align-items: center;
                    gap: 14px;
                    margin-bottom: 6px;
                ">
                    <div>
                        <div style="font-size: 14.5px; font-weight: 700; color: #ffbe33;">Natural 1-Hour Cooldown Active</div>
                        <div style="font-size: 13px; color: #e2e8f0; margin-top: 3px;">
                            Next account creation scheduled in: <span id="cooldown-timer" style="font-weight: 700; color: #38bdf8; font-family: monospace; font-size: 15px;">Calculating...</span>
                        </div>
                    </div>
                </div>
                <script>
                    const targetMs = {target_ms};
                    function updateTimer() {{
                        const now = Date.now();
                        const diffSec = Math.max(0, Math.floor((targetMs - now) / 1000));
                        const mins = Math.floor(diffSec / 60);
                        const secs = diffSec % 60;
                        const el = document.getElementById('cooldown-timer');
                        if (el) {{
                            el.innerText = `${{mins}}m ${{secs < 10 ? '0' : ''}}${{secs}}s`;
                        }}
                        if (diffSec <= 0) {{
                            setTimeout(() => {{
                                try {{ window.parent.location.reload(); }} catch(e) {{}}
                            }}, 1500);
                        }}
                    }}
                    updateTimer();
                    setInterval(updateTimer, 1000);
                </script>
                """
                components.html(countdown_html, height=80)
            with c_cd2:
                st.write("")
                if st.button(":material/fast_forward: Reset Cooldown & Run Now", type="primary", use_container_width=True, key=f"{key_prefix}btn_reset_cool_card"):
                    runner.reset_cooldown()
                    st.success("Cooldown reset! Running next account immediately...")
                    st.rerun()

        # Results table of accounts created in this run
        created_list = b_status.get("created_accounts", [])
        if created_list:
            st.markdown("**Provisioned Accounts in this Batch:**")
            st.dataframe(created_list, use_container_width=True)
            
        # Live log terminal (auto-refreshes via fragment without blocking or rerunning the full app)
        @st.fragment(run_every=4 if (is_running and current_phase not in ["cooldown"]) else None)
        def _render_live_batch_logs():
            _cur_status = runner.get_status()
            b_logs = _cur_status.get("logs", [])
            with st.expander(":material/terminal: Live Batch Execution Terminal Logs", expanded=_cur_status.get("is_running", False)):
                st.text_area("Live Terminal", value="\n".join(b_logs), height=250, key=f"{key_prefix}log_area", disabled=True)
        _render_live_batch_logs()

    st.header(":material/person_add: Account Onboarding & Provisioning")
    st.write("Provision new accounts via automated SMS rental, email aliases with interactive verification, or directly authenticate existing accounts using credentials and 2FA Authenticator codes.")
    
    _ac_tabs = [
        ":material/chat: Discord Unify-X Outlook Creator",
        ":material/key: Direct Credential Login (Username / 2FA TOTP)",
        ":material/smart_toy: Auto-Create via HeroSMS",
        ":material/mark_email_unread: Direct Email Creator (Manual Code Entry)",
        ":material/alternate_email: Create via Email Alias",
        ":material/upload_file: Multi-Master Alias Queue (.txt)",
        ":material/timer: Paced Batch Creator (Hourly Automation)",
        ":material/extension: Tampermonkey Laptop Sequence"
    ]
    _ac_active_tab = st.segmented_control("Onboarding Mode", _ac_tabs, default=_ac_tabs[0], label_visibility="collapsed", key="account_creator_active_tab") or _ac_tabs[0]

    if _ac_active_tab == _ac_tabs[0]:
        st.subheader(":material/chat: Discord Unify-X Automated Account Creator")
        st.write("Provision X accounts automatically using disposable Outlook mailboxes and verification codes provided by the Unify - X Discord bot, with multi-browser cooldown rotation. **Accounts created here automatically skip Chat PIN / Passcode setup and are pushed directly to the Oracle VM.**")

        if "discord_ui_version" not in st.session_state:
            st.session_state.discord_ui_version = 0
        if "discord_creator_acc_id" not in st.session_state:
            st.session_state.discord_creator_acc_id = account_creator.get_next_account_id()
        if "discord_creator_blueprint" not in st.session_state:
            st.session_state.discord_creator_blueprint = account_creator.generate_random_profile()

        dbp = st.session_state.get("discord_creator_blueprint") or account_creator.generate_random_profile()
        target_acc_id_val = st.session_state.get("discord_creator_acc_id") or account_creator.get_next_account_id()

        col_d1, col_d2 = st.columns([0.52, 0.48])

        with col_d1:
            st.subheader("Profile Blueprint Settings")
            target_discord_id = st.text_input(
                "Profile ID",
                value=target_acc_id_val,
                help="Identifier used in profiles.json and user_data directory.",
                key=f"input_discord_acc_id_{st.session_state.discord_ui_version}"
            )

            c_dn1, c_dn2 = st.columns(2)
            target_discord_name = c_dn1.text_input(
                "Full Name",
                value=dbp.get("name", "Jessica Miller"),
                key=f"discord_creator_name_input_{st.session_state.discord_ui_version}"
            )
            target_discord_user = c_dn2.text_input(
                "Desired Handle / Username",
                value=dbp.get("username", "jessica_m102"),
                key=f"discord_creator_user_input_{st.session_state.discord_ui_version}"
            )

            target_discord_pwd = st.text_input(
                "Password",
                value=dbp.get("password", ""),
                placeholder="Leave blank to auto-generate",
                type="password",
                key=f"discord_creator_pwd_input_{st.session_state.discord_ui_version}"
            )

            default_dbio = dbp.get("bio", "")
            if not default_dbio:
                try:
                    import female_profile_vault
                    default_dbio = female_profile_vault.get_random_female_bio()
                except Exception:
                    default_dbio = "Living life with positive vibes | DM open"
            target_discord_bio = st.text_area(
                "Profile Bio",
                value=default_dbio,
                height=75,
                help="Bio that will be populated on X during onboarding or profile update.",
                key=f"discord_creator_bio_input_{st.session_state.discord_ui_version}"
            )

            col_dbtn1, col_dbtn2 = st.columns([0.4, 0.6])
            if col_dbtn1.button("Randomize Credentials", key="btn_rand_discord", use_container_width=True):
                new_bp = account_creator.generate_random_profile()
                st.session_state.discord_creator_blueprint = new_bp
                st.session_state.discord_creator_acc_id = account_creator.get_next_account_id()
                st.session_state.discord_ui_version += 1
                st.rerun()

            use_df_vault = st.checkbox(
                "Auto-pick Name and Bio from Female Vault",
                value=True,
                help="Picks from curated female names and aesthetic bios.",
                key="discord_creator_vault_cb"
            )
            attach_dweb = st.checkbox(
                "Attach Website Link",
                value=True,
                help="Adds promotional link to profile website field.",
                key="discord_creator_attach_web_cb"
            )
            promo_durl = st.text_input(
                "Website URL",
                value=dbp.get("website", ""),
                placeholder="https://yourlink.com",
                disabled=not attach_dweb,
                help="Website link attached to profile.",
                key="discord_creator_website_url_input"
            )

            c_opt1, c_opt2 = st.columns(2)
            skip_pin_setting = c_opt1.checkbox(
                "Skip Chat PIN / Passcode",
                value=True,
                help="When enabled, bypasses Chat PIN / Passcode onboarding on X.",
                key="discord_skip_pin_cb"
            )
            push_oracle_setting = c_opt2.checkbox(
                "Push to Oracle VM",
                value=True,
                help="When enabled, automatically syncs the created account and session to the Oracle VM.",
                key="discord_push_oracle_cb"
            )

        with col_d2:
            st.subheader("Browser Engine & Cooldown Rotation")
            import browser_cooldown_manager

            browser_mode_options = [
                "Auto-Rotate (Pick Longest-Rested Engine)",
                "Google Chrome (Default)",
                "Mozilla Firefox",
                "Camoufox (Stealth Anti-Detect Firefox)",
                "Opera Mini (Private Mobile)",
                "Opera Desktop",
                "Microsoft Edge",
                "Brave Browser",
                "WebKit / Safari Engine (Desktop)",
                "Safari Mobile (Apple iPhone 15 Pro Max)",
                "Google Chrome Mobile (Pixel 7 / Android)",
                "Kiwi Mobile (Chromium 124 / Android)"
            ]
            engine_choice = st.selectbox(
                "Browser Engine Selection",
                options=browser_mode_options,
                index=0,
                key="discord_browser_engine_choice"
            )
            
            engine_map = {
                "Auto-Rotate (Pick Longest-Rested Engine)": "auto",
                "Google Chrome (Default)": "chrome",
                "Google Chrome (Desktop)": "chrome",
                "Mozilla Firefox": "firefox",
                "Mozilla Firefox (Gecko Desktop)": "firefox",
                "Camoufox (Stealth Anti-Detect Firefox)": "camoufox",
                "Opera Mini (Private Mobile)": "opera_mini",
                "Opera Desktop": "opera",
                "Microsoft Edge": "msedge",
                "Brave Browser": "brave",
                "WebKit / Safari Engine (Desktop)": "webkit",
                "WebKit / Safari (Desktop)": "webkit",
                "Safari Mobile (Apple iPhone 15 Pro Max)": "safari_mobile",
                "Safari Mobile (iPhone 15 Pro Max)": "safari_mobile",
                "Google Chrome Mobile (Pixel 7 / Android)": "chrome_mobile",
                "Kiwi Mobile (Chromium 124 / Android)": "kiwi_mobile"
            }
            selected_engine_key = engine_map.get(engine_choice, "auto")

            cooldown_val = st.number_input(
                "Cooldown per Browser (Minutes)",
                min_value=1,
                max_value=120,
                value=15,
                step=1,
                help="Duration each browser engine must rest after an account creation before being reused.",
                key="discord_cooldown_mins_input"
            )

            discord_channel_url_input = st.text_input(
                "Discord Unify - X Channel URL",
                value=os.getenv("DISCORD_CHANNEL_URL", "https://discord.com/channels/1500506251103043796/1569084494093361322"),
                placeholder="https://discord.com/channels/SERVER_ID/CHANNEL_ID",
                help="Required if DISCORD_CHANNEL_URL env var is not set.",
                key="discord_channel_url_input"
            )

            st.markdown("**Live Browser Cooldown Status:**")
            engine_statuses = browser_cooldown_manager.get_all_engine_statuses(cooldown_minutes=int(cooldown_val))
            table_data = []
            for s in engine_statuses:
                table_data.append({
                    "Browser Engine": s["engine_name"],
                    "Status": "Ready" if s["is_ready"] else "In Cooldown",
                    "Cooldown Remaining": s["cooldown_str"],
                    "Last Used": s["last_used_str"],
                    "Creations": s["total_creations"]
                })
            st.dataframe(table_data, use_container_width=True, hide_index=True)

            next_eng, is_ready, rem_s, rot_msg = browser_cooldown_manager.get_next_available_engine(
                preferred=selected_engine_key,
                cooldown_minutes=int(cooldown_val)
            )
            if is_ready:
                st.success(f"Selected: {browser_cooldown_manager.SUPPORTED_ENGINES.get(next_eng, next_eng)} is ready to create now.")
            else:
                st.warning(f"Cooldown active: {rot_msg}")

        start_discord_reg = st.button(
            "Start Account Creation",
            type="primary",
            key="btn_start_discord_reg",
            use_container_width=True
        )

        st.divider()

        if "discord_reg_session" not in st.session_state:
            st.session_state.discord_reg_session = None

        if start_discord_reg:
            prev_session = st.session_state.get("discord_reg_session")
            if prev_session and getattr(prev_session, "status", None) in ["running", "awaiting_code", "completing"]:
                st.warning("A registration session is already actively running. Please cancel or wait for it to complete before starting a new one.")
                st.stop()

            # Ensure any stale profile locks are wiped before starting
            try:
                from discord_mailbox_client import DiscordMailboxClient
                DiscordMailboxClient().cleanup_profile_locks()
            except Exception:
                pass

            import importlib
            import browser_manager
            importlib.reload(browser_manager)
            import account_creator_email
            importlib.reload(account_creator_email)
            session = account_creator_email.EmailRegistrationSession(
                account_id=target_discord_id,
                base_email="discord_unify@outlook.com",
                strategy="discord",
                custom_name=target_discord_name,
                custom_username=target_discord_user,
                custom_password=target_discord_pwd,
                custom_bio=target_discord_bio,
                custom_website=promo_durl if attach_dweb else "",
                auto_vault=use_df_vault,
                use_herosms_fallback=False,
                use_cdp=(selected_engine_key in ["chrome", "auto"]),
                browser_engine=selected_engine_key,
                cooldown_minutes=int(cooldown_val),
                auto_rotate_browser=(selected_engine_key == "auto"),
                skip_chat_passcode=skip_pin_setting,
                incognito=True,
                discord_channel_url=discord_channel_url_input,
                log_fn=lambda msg: print(f"[{time.strftime('%H:%M:%S')}] {msg}")
            )
            session.start_background()
            st.session_state.discord_reg_session = session
            st.rerun()

        d_sess = st.session_state.discord_reg_session
        if d_sess is not None:
            st.subheader("Execution Live Stream")
            status_state = "complete" if d_sess.status == "success" else ("error" if d_sess.status == "failed" else "running")
            status_box = st.status(f"Status: [{d_sess.status.upper()}] - {d_sess.status_detail}", expanded=True, state=status_state)

            with status_box:
                recent_logs = getattr(d_sess, "logs", [])[-15:]
                if recent_logs:
                    st.code("\n".join(recent_logs), language="text")

            if d_sess.status == "awaiting_code":
                st.info(f"Awaiting verification code dispatched to {d_sess.alias_email}. The bot is actively querying the Discord Unify - X channel and clicking Check now...")
                
                code_col1, code_col2, code_col3 = st.columns([0.5, 0.3, 0.2])
                manual_code_input = code_col1.text_input("6-Digit Code (Optional Manual Fallback)", key="input_discord_manual_code", placeholder="e.g. 750623", max_chars=10)
                if code_col2.button("Submit Code", type="primary", key="btn_submit_discord_code", use_container_width=True):
                    if manual_code_input.strip():
                        d_sess.provide_verification_code(manual_code_input.strip())
                        st.rerun()
                if code_col3.button("Cancel", key="btn_cancel_discord_sess", use_container_width=True):
                    d_sess.cancel()
                    st.session_state.discord_reg_session = None
                    st.rerun()

                time.sleep(2)
                if d_sess.status != "awaiting_code":
                    st.rerun()

            elif d_sess.status in ["running", "completing"]:
                st.info(f"Bot working: {d_sess.status_detail}")
                time.sleep(2)
                st.rerun()

            elif d_sess.status == "success":
                st.success(f"Success: Account [{d_sess.account_id}] (@{d_sess.result_profile.get('username')}) created and registered successfully!")
                if push_oracle_setting:
                    st.info(f":material/cloud_upload: Session and credentials automatically synced to Oracle VM for [{d_sess.account_id}].")
                r1, r2, r3, r4 = st.columns(4)
                r1.metric("Profile ID", d_sess.result_profile.get("id"))
                r2.metric("Handle", f"@{d_sess.result_profile.get('username')}")
                r3.metric("Outlook Email", d_sess.result_profile.get("email"))
                r4.metric("Session Token", "Captured" if d_sess.result_profile.get("auth_token") else "Pending")

                if st.button("Create Another Account", key="btn_reset_discord_sess"):
                    st.session_state.discord_reg_session = None
                    new_bp = account_creator.generate_random_profile()
                    st.session_state.discord_creator_blueprint = new_bp
                    st.session_state.discord_creator_acc_id = account_creator.get_next_account_id()
                    st.session_state.discord_ui_version += 1
                    st.rerun()

            elif d_sess.status == "failed":
                st.error(f"Registration failed: {d_sess.error_message}")
                if st.button("Dismiss and Retry", key="btn_clear_discord_failed_sess"):
                    st.session_state.discord_reg_session = None
                    st.rerun()

            if getattr(d_sess, "last_screenshot", None) and os.path.exists(d_sess.last_screenshot):
                st.image(d_sess.last_screenshot, caption="Last Screen State", use_container_width=True)
    
    elif _ac_active_tab == _ac_tabs[1]:
        login_mode = st.radio(
            "Authentication Pipeline Mode",
            options=[":material/person: Single Account Login", ":material/group_add: Batch / Multi-Account Provisioning"],
            horizontal=True,
            key="cred_login_mode"
        )
        
        if login_mode == ":material/person: Single Account Login":
            st.subheader(":material/key: Direct Account Authentication")
            st.write("Directly log in to an existing X account using its username, password, and 2FA secret (authenticator key). The bot automatically calculates the rotating 6-digit TOTP pin, completes the login flow with stealth native Chrome, updates the profile name and bio if configured, extracts session cookies (`auth_token` and `ct0`), and registers the account in `profiles.json`.")
            
            st.markdown("**Quick-Paste Credentials (Auto-detects Username, Password, 2FA, Name, Bio):**")
            raw_paste = st.text_area(
                "Paste credentials block",
                placeholder="Username: cxen2rjc\nPassword: Bgkhy2ei\n2FA: V4A4IEOBEEECEH6P\nName: Fi Kendall\nBio: Welcome to my world! Link in bio 💋",
                height=110,
                key="cred_login_paste",
                label_visibility="collapsed"
            )
            
            parsed_p = account_login.parse_credentials_text(raw_paste) if raw_paste else {}
            
            col_c1, col_c2 = st.columns([0.6, 0.4])
            with col_c1:
                st.subheader(":material/badge: Account Credentials")
                c_acc_id, c_acc_user = st.columns(2)
                login_acc_id = c_acc_id.text_input("Profile ID", value=account_login.get_next_account_id(), key="login_acc_id", help="Identifier in profiles.json")
                login_username = c_acc_user.text_input("Username / Handle", value=parsed_p.get("username", ""), key="login_username", placeholder="e.g. cxen2rjc")
                
                # Detect if handle already exists in profiles.json
                existing_single_acc = None
                if login_username and os.path.exists("profiles.json"):
                    try:
                        with open("profiles.json", "r") as pf:
                            for p in json.load(pf):
                                if p.get("username", "").strip().lower() == login_username.strip().lower():
                                    existing_single_acc = p
                                    break
                    except Exception:
                        pass
                if existing_single_acc:
                    st.info(f":material/info: **@{login_username}** is already active as **[{existing_single_acc.get('id')}]**. Logging in will re-authenticate this account and update its session.")
                
                c_acc_pwd, c_acc_2fa = st.columns(2)
                login_password = c_acc_pwd.text_input("Password", value=parsed_p.get("password", ""), type="password", key="login_password")
                login_2fa = c_acc_2fa.text_input("2FA Secret Key", value=parsed_p.get("two_factor", ""), key="login_2fa", placeholder="e.g. V4A4IEOBEEECEH6P", help="Base32 TOTP secret from authenticator app")
                
            with col_c2:
                st.subheader(":material/shield: 2FA TOTP Live Status")
                if login_2fa.strip():
                    try:
                        pin_code, rem_sec = account_login.generate_totp_pin(login_2fa.strip())
                        st.success(f"Live 6-Digit PIN: **{pin_code}**")
                        st.caption(f"Valid for {rem_sec}s remaining before next 30s rotation cycle. Matches standard RFC 6238 and browserscan.net/2fa.")
                    except Exception as e:
                        st.error(f"Invalid 2FA secret: {e}")
                else:
                    st.info("Paste or enter a 2FA Secret key to preview the live 6-digit TOTP pin.")
                st.info("Display Pipeline: Executes Native Google Chrome 155 via Patchright on hardware-accelerated desktop display :0.")
                st.info("Community Seeding: Automatically pre-populates default booster communities upon login.")
                
            st.write("---")
            st.subheader(":material/edit_note: Profile Presentation Customization on X")
            single_cust_enable = st.checkbox("Customize Profile on Login (Edit Display Name, Bio & Website on X)", value=True, key="single_cust_enable")
            single_disp_name = None
            single_bio = None
            single_website = None
            
            if single_cust_enable:
                sc_col1, sc_col2 = st.columns([0.45, 0.55])
                
                # Check for random vault pick in session_state
                default_single_name = st.session_state.get("single_vault_name", parsed_p.get("display_name", ""))
                default_single_bio = st.session_state.get("single_vault_bio", parsed_p.get("bio", ""))
                
                single_disp_name = sc_col1.text_input("Target Display Name on X", value=default_single_name, placeholder="e.g. Chloe", key="single_disp_name_input")
                single_website = sc_col1.text_input("Target Website Link on X", value="", placeholder="https://yourlink.com", key="single_web_input")
                
                if sc_col1.button(":material/shuffle: Pick Random from Female Vault", key="btn_pick_single_vault"):
                    import female_profile_vault
                    st.session_state["single_vault_name"] = female_profile_vault.get_random_female_name()
                    st.session_state["single_vault_bio"] = female_profile_vault.get_random_female_bio()
                    st.rerun()
                    
                single_bio = sc_col2.text_area("Target Profile Bio on X", value=default_single_bio, placeholder="e.g. 18 ☆ college is ruining me", height=128, key="single_bio_input")
                
            start_cred_login = st.button(":material/login: Authenticate & Save Account", type="primary", use_container_width=True, key="btn_start_cred_login")
            
            if start_cred_login:
                if not login_username or not login_password:
                    st.error("Username and password are required to log in.")
                else:
                    st.subheader(":material/terminal: Login Execution Stream")
                    login_status_box = st.status(f"Starting login flow for [{login_acc_id}] (@{login_username})...", expanded=True)
                    login_log_placeholder = st.empty()
                    login_messages = []
                    
                    def cred_ui_logger(msg):
                        ts = time.strftime("%H:%M:%S")
                        fmsg = f"[{ts}] {msg}"
                        login_messages.append(fmsg)
                        login_status_box.write(fmsg)
                        login_log_placeholder.text_area("Live Login Output", value="\n".join(login_messages), height=260)
                        
                    try:
                        with st.spinner("Logging in and authenticating 2FA..."):
                            import importlib
                            importlib.reload(account_login)
                            logged_profile = account_login.login_twitter_with_credentials(
                                account_id=login_acc_id,
                                username=login_username,
                                password=login_password,
                                two_factor_secret=login_2fa,
                                display_name=single_disp_name if single_cust_enable else None,
                                bio=single_bio if single_cust_enable else None,
                                website=single_website if single_cust_enable else None,
                                log_fn=cred_ui_logger
                            )
                        login_status_box.update(label=f"Account [{login_acc_id}] successfully authenticated and saved!", state="complete", expanded=False)
                        st.success(f"SUCCESS: Account [{login_acc_id}] (@{logged_profile['username']}) successfully saved and ready!")
                        
                        r1, r2, r3, r4 = st.columns(4)
                        r1.metric("Profile ID", logged_profile.get("id"))
                        r2.metric("Handle", f"@{logged_profile.get('username')}")
                        r3.metric("Display Name", logged_profile.get("display_name") or "(Original)")
                        r4.metric("Session Token", "Captured" if logged_profile.get("auth_token") else "Pending")
                        
                        if st.button(":material/arrow_forward: View in Manage Accounts", key="btn_view_manage_cred", use_container_width=True):
                            st.session_state.current_page = "Manage Accounts"
                            st.rerun()
                    except Exception as exc:
                        login_status_box.update(label=f"Login halted: {exc}", state="error", expanded=True)
                        st.error(f"Error during login: {exc}")
                        if os.path.exists(f"rate_limit_{login_acc_id}.png"):
                            st.warning("Twitter Rate Limit Screenshot:")
                            st.image(f"rate_limit_{login_acc_id}.png", caption="Twitter Rate Limit Capture", use_container_width=True)
                        elif os.path.exists(f"login_fail_{login_acc_id}.png"):
                            st.image(f"login_fail_{login_acc_id}.png", caption="Failure Screenshot", use_container_width=True)

        else:
            # Batch / Multi-Account Provisioning Mode
            st.subheader(":material/group_add: Multi-Account Batch Onboarding & Setup")
            st.write("Batch authenticate multiple X accounts with parallel bot workers. The bot pool executes stealth logins on display :0 using native Google Chrome, computes 2FA TOTP codes, randomizes female names and aesthetic bios, attaches your website link, captures session tokens, and registers each profile in `profiles.json`.")
            
            st.markdown("**Paste Multiple Accounts (Supports `user:pass:2fa`, `user:pass:2fa:name:bio`, `user|pass|2fa`, or multi-line blocks):**")
            batch_raw_text = st.text_area(
                "Batch Accounts Raw Block",
                placeholder="user1:pass1:2FAKEY1:Alice Wonder:VIP Link in bio\nuser2:pass2:2FAKEY2:Bella Starr:Official Account\n\n# Or Key-Value blocks:\nUsername: user3\nPassword: pass3\n2FA: 2FAKEY3\nName: Clara\nBio: Daily content updates",
                height=180,
                key="batch_accounts_raw"
            )
            
            import importlib
            importlib.reload(account_login)
            parsed_batch = account_login.parse_bulk_accounts_text(batch_raw_text) if batch_raw_text else []
            
            # Read active profiles for duplicate detection
            existing_active_map = {}
            if os.path.exists("profiles.json"):
                try:
                    with open("profiles.json", "r") as pf:
                        for p in json.load(pf):
                            u = p.get("username", "").strip().lower()
                            if u:
                                existing_active_map[u] = p.get("id", "Active")
                except Exception:
                    pass
            
            new_accounts_count = 0
            existing_accounts_count = 0
            if parsed_batch:
                for acc in parsed_batch:
                    u = acc.get("username", "").strip().lower()
                    if u in existing_active_map:
                        existing_accounts_count += 1
                    else:
                        new_accounts_count += 1

                if existing_accounts_count > 0:
                    st.info(f":material/info: **{len(parsed_batch)} account(s) detected:** **{new_accounts_count} new** and **{existing_accounts_count} already registered** in `profiles.json`.")
                else:
                    st.success(f":material/check_circle: **{len(parsed_batch)} account(s) detected** ready for automated batch onboarding.")
                    
                with st.expander(f"Preview {len(parsed_batch)} Detected Accounts ({new_accounts_count} New, {existing_accounts_count} Already Active)", expanded=True):
                    preview_rows = []
                    for i, acc in enumerate(parsed_batch, 1):
                        u = acc.get("username", "").strip().lower()
                        is_active = u in existing_active_map
                        status_str = f"🟢 Active ({existing_active_map[u]})" if is_active else "🆕 New Profile"
                        preview_rows.append({
                            "#": i,
                            "Status": status_str,
                            "Username": f"@{acc.get('username')}",
                            "Password": "•" * len(acc.get("password", "")),
                            "2FA Key": f"{acc.get('two_factor')[:4]}...{acc.get('two_factor')[-4:]}" if len(acc.get("two_factor", "")) > 8 else acc.get("two_factor", ""),
                            "Display Name": acc.get("display_name") or "(Female Vault / Random)",
                            "Bio": (acc.get("bio")[:40] + "...") if len(acc.get("bio", "")) > 40 else (acc.get("bio") or "(Aesthetic Vault / Random)")
                        })
                    st.dataframe(preview_rows, use_container_width=True)
            else:
                st.info("Paste accounts into the text box above to preview the detected credentials and profile settings.")
                
            st.write("---")
            st.subheader(":material/tune: Multi-Bot Concurrency & Profile Customization")
            col_b1, col_b2 = st.columns([0.55, 0.45])
            
            with col_b1:
                batch_update_profile = st.checkbox("Auto-update Profile on login (Female Name, Bio & Website)", value=True, key="batch_update_profile")
                if batch_update_profile:
                    use_female_vault = st.checkbox(
                        "Enable Female Profile Vault (Randomizes from 35 female names & aesthetic bios)",
                        value=True,
                        key="batch_use_female_vault"
                    )
                    batch_website = st.text_input(
                        "Target Website Link on X",
                        value="",
                        placeholder="https://yourlink.com",
                        key="batch_website_input",
                        help="Link to populate in the X profile website field"
                    )
                    
                    import female_profile_vault
                    names_pool = female_profile_vault.load_female_names()
                    bios_pool = female_profile_vault.load_female_bios()
                    with st.expander(f":material/auto_awesome: View Female Names ({len(names_pool)}) & Aesthetic Bios ({len(bios_pool)}) Vault", expanded=False):
                        st.markdown("**Female Names Pool (Sample):**")
                        st.caption(", ".join(names_pool[:20]) + f", and {len(names_pool)-20} more...")
                        st.markdown("**Aesthetic Bios Pool (Sample):**")
                        for b in bios_pool[:4]:
                            st.caption(f"- `{b}`")
                            
                    batch_default_name = st.text_input(
                        "Fixed Manual Display Name (Optional)",
                        placeholder="Leave blank to use Female Names Vault randomizer",
                        help="Only fills if an account does not specify a name and you want a fixed name instead of random",
                        key="batch_default_name"
                    )
                    batch_default_bio = st.text_area(
                        "Fixed Manual Bio (Optional)",
                        placeholder="Leave blank to use Aesthetic Bios Vault randomizer",
                        help="Only fills if an account does not specify a bio and you want a fixed bio instead of random",
                        height=68,
                        key="batch_default_bio"
                    )
                else:
                    use_female_vault = False
                    batch_website = None
                    batch_default_name = None
                    batch_default_bio = None
                    
            with col_b2:
                batch_skip_existing = st.checkbox(
                    "Skip already registered accounts (Recommended)",
                    value=True,
                    key="batch_skip_existing",
                    help="Automatically skips accounts that are already registered in profiles.json without launching Chrome, preventing redundant logins and rate limits."
                )
                batch_concurrency = st.radio(
                    "Bot Concurrency Pipeline",
                    options=[1, 2],
                    format_func=lambda c: "1 Bot (Sequential - Ultra Stable)" if c == 1 else f"{c} Bots in Parallel (Fast)",
                    index=0,
                    key="batch_concurrency_radio",
                    help="Runs 1 bot sequentially (recommended for display :0 stability) or 2 bots concurrently with staggered launches"
                )
                batch_delay = st.slider(
                    "Pacing Cooldown between Logins (seconds)",
                    min_value=3,
                    max_value=60,
                    value=6,
                    step=1,
                    help="Cooldown interval before an individual bot worker picks up its next account",
                    key="batch_delay_slider"
                )
                st.info("Display Pipeline: Executes Native Google Chrome via Patchright on hardware GPU desktop display :0.")
                st.info("Community Seeding & In-Browser Joining: Automatically navigates to booster communities ('Free Trade (18+)' & 'Nude Trades (18+)'), accepts 18+ rules, and confirms membership directly inside the browser.")
                
            if batch_skip_existing and existing_accounts_count > 0:
                btn_caption = f":material/playlist_play: Start Batch Provisioning ({new_accounts_count} New Accounts, {existing_accounts_count} Skipped)"
            else:
                btn_caption = f":material/playlist_play: Start Batch Provisioning ({len(parsed_batch)} Accounts with {batch_concurrency} Bots)"

            start_batch_login = st.button(
                btn_caption,
                type="primary",
                use_container_width=True,
                disabled=len(parsed_batch) == 0 or (batch_skip_existing and new_accounts_count == 0),
                key="btn_start_batch_login"
            )
            if batch_skip_existing and len(parsed_batch) > 0 and new_accounts_count == 0:
                st.info(":material/check_circle: All pasted accounts are already active in `profiles.json`. Uncheck 'Skip already registered accounts' if you want to re-authenticate them.")
            
            if start_batch_login:
                st.subheader(":material/terminal: Batch Execution Stream")
                batch_progress = st.progress(0.0)
                batch_status_box = st.status(f"Starting batch login for {len(parsed_batch)} account(s) using {batch_concurrency} bots...", expanded=True)
                batch_log_placeholder = st.empty()
                batch_messages = []
                
                def batch_ui_logger(msg):
                    ts = time.strftime("%H:%M:%S")
                    fmsg = f"[{ts}] {msg}"
                    batch_messages.append(fmsg)
                    batch_status_box.write(fmsg)
                    batch_log_placeholder.text_area("Live Batch Output", value="\n".join(batch_messages), height=280)
                    
                def batch_ui_progress(curr, total, status_text):
                    prog_val = curr / total if total > 0 else 1.0
                    batch_progress.progress(prog_val)
                    batch_status_box.update(label=f"[{curr}/{total}] {status_text}", state="running")
                    
                try:
                    summary = account_login.batch_login_accounts(
                        accounts_list=parsed_batch,
                        default_name=batch_default_name if (batch_update_profile and batch_default_name) else None,
                        default_bio=batch_default_bio if (batch_update_profile and batch_default_bio) else None,
                        default_website=batch_website if batch_update_profile else None,
                        use_female_vault=use_female_vault if batch_update_profile else False,
                        update_profile=batch_update_profile,
                        concurrency=batch_concurrency,
                        delay_seconds=batch_delay,
                        skip_existing=batch_skip_existing,
                        log_fn=batch_ui_logger,
                        progress_fn=batch_ui_progress
                    )
                    batch_progress.progress(1.0)
                    
                    succ_cnt = summary.get("success_count", 0)
                    skip_cnt = summary.get("skipped_count", 0)
                    fail_cnt = summary.get("failed_count", 0)
                    
                    if fail_cnt == 0:
                        batch_status_box.update(label=f"Batch Complete: {succ_cnt} authenticated, {skip_cnt} skipped (already active).", state="complete", expanded=False)
                        st.success(f"SUCCESS: Completed {summary['total']} accounts ({succ_cnt} newly authenticated, {skip_cnt} already active).")
                    else:
                        batch_status_box.update(label=f"Batch Finished: {succ_cnt} succeeded, {skip_cnt} skipped, {fail_cnt} failed.", state="error", expanded=True)
                        st.warning(f"Batch completed with {fail_cnt} failure(s). Check logs above.")
                        
                    m1, m2, m3, m4 = st.columns(4)
                    m1.metric("Total in Batch", summary["total"])
                    m2.metric("Newly Authenticated", succ_cnt)
                    m3.metric("Skipped (Active)", skip_cnt)
                    m4.metric("Failed", fail_cnt)
                    
                    if summary.get("successful"):
                        st.write("**:material/check_circle: Newly Authenticated Accounts:**")
                        st.dataframe(summary["successful"], use_container_width=True)
                        
                    if summary.get("skipped"):
                        with st.expander(f":material/skip_next: Skipped Active Accounts ({skip_cnt})", expanded=False):
                            st.dataframe(summary["skipped"], use_container_width=True)
                        
                    if summary.get("failed"):
                        st.write("**:material/error: Failed Accounts:**")
                        st.dataframe(summary["failed"], use_container_width=True)
                        
                    if st.button(":material/arrow_forward: View in Manage Accounts", key="btn_view_manage_batch", use_container_width=True):
                        st.session_state.current_page = "Manage Accounts"
                        st.rerun()
                except Exception as b_exc:
                    import traceback
                    tb = traceback.format_exc()
                    err_msg = str(b_exc).strip() or type(b_exc).__name__
                    batch_status_box.update(label=f"Batch halted: {err_msg}", state="error", expanded=True)
                    st.error(f"Error during batch execution: {err_msg}")
                    st.code(tb, language="text")

    elif _ac_active_tab == _ac_tabs[2]:
        st.subheader(":material/smart_toy: Automated Account Creator (HeroSMS / Manual Phone)")
        st.write("Autonomous Twitter / X account provisioner. Choose between fully automated HeroSMS number rental OR supply your own phone number. The bot executes registration via Join Flow with Native Google Chrome via Patchright on display :0, waits for the SMS PIN, extracts session tokens, seeds default booster communities, and auto-syncs the new account to the Oracle VM.")

        st.divider()

        # Initialize blueprint state if missing
        if "creator_blueprint" not in st.session_state or not st.session_state.creator_blueprint:
            st.session_state.creator_blueprint = account_creator.generate_random_profile()
        if "creator_acc_id" not in st.session_state or not st.session_state.creator_acc_id:
            st.session_state.creator_acc_id = account_creator.get_next_account_id()

        bp = st.session_state.get("creator_blueprint") or account_creator.generate_random_profile()
        curr_creator_id = st.session_state.get("creator_acc_id") or account_creator.get_next_account_id()

        col_cfg1, col_cfg2 = st.columns([0.6, 0.4])

        with col_cfg1:
            st.subheader(":material/badge: Account Blueprint")
            c_id, c_name = st.columns(2)
            target_id = c_id.text_input("Profile ID", value=curr_creator_id, help="Identifier used in profiles.json and user_data directory.", key="hero_acc_id_input")
            target_name = c_name.text_input("Full Name", value=bp.get("name", "Jessica Miller"), key="hero_name_input")

            c_user, c_pwd = st.columns(2)
            target_username = c_user.text_input("Handle / Username", value=bp.get("username", "jessica_m102"), key="hero_username_input")
            target_password = c_pwd.text_input("Password", value=bp.get("password", "XPromo_Pass!8"), type="password", key="hero_password_input")

            c_b1, c_b2, c_b3 = st.columns(3)
            b_month = c_b1.text_input("Birth Month", value=bp.get("birth_month", "5"), disabled=True, key="hero_birth_month_input")
            b_day = c_b2.text_input("Birth Day", value=bp.get("birth_day", "14"), disabled=True, key="hero_birth_day_input")
            b_year = c_b3.text_input("Birth Year (18+)", value=bp.get("birth_year", "1999"), disabled=True, key="hero_birth_year_input")

            target_auto_bio = st.text_area("Profile Bio", value=bp.get("bio", "soft spoken 18yo college girl ♡ your favorite distraction ↓"), height=75, help="Bio that will be populated on Twitter during onboarding or via profile settings.", key="hero_bio_input")
            target_auto_website = st.text_input("Website URL", value=bp.get("website", ""), placeholder="https://yourlink.com", help="Website link attached to profile.", key="hero_website_url_input")

        with col_cfg2:
            st.subheader(":material/settings_suggest: Phone Number Source")

            # ── NEW: Phone source toggle ──────────────────────────────────────────
            phone_source = st.radio(
                "Phone Number Source",
                options=[":material/smart_toy: HeroSMS (Automatic Rental)", ":material/dialpad: Manual Phone Number (Enter Yourself)"],
                index=0,
                horizontal=False,
                key="hero_phone_source_radio",
                help="HeroSMS automatically rents a fresh US number. Manual lets you enter your own number — the bot will pause and wait for you to type the PIN after Twitter sends the SMS."
            )
            use_manual_phone = "Manual" in phone_source

            if use_manual_phone:
                manual_phone_input = st.text_input(
                    "Your Phone Number (10 digits, US format)",
                    placeholder="e.g. 2015551234",
                    max_chars=15,
                    help="Enter your personal or virtual phone number. Twitter will send an SMS PIN to this number. The bot will pause and wait for you to enter the PIN below.",
                    key="hero_manual_phone_input"
                )
                st.info(":material/sms: After submitting the form, the bot will navigate to X, enter your number, and pause. When Twitter sends the PIN to your phone, enter it in the **PIN Entry** box that appears below.")
            else:
                manual_phone_input = None
                st.info("Pacing Rule: Strict minimum 20-second initial wait, then polling HeroSMS for up to 4 minutes (with auto-resends at 60s and 120s).")
                st.info("Service Target: Twitter / X (US virtual phone line).")

            st.info("Profile Setup: Automatically applies Display Name, Bio, and Website link directly via Twitter Settings.")
            st.info("Community Seeding: Automatically pre-populates Free Trade (18+) and Nude Trades (18+).")
            st.info(":material/cloud_sync: Oracle VM Sync: Account is automatically pushed to the Oracle VM after successful creation.")

            single_hero_engine = st.selectbox(
                "Browser Engine",
                [
                    "Google Chrome (Default)",
                    "Mozilla Firefox",
                    "Camoufox (Stealth Anti-Detect Firefox)",
                    "Opera Mini (Private Mobile)",
                    "Opera Desktop",
                    "Microsoft Edge",
                    "Brave Browser",
                    "WebKit / Safari Engine (Desktop)",
                    "Safari Mobile (Apple iPhone 15 Pro Max)",
                    "Google Chrome Mobile (Pixel 7)",
                    "Kiwi Mobile (Chromium 124 / Android)"
                ],
                index=0,
                key="single_hero_engine_sb"
            )
            single_hero_map = {
                "Google Chrome (Default)": "chrome",
                "Mozilla Firefox": "firefox",
                "Camoufox (Stealth Anti-Detect Firefox)": "camoufox",
                "Opera Mini (Private Mobile)": "opera_mini",
                "Opera Desktop": "opera",
                "Microsoft Edge": "msedge",
                "Brave Browser": "brave",
                "WebKit / Safari Engine (Desktop)": "webkit",
                "Safari Mobile (Apple iPhone 15 Pro Max)": "safari_mobile",
                "Google Chrome Mobile (Pixel 7)": "chrome_mobile",
                "Kiwi Mobile (Chromium 124 / Android)": "kiwi_mobile"
            }
            chosen_hero_engine = single_hero_map.get(single_hero_engine, "chrome")
            single_hero_incognito = st.checkbox(
                "Strict Incognito / Private Browsing Mode",
                value=True,
                help="Creates account in an isolated private/incognito window without persistent browser state.",
                key="single_hero_incognito_cb"
            )

        col_act1, col_act2 = st.columns([0.3, 0.7])
        if col_act1.button(":material/shuffle: Randomize Credentials", use_container_width=True):
            st.session_state.creator_blueprint = account_creator.generate_random_profile()
            st.session_state.creator_acc_id = account_creator.get_next_account_id()
            st.rerun()

        start_label = ":material/rocket_launch: Start Account Creation (Manual PIN)" if use_manual_phone else ":material/rocket_launch: Start Automated Account Creation"
        start_creation = col_act2.button(start_label, type="primary", use_container_width=True)

        st.divider()

        # ── STATE: manual PIN session (thread-safe shared dict) ───────────────────
        if "hero_manual_state" not in st.session_state:
            st.session_state.hero_manual_state = None

        if start_creation:
            if use_manual_phone and not (manual_phone_input or "").strip():
                st.error("Please enter a phone number before starting creation in Manual Phone mode.")
            else:
                # Clean up old captcha artifacts
                if os.path.exists(f"captcha_{target_id}.png"):
                    try: os.remove(f"captcha_{target_id}.png")
                    except Exception: pass

                import importlib
                import browser_manager
                importlib.reload(browser_manager)
                import account_creator
                importlib.reload(account_creator)

                if use_manual_phone:
                    # ── MANUAL PHONE: run in a background thread, block on PIN event ──
                    import threading
                    shared_state = {
                        "pin_event": threading.Event(),
                        "pin_value": None,
                        "result": None,
                        "error": None,
                        "running": True,
                        "logs": [],
                        "phone_sent": (manual_phone_input or "").strip(),
                        "awaiting_pin": False,
                        "account_id": target_id,
                    }
                    st.session_state.hero_manual_state = shared_state

                    def _bg_log(msg, _st=shared_state):
                        _st["logs"].append(f"[{time.strftime('%H:%M:%S')}] {msg}")
                        if "Waiting for PIN entry from UI" in msg or "SMS PIN dispatched" in msg:
                            _st["awaiting_pin"] = True

                    def _pin_callback(_st=shared_state):
                        _st["awaiting_pin"] = True
                        _st["pin_event"].wait(timeout=600)  # wait up to 10 minutes
                        return _st["pin_value"]

                    _t_id = target_id
                    _t_name = target_name
                    _t_user = target_username
                    _t_pwd = target_password
                    _t_bio = target_auto_bio
                    _t_web = target_auto_website
                    _t_eng = chosen_hero_engine
                    _t_inc = single_hero_incognito
                    _t_phone = (manual_phone_input or "").strip()

                    def _run_creation(_st=shared_state):
                        try:
                            result = account_creator.create_twitter_account(
                                custom_id=_t_id,
                                custom_name=_t_name,
                                custom_username=_t_user,
                                custom_password=_t_pwd,
                                bio=_t_bio,
                                website=_t_web,
                                log_fn=_bg_log,
                                browser_engine=_t_eng,
                                incognito=_t_inc,
                                manual_phone=_t_phone,
                                pin_callback=_pin_callback
                            )
                            _st["result"] = result
                        except Exception as e:
                            _st["error"] = str(e)
                        finally:
                            _st["running"] = False
                            _st["awaiting_pin"] = False

                    t = threading.Thread(target=_run_creation, daemon=True)
                    t.start()
                    st.rerun()

                else:
                    # ── HEROSMS: synchronous as before (runs in Streamlit's main thread) ──
                    st.subheader(":material/terminal: Execution Live Stream")
                    status_box = st.status(f"Starting account creation pipeline for [{target_id}]...", expanded=True)
                    log_placeholder = st.empty()
                    log_messages = []

                    def ui_logger(msg):
                        ts = time.strftime("%H:%M:%S")
                        formatted_msg = f"[{ts}] {msg}"
                        log_messages.append(formatted_msg)
                        status_box.write(formatted_msg)
                        log_placeholder.text_area("Live Output Log", value="\n".join(log_messages), height=260)

                    try:
                        with st.spinner("Automating HeroSMS rental and X registration..."):
                            created_profile = account_creator.create_twitter_account(
                                custom_id=target_id,
                                custom_name=target_name,
                                custom_username=target_username,
                                custom_password=target_password,
                                bio=target_auto_bio,
                                website=target_auto_website,
                                log_fn=ui_logger,
                                browser_engine=chosen_hero_engine,
                                incognito=single_hero_incognito
                            )

                        status_box.update(label=f"Account [{target_id}] successfully created and registered!", state="complete", expanded=False)
                        st.success(f"SUCCESS: Account [{target_id}] (@{created_profile['username']}) successfully created!")

                        st.subheader(":material/verified: Registered Account Summary")
                        r1, r2, r3, r4 = st.columns(4)
                        r1.metric("Profile ID", created_profile.get("id"))
                        r2.metric("Handle", f"@{created_profile.get('username')}")
                        r3.metric("Phone", created_profile.get("phone", "N/A"))
                        r4.metric("Session Token", "Captured" if created_profile.get("auth_token") else "Pending")

                        st.session_state.creator_blueprint = account_creator.generate_random_profile()
                        st.session_state.creator_acc_id = account_creator.get_next_account_id()

                        if st.button(":material/arrow_forward: View in Manage Accounts", key="btn_view_manage_auto", use_container_width=True):
                            st.session_state.current_page = "Manage Accounts"
                            st.rerun()

                    except Exception as exc:
                        status_box.update(label=f"Creation pipeline halted: {exc}", state="error", expanded=True)
                        st.error(f"Error during account creation: {exc}")
                        if os.path.exists(f"captcha_{target_id}.png"):
                            st.warning("Arkose Labs Captcha Challenge was detected:")
                            st.image(f"captcha_{target_id}.png", caption="Captcha Screen Capture", use_container_width=True)

        # ── MANUAL PHONE: live monitor while running ──────────────────────────────
        hm_state = st.session_state.get("hero_manual_state")
        if hm_state and (hm_state.get("running") or hm_state.get("result") or hm_state.get("error")):
            st.subheader(":material/terminal: Manual Phone Creation — Live Stream")
            hm_acc_id = hm_state.get("account_id", target_id)

            # Log terminal
            live_logs = hm_state.get("logs", [])
            st.text_area("Live Output Log", value="\n".join(live_logs), height=200, key="hero_manual_log_area", disabled=True)

            # Screenshot
            if os.path.exists(f"captcha_{hm_acc_id}.png"):
                st.image(f"captcha_{hm_acc_id}.png", caption="Live Browser Snapshot", use_container_width=True)

            # ── PIN ENTRY CARD ────────────────────────────────────────────────────
            if hm_state.get("awaiting_pin"):
                sent_to = hm_state.get("phone_sent", "your phone")
                st.warning(f":material/sms: **SMS PIN Sent!** Twitter dispatched a verification code to **`+1 {sent_to}`**.")
                st.markdown("**Enter the PIN you received below — the bot is paused and waiting:**")

                pin_col1, pin_col2, pin_col3 = st.columns([0.5, 0.3, 0.2])
                manual_pin_entry = pin_col1.text_input(
                    "6-Digit SMS PIN",
                    placeholder="e.g. 483920",
                    max_chars=10,
                    key="hero_manual_pin_entry_field"
                )
                if pin_col2.button(":material/send: Submit PIN", type="primary", use_container_width=True, key="btn_submit_hero_manual_pin"):
                    if manual_pin_entry.strip():
                        hm_state["pin_value"] = manual_pin_entry.strip()
                        hm_state["awaiting_pin"] = False
                        hm_state["pin_event"].set()
                        st.success(f"PIN submitted: {manual_pin_entry.strip()}. Bot resuming...")
                        st.rerun()
                    else:
                        st.error("Please enter the PIN first.")
                if pin_col3.button(":material/cancel: Cancel", use_container_width=True, key="btn_cancel_hero_manual_pin"):
                    hm_state["pin_value"] = ""
                    hm_state["running"] = False
                    hm_state["awaiting_pin"] = False
                    hm_state["pin_event"].set()
                    st.warning("Creation cancelled.")
                    st.rerun()

            elif hm_state.get("running"):
                st.info(":material/hourglass_top: Bot is running in background — submitting phone, handling Twitter flows...")
                time.sleep(3)
                st.rerun()

            # ── RESULT ───────────────────────────────────────────────────────────
            if hm_state.get("result"):
                created_profile = hm_state["result"]
                st.success(f"SUCCESS: Account [{created_profile.get('id')}] (@{created_profile.get('username')}) created and synced to Oracle VM!")
                st.subheader(":material/verified: Registered Account Summary")
                r1, r2, r3, r4 = st.columns(4)
                r1.metric("Profile ID", created_profile.get("id"))
                r2.metric("Handle", f"@{created_profile.get('username')}")
                r3.metric("Phone", created_profile.get("phone", "N/A"))
                r4.metric("Session Token", "Captured" if created_profile.get("auth_token") else "Pending")

                if st.button(":material/add_circle: Create Another Account", key="btn_hero_manual_reset"):
                    st.session_state.hero_manual_state = None
                    st.session_state.creator_blueprint = account_creator.generate_random_profile()
                    st.session_state.creator_acc_id = account_creator.get_next_account_id()
                    st.rerun()

            elif hm_state.get("error"):
                st.error(f"Creation failed: {hm_state['error']}")
                if os.path.exists(f"captcha_{hm_acc_id}.png"):
                    st.image(f"captcha_{hm_acc_id}.png", caption="Captcha Screen Capture", use_container_width=True)
                if st.button(":material/refresh: Dismiss & Retry", key="btn_hero_manual_clear_error"):
                    st.session_state.hero_manual_state = None
                    st.rerun()

    elif _ac_active_tab == _ac_tabs[3]:
        st.subheader(":material/mark_email_unread: Direct Email Account Creator (Manual Code Entry)")
        st.write("Provision Twitter / X accounts by simply inputting your email address. The automation initializes registration on display `:0`, and when the verification code is dispatched, it waits for you to type it in below (or directly into the browser) before completing the account setup.")

        if "direct_creator_blueprint" not in st.session_state:
            st.session_state.direct_creator_blueprint = account_creator.generate_random_profile()
        if "direct_creator_acc_id" not in st.session_state:
            st.session_state.direct_creator_acc_id = account_creator.get_next_account_id()

        dbp = st.session_state.direct_creator_blueprint

        col_d1, col_d2 = st.columns([0.55, 0.45])

        with col_d1:
            st.subheader(":material/badge: Target Email & Credentials")
            target_direct_email = st.text_input(
                "Email Address (Required)",
                value=st.session_state.get("last_input_direct_email", ""),
                placeholder="e.g. user@gmail.com, name@domain.com",
                help="The exact email address used to register on X / Twitter. No aliases or alterations are made.",
                key="direct_email_input_field"
            )

            target_direct_pwd = st.text_input(
                "Account Password",
                value=dbp.get("password", ""),
                placeholder="Leave blank to auto-generate",
                type="password",
                help="Password for account registration (auto-generated if left blank).",
                key="direct_email_pwd_input_field"
            )

            target_direct_id = st.text_input(
                "Profile ID",
                value=st.session_state.get("direct_creator_acc_id", account_creator.get_next_account_id()),
                help="Identifier stored in profiles.json and user_data directory.",
                key="direct_email_acc_id_field"
            )

            c_dn1, c_dn2 = st.columns(2)
            target_direct_name = c_dn1.text_input("Full Name", value=dbp.get("name", "Jessica Miller"), key="direct_email_name_field")
            target_direct_user = c_dn2.text_input("Desired Handle / Username", value=dbp.get("username", "jessica_m102"), key="direct_email_user_field")

            default_d_bio = dbp.get("bio", "")
            if not default_d_bio:
                try:
                    import female_profile_vault
                    default_d_bio = female_profile_vault.get_random_female_bio()
                except Exception:
                    default_d_bio = "Living life with positive vibes ✨ | DM open 💬"
            target_direct_bio = st.text_area("Profile Bio", value=default_d_bio, height=75, help="Bio populated during onboarding or profile edit.", key="direct_email_bio_field")

        with col_d2:
            st.subheader(":material/tune: Customization & Stealth Engine")
            use_d_vault = st.checkbox("Auto-pick Name & Bio from Female Vault", value=True, help="Picks from 35 curated female names and aesthetic bios.", key="direct_creator_vault_cb")
            attach_d_web = st.checkbox("Attach Website Link", value=True, help="Adds promotional link to profile website field.", key="direct_creator_attach_web_cb")
            promo_d_url = st.text_input("Website URL", value=dbp.get("website", ""), placeholder="https://yourlink.com", disabled=not attach_d_web, help="Website link attached to profile.", key="direct_creator_website_url_field")
            use_d_hero_fallback = st.checkbox("Auto-rent HeroSMS number if Twitter requests phone verification", value=False, help="If Twitter requires phone verification on web, automatically rent a fresh US number from HeroSMS.", key="direct_creator_hero_fallback_cb")

            direct_engine_choice = st.selectbox(
                "Browser Engine",
                [
                    "Google Chrome (Default)",
                    "Mozilla Firefox",
                    "Camoufox (Stealth Anti-Detect Firefox)",
                    "Opera Mini (Private Mobile)",
                    "Opera Desktop",
                    "Microsoft Edge",
                    "Brave Browser",
                    "WebKit / Safari Engine (Desktop)",
                    "Safari Mobile (Apple iPhone 15 Pro Max)",
                    "Google Chrome Mobile (Pixel 7)",
                    "Kiwi Mobile (Chromium 124 / Android)"
                ],
                index=0,
                key="direct_email_engine_sb"
            )
            engine_map = {
                "Google Chrome (Default)": "chrome",
                "Mozilla Firefox": "firefox",
                "Camoufox (Stealth Anti-Detect Firefox)": "camoufox",
                "Opera Mini (Private Mobile)": "opera_mini",
                "Opera Desktop": "opera",
                "Microsoft Edge": "msedge",
                "Brave Browser": "brave",
                "WebKit / Safari Engine (Desktop)": "webkit",
                "Safari Mobile (Apple iPhone 15 Pro Max)": "safari_mobile",
                "Google Chrome Mobile (Pixel 7)": "chrome_mobile",
                "Kiwi Mobile (Chromium 124 / Android)": "kiwi_mobile"
            }
            chosen_direct_engine = engine_map.get(direct_engine_choice, "chrome")
            direct_incognito = st.checkbox(
                "Strict Incognito / Private Browsing Mode",
                value=True,
                help="Creates account in an isolated private/incognito window without persistent browser state.",
                key="direct_email_incognito_cb"
            )
            st.info(f"**Configuration Active**:\n- Target Email: `{target_direct_email or '(enter email)'}`\n- Password: `{target_direct_pwd}`\n- Display `:0` (Hardware GPU Stealth Engine)\n- Code Prompt: Pauses execution and waits for user entry")

        col_dbtn1, col_dbtn2 = st.columns([0.35, 0.65])
        if col_dbtn1.button(":material/shuffle: Randomize Blueprint", key="btn_rand_direct_blueprint", use_container_width=True):
            st.session_state.direct_creator_blueprint = account_creator.generate_random_profile()
            st.session_state.direct_creator_acc_id = account_creator.get_next_account_id()
            st.rerun()

        start_direct_reg = col_dbtn2.button(":material/rocket_launch: Start Direct Email Registration", type="primary", key="btn_start_direct_reg", use_container_width=True)

        st.divider()

        if "direct_email_reg_session" not in st.session_state:
            st.session_state.direct_email_reg_session = None

        if start_direct_reg:
            if not target_direct_email or "@" not in target_direct_email.strip():
                st.error("Please enter a valid email address before starting account creation.")
            else:
                st.session_state.last_input_direct_email = target_direct_email.strip()
                import importlib
                import browser_manager
                importlib.reload(browser_manager)
                import account_creator_email
                importlib.reload(account_creator_email)

                session = account_creator_email.EmailRegistrationSession(
                    account_id=target_direct_id,
                    base_email=target_direct_email.strip(),
                    direct_email=target_direct_email.strip(),
                    strategy="direct",
                    custom_name=target_direct_name,
                    custom_username=target_direct_user,
                    custom_password=target_direct_pwd.strip() or None,
                    custom_bio=target_direct_bio,
                    custom_website=promo_d_url if attach_d_web else "",
                    auto_vault=use_d_vault,
                    use_herosms_fallback=use_d_hero_fallback,
                    use_cdp=False,
                    browser_engine=chosen_direct_engine,
                    incognito=direct_incognito,
                    log_fn=lambda msg: print(f"[{time.strftime('%H:%M:%S')}] {msg}")
                )
                session.start_background()
                st.session_state.direct_email_reg_session = session
                st.rerun()

        d_sess = st.session_state.direct_email_reg_session
        if d_sess is not None:
            st.subheader(":material/terminal: Execution Live Stream")
            d_status_state = "complete" if d_sess.status == "success" else ("error" if d_sess.status == "failed" else "running")
            d_status_box = st.status(f"Status: [{d_sess.status.upper()}] - {d_sess.status_detail}", expanded=True, state=d_status_state)

            if d_sess.status == "awaiting_code":
                st.warning(":material/mark_email_unread: Verification Code Sent by Twitter!")
                st.markdown(f"Twitter / X has dispatched a confirmation code to **`{d_sess.alias_email}`**.")
                st.markdown(f"**Please check your email and enter the code below to continue. The account will be provisioned with password `{target_direct_pwd}`:**")

                code_col1, code_col2, code_col3 = st.columns([0.5, 0.3, 0.2])
                user_direct_code = code_col1.text_input("Enter 6-Digit Verification Code", key="input_direct_vcode", placeholder="e.g. 583921", max_chars=10)

                if code_col2.button(":material/send: Submit Verification Code", type="primary", key="btn_direct_submit_vcode", use_container_width=True):
                    if user_direct_code.strip():
                        d_sess.provide_verification_code(user_direct_code.strip())
                        st.rerun()
                    else:
                        st.error("Please enter the verification code first.")

                if code_col3.button(":material/cancel: Cancel", key="btn_direct_cancel_vcode", use_container_width=True):
                    d_sess.cancel()
                    st.session_state.direct_email_reg_session = None
                    st.rerun()

                st.caption(":bulb: You can also type the code directly into the browser window on display :0. The bot will automatically detect it and continue!")

                if not user_direct_code.strip():
                    time.sleep(3)
                    if d_sess.status != "awaiting_code":
                        st.rerun()

            elif d_sess.status == "awaiting_phone":
                st.info(":material/phone_android: Twitter Platform Requirement: Phone Verification Step")
                st.markdown(f"Twitter JoinFlow accepted your email (**`{d_sess.alias_email}`**) and is requesting a phone number to complete web onboarding.")
                if st.button(":material/cancel: Dismiss / Cancel", key="btn_direct_cancel_phone_step", use_container_width=True):
                    d_sess.cancel()
                    st.session_state.direct_email_reg_session = None
                    st.rerun()

            elif d_sess.status in ["running", "completing"]:
                st.info(f"Bot working: {d_sess.status_detail}")
                time.sleep(2)
                st.rerun()

            elif d_sess.status == "success":
                st.success(f"SUCCESS: Account [{d_sess.account_id}] (@{d_sess.result_profile.get('username')}) created and registered!")
                r1, r2, r3, r4 = st.columns(4)
                r1.metric("Profile ID", d_sess.result_profile.get("id"))
                r2.metric("Handle", f"@{d_sess.result_profile.get('username')}")
                r3.metric("Email", d_sess.result_profile.get("email"))
                r4.metric("Password", d_sess.result_profile.get("password", ""))

                if st.button(":material/add_circle: Register Another Account", key="btn_direct_reset_sess"):
                    st.session_state.direct_email_reg_session = None
                    st.session_state.direct_creator_blueprint = account_creator.generate_random_profile()
                    st.session_state.direct_creator_acc_id = account_creator.get_next_account_id()
                    st.rerun()

            elif d_sess.status == "failed":
                st.error(f"Registration failed: {d_sess.error_message}")
                if st.button(":material/refresh: Dismiss & Retry", key="btn_direct_clear_failed_sess"):
                    st.session_state.direct_email_reg_session = None
                    st.rerun()

            if d_sess.last_screenshot and os.path.exists(d_sess.last_screenshot):
                st.image(d_sess.last_screenshot, caption=f"Live Browser Screen ({d_sess.status})", use_container_width=True)

    elif _ac_active_tab == _ac_tabs[4]:
        st.subheader(":material/alternate_email: Account Creator via Email Alias (Interactive Verification)")
        st.write("Provision Twitter / X accounts using email aliases that route directly into your primary Gmail inbox (e.g. Gmail Plus addressing or stealth dot tricks). Powered by the exact native Google Chrome stealth patch pipeline from Multi-Account Batch Onboarding on display :0 with hardware GPU rendering.")
        
        email_prov_mode = st.radio(
            "Provisioning Pipeline Mode",
            options=[":material/person: Single Account Creation", ":material/timer: Hourly Paced Batch Provisioning"],
            horizontal=True,
            key="email_prov_mode"
        )
        
        st.divider()
        
        if email_prov_mode == ":material/person: Single Account Creation":
            if "email_creator_blueprint" not in st.session_state:
                st.session_state.email_creator_blueprint = account_creator.generate_random_profile()
            if "email_creator_acc_id" not in st.session_state:
                st.session_state.email_creator_acc_id = account_creator.get_next_account_id()
                
            ebp = st.session_state.email_creator_blueprint
            
            col_e1, col_e2 = st.columns([0.55, 0.45])
            
            with col_e1:
                st.subheader(":material/badge: Alias & Blueprint Settings")
                base_email = st.text_input(
                    "Primary Base Gmail Address",
                    value=st.session_state.get("email_base_address", ""),
                    placeholder="e.g. your_email@gmail.com",
                    help="All verification emails sent to aliases will land in this inbox.",
                    key="input_base_email"
                )
                st.session_state.email_base_address = base_email
                
                strat_choice = st.radio(
                    "Email Alias Strategy",
                    options=["Gmail Plus Addressing (+tag)", "Gmail Dot Trick (d.avido...)", "Custom Alias"],
                    index=1,
                    horizontal=True,
                    help="Plus: user+tag@gmail.com. Dot Trick: stealthy period permutations (no plus sign) that Gmail delivers to the exact same inbox.",
                    key="email_strat_radio"
                )
                
                strat_key = "dot" if "Dot" in strat_choice else ("custom" if "Custom" in strat_choice else "plus")
                
                target_e_id = st.text_input(
                    "Profile ID",
                    value=st.session_state.get("email_creator_acc_id", account_creator.get_next_account_id()),
                    help="Identifier used in profiles.json and user_data directory.",
                    key="input_email_acc_id"
                )
                
                if strat_key == "custom":
                    custom_alias_val = st.text_input("Custom Email Alias", value=f"user+{target_e_id.replace(' ', '_')}@gmail.com")
                    active_alias = custom_alias_val.strip()
                else:
                    active_alias = email_alias_manager.get_or_create_alias_for_account(
                        target_e_id, base_email=base_email, strategy=strat_key
                    )
                    
                c_en1, c_en2 = st.columns(2)
                target_e_name = c_en1.text_input("Full Name", value=ebp.get("name", "Jessica Miller"), key="email_creator_name_input")
                target_e_user = c_en2.text_input("Desired Handle / Username", value=ebp.get("username", "jessica_m102"), key="email_creator_user_input")
                
                target_e_pwd = st.text_input("Password", value=ebp.get("password", "XPromo_Pass!8"), type="password", key="email_creator_pwd_input")

                default_bio = ebp.get("bio", "")
                if not default_bio:
                    try:
                        import female_profile_vault
                        default_bio = female_profile_vault.get_random_female_bio()
                    except Exception:
                        default_bio = "Living life with positive vibes ✨ | DM open 💬"
                target_e_bio = st.text_area("Profile Bio", value=default_bio, height=75, help="Bio that will be populated on Twitter during onboarding or via profile edit.", key="email_creator_bio_input")

            with col_e2:
                st.subheader(":material/mail: Live Alias Blueprint")
                st.success(f"**Target Email Alias:** `{active_alias}`")
                st.caption(f"↳ Forwarded/Delivered to primary inbox: **{base_email}**")
                
                st.subheader(":material/tune: Profile Customization & Stealth Stack")
                use_f_vault = st.checkbox("Auto-pick Name & Bio from Female Vault", value=True, help="Picks from 35 curated female names and aesthetic bios.", key="email_creator_vault_cb")
                attach_web = st.checkbox("Attach Website Link", value=True, help="Adds promotional link to profile website field.", key="email_creator_attach_web_cb")
                promo_url = st.text_input("Website URL", value=ebp.get("website", ""), placeholder="https://yourlink.com", disabled=not attach_web, help="Website link attached to profile.", key="email_creator_website_url_input")
                use_hero_fallback = st.checkbox("Auto-rent HeroSMS number if Twitter requests phone verification", value=False, help="If Twitter requires a phone number on web, the bot will automatically rent a fresh US number from HeroSMS and verify.", key="email_creator_hero_fallback_cb")
                
                single_email_engine = st.selectbox(
                    "Browser Engine",
                    [
                        "Google Chrome (Default)",
                        "Mozilla Firefox",
                        "Camoufox (Stealth Anti-Detect Firefox)",
                        "Opera Mini (Private Mobile)",
                        "Opera Desktop",
                        "Microsoft Edge",
                        "Brave Browser",
                        "WebKit / Safari Engine (Desktop)",
                        "Safari Mobile (Apple iPhone 15 Pro Max)",
                        "Google Chrome Mobile (Pixel 7)",
                        "Kiwi Mobile (Chromium 124 / Android)"
                    ],
                    index=0,
                    key="single_email_engine_sb"
                )
                single_email_map = {
                    "Google Chrome (Default)": "chrome",
                    "Mozilla Firefox": "firefox",
                    "Camoufox (Stealth Anti-Detect Firefox)": "camoufox",
                    "Opera Mini (Private Mobile)": "opera_mini",
                    "Opera Desktop": "opera",
                    "Microsoft Edge": "msedge",
                    "Brave Browser": "brave",
                    "WebKit / Safari Engine (Desktop)": "webkit",
                    "Safari Mobile (Apple iPhone 15 Pro Max)": "safari_mobile",
                    "Google Chrome Mobile (Pixel 7)": "chrome_mobile",
                    "Kiwi Mobile (Chromium 124 / Android)": "kiwi_mobile"
                }
                chosen_email_engine = single_email_map.get(single_email_engine, "chrome")
                single_email_incognito = st.checkbox(
                    "Strict Incognito / Private Browsing Mode",
                    value=True,
                    help="Creates account in an isolated private/incognito window without persistent browser state.",
                    key="single_email_incognito_cb"
                )
                st.info(f"**Stealth Engine Active**:\n- Engine: {single_email_engine}\n- Display `:0` (Hardware GPU)\n- Incognito Isolation: Active")
                
            col_btn1, col_btn2 = st.columns([0.35, 0.65])
            if col_btn1.button(":material/shuffle: Randomize Credentials", key="btn_rand_email", use_container_width=True):
                st.session_state.email_creator_blueprint = account_creator.generate_random_profile()
                st.session_state.email_creator_acc_id = account_creator.get_next_account_id()
                st.rerun()
                
            start_email_reg = col_btn2.button(":material/rocket_launch: Start Email Alias Registration", type="primary", key="btn_start_email_reg", use_container_width=True)
            
            st.divider()
            
            # Check active session in session_state
            if "email_reg_session" not in st.session_state:
                st.session_state.email_reg_session = None

            if start_email_reg:
                import importlib
                import browser_manager
                importlib.reload(browser_manager)
                import account_creator_email
                importlib.reload(account_creator_email)
                session = account_creator_email.EmailRegistrationSession(
                    account_id=target_e_id,
                    base_email=base_email,
                    strategy=strat_key,
                    custom_name=target_e_name,
                    custom_username=target_e_user,
                    custom_password=target_e_pwd,
                    custom_bio=target_e_bio,
                    custom_website=promo_url if attach_web else "",
                    auto_vault=use_f_vault,
                    use_herosms_fallback=use_hero_fallback,
                    use_cdp=(chosen_email_engine in ["chrome", "google-chrome"]),
                    browser_engine=chosen_email_engine,
                    incognito=single_email_incognito,
                    log_fn=lambda msg: print(f"[{time.strftime('%H:%M:%S')}] {msg}")
                )
                session.start_background()
                st.session_state.email_reg_session = session
                st.rerun()

            sess = st.session_state.email_reg_session
            if sess is not None:
                st.subheader(":material/terminal: Execution Live Stream")
                status_state = "complete" if sess.status == "success" else ("error" if sess.status == "failed" else "running")
                status_box = st.status(f"Status: [{sess.status.upper()}] - {sess.status_detail}", expanded=True, state=status_state)
                
                # Interactive verification code entry card
                if sess.status == "awaiting_code":
                    code_type = getattr(sess, "code_type", "email")
                    code_recipient = getattr(sess, "code_recipient", sess.alias_email)
                    if code_type == "sms":
                        st.warning(":material/sms: SMS Verification Code Sent!")
                        st.markdown(f"Twitter / X has dispatched a 6-digit confirmation code via SMS to your rented phone: **`{code_recipient}`** (HeroSMS).")
                        st.markdown("**If you see the incoming code on HeroSMS or in the logs, enter it below to finalize account creation:**")
                    else:
                        st.warning(":material/mark_email_unread: Email Verification Code Sent!")
                        st.markdown(f"Twitter / X has dispatched a 6-digit confirmation code to **`{sess.alias_email}`** (arriving in your **`{sess.base_email}`** inbox).")
                        st.markdown("**Please check your email inbox and enter the code below to finalize account creation:**")
                    
                    code_col1, code_col2, code_col3 = st.columns([0.5, 0.3, 0.2])
                    user_code_input = code_col1.text_input("6-Digit Verification Code", key="input_interactive_code", placeholder="e.g. 583921", max_chars=10)
                    
                    if code_col2.button(":material/send: Submit Verification Code", type="primary", key="btn_submit_verif_code", use_container_width=True):
                        if user_code_input.strip():
                            sess.provide_verification_code(user_code_input.strip())
                            st.rerun()
                        else:
                            st.error("Please enter the verification code first.")
                            
                    if code_col3.button(":material/cancel: Cancel", key="btn_cancel_verif", use_container_width=True):
                        sess.cancel()
                        st.session_state.email_reg_session = None
                        st.rerun()

                    if code_type == "sms":
                        st.caption(":material/smart_toy: Bot is monitoring HeroSMS autonomously in parallel. If HeroSMS receives the code, it will proceed automatically.")
                    else:
                        st.caption(":material/mark_email_read: Bot is monitoring your Gmail inbox via IMAP autonomously in parallel. When the code arrives, it will auto-extract and proceed immediately.")
                    
                    if not user_code_input.strip():
                        time.sleep(3)
                        if sess.status != "awaiting_code":
                            st.rerun()
                        
                elif sess.status == "awaiting_phone":
                    st.info(":material/phone_android: Twitter Platform Requirement: Phone Verification Step")
                    st.markdown(f"Twitter JoinFlow accepted your email alias (**`{sess.alias_email}`**) and is requesting a phone number to complete web onboarding.")
                    st.caption("You can observe the active Chrome session on display :0, or use HeroSMS for automated phone rentals.")
                    if st.button(":material/cancel: Dismiss / Cancel", key="btn_cancel_phone_step", use_container_width=True):
                        sess.cancel()
                        st.session_state.email_reg_session = None
                        st.rerun()

                elif sess.status in ["running", "completing"]:
                    st.info(f"Bot working: {sess.status_detail}")
                    time.sleep(2)
                    st.rerun()
                    
                elif sess.status == "success":
                    st.success(f"SUCCESS: Account [{sess.account_id}] (@{sess.result_profile.get('username')}) created and registered!")
                    r1, r2, r3, r4 = st.columns(4)
                    r1.metric("Profile ID", sess.result_profile.get("id"))
                    r2.metric("Handle", f"@{sess.result_profile.get('username')}")
                    r3.metric("Email Alias", sess.result_profile.get("email"))
                    r4.metric("Session Token", "Captured" if sess.result_profile.get("auth_token") else "Pending")
                    
                    if st.button(":material/add_circle: Register Another Account", key="btn_reset_email_sess"):
                        st.session_state.email_reg_session = None
                        st.session_state.email_creator_blueprint = account_creator.generate_random_profile()
                        st.session_state.email_creator_acc_id = account_creator.get_next_account_id()
                        st.rerun()
                        
                elif sess.status == "failed":
                    st.error(f"Registration failed: {sess.error_message}")
                    if st.button(":material/refresh: Dismiss & Retry", key="btn_clear_failed_sess"):
                        st.session_state.email_reg_session = None
                        st.rerun()
                        
                # Show screenshot if available
                if sess.last_screenshot and os.path.exists(sess.last_screenshot):
                    st.image(sess.last_screenshot, caption=f"Live Browser Screen ({sess.status})", use_container_width=True)
        else:
            render_batch_creator_ui(default_method="email_alias", key_prefix="batch_email_")

        # Stored Aliases Vault
        with st.expander(":material/list_alt: Stored Email Aliases Vault (`email_aliases.json`)"):
            all_aliases = email_alias_manager.load_aliases()
            if all_aliases:
                st.dataframe(
                    [
                        {
                            "Account ID": v.get("account_id", k),
                            "Email Alias": v.get("alias", ""),
                            "Base Email": v.get("base_email", ""),
                            "Strategy": v.get("strategy", ""),
                            "Created At": v.get("created_at", "")
                        }
                        for k, v in all_aliases.items()
                    ],
                    use_container_width=True
                )
            else:
                st.info("No email aliases registered yet.")

    elif _ac_active_tab == _ac_tabs[5]:
        st.subheader(":material/upload_file: Multi-Master Email Alias Hub & Vault")
        st.write("Manage your master mailboxes once in the vault, then upload pure, clean `.txt` files containing only raw email aliases. The bot automatically pairs aliases with their master mailboxes, shuffles among them, and enforces a strict 1-hour cooldown per master.")

        import multi_email_manager
        sched_tab = multi_email_manager.MultiMasterScheduler()
        vault_data = multi_email_manager.load_master_vault()
        s_data = sched_tab.get_summary()

        # SECTION 1: MASTER MAILBOX CREDENTIALS VAULT
        has_missing_pw = any(not bool(v.get("password")) for v in vault_data.values())
        with st.expander(":material/vpn_key: Master Mailbox Credentials Vault (`master_mailboxes.json`)", expanded=(len(vault_data) == 0 or has_missing_pw)):
            st.caption("Add your master email accounts here once with their IMAP App Passwords. Your `.txt` files will then only need plain email aliases with NO passwords!")

            c_vm1, c_vm2 = st.columns([0.55, 0.45])
            with c_vm1:
                st.markdown("**Add / Update Master Mailbox:**")
                with st.form(key="form_add_master_vault"):
                    v_email_inp = st.text_input("Master Email Address", placeholder="e.g. your_email@gmail.com", key="vault_email_add")
                    v_pass_inp = st.text_input("IMAP App Password (16-char for Gmail)", type="password", placeholder="e.g. abcd efgh ijkl mnop", key="vault_pass_add")
                    c_vh1, c_vh2 = st.columns(2)
                    v_host_inp = c_vh1.text_input("IMAP Server", value="imap.gmail.com", key="vault_host_add")
                    v_port_inp = c_vh2.number_input("Port", value=993, step=1, key="vault_port_add")
                    v_custom_doms = st.text_input("Custom Catch-All Domains (Optional, comma-separated)", placeholder="e.g. mybrand.com, promohub.org", help="Any alias under these domains will route to this master mailbox.", key="vault_doms_add")

                    submit_master_save = st.form_submit_button(":material/save: Save to Vault", use_container_width=True)
                    if submit_master_save:
                        if v_email_inp.strip() and v_pass_inp.strip():
                            dom_list = [d.strip() for d in v_custom_doms.split(",") if d.strip()]
                            multi_email_manager.add_master_to_vault(
                                v_email_inp.strip(), v_pass_inp.strip(), v_host_inp.strip(), v_port_inp, dom_list
                            )
                            sched_tab.sync_with_vault()
                            st.success(f"Saved {v_email_inp.strip()} to Master Vault!")
                            st.rerun()
                        else:
                            st.error("Please provide both Master Email and App Password.")

            with c_vm2:
                st.markdown("**Bulk Import Master Mailboxes:**")
                st.caption("Paste lines of `master@gmail.com:app_password` to save multiple masters at once:")
                bulk_masters_paste = st.text_area("Bulk Paste", placeholder="master1@gmail.com:app_pass_1\nmaster2@gmail.com:app_pass_2", height=120, key="vault_bulk_paste")
                if st.button(":material/playlist_add: Bulk Save Masters to Vault", key="btn_bulk_save_vault"):
                    added = 0
                    alias_lines = []
                    for line in bulk_masters_paste.splitlines():
                        line_clean = line.strip()
                        if not line_clean:
                            continue
                        if ":" in line_clean and "@" in line_clean:
                            parts = line_clean.split(":", 1)
                            em, pwd = parts[0].strip().lower(), parts[1].strip()
                            if "+" in em:
                                alias_lines.append(em)
                                base_em = em.split("+")[0] + "@" + em.split("@")[1]
                                if base_em not in vault_data:
                                    multi_email_manager.add_master_to_vault(base_em, "")
                            else:
                                if em and pwd:
                                    multi_email_manager.add_master_to_vault(em, pwd)
                                    added += 1
                        elif "@" in line_clean:
                            alias_lines.append(line_clean)

                    if alias_lines:
                        nm, na, unmatched = sched_tab.import_from_text("\n".join(alias_lines))
                        st.info(f"Notice: Detected {len(alias_lines)} email alias(es) (containing '+'). Automatically added them to the Pending Alias Queue!")

                    if added:
                        sched_tab.sync_with_vault()
                        st.success(f"Saved {added} master mailbox(es) to vault!")
                    st.rerun()

            st.divider()
            st.markdown(f"**Configured Master Mailboxes ({len(vault_data)} in Vault):**")
            if vault_data:
                for vm_email, vm_data in vault_data.items():
                    has_pwd = bool(vm_data.get("password"))
                    col_v1, col_v2, col_v3, col_v4 = st.columns([0.40, 0.30, 0.15, 0.15])
                    badge = "*App Password Saved*" if has_pwd else "**Missing App Password**"
                    col_v1.markdown(f"**{vm_email}** — {badge}")
                    doms_str = ", ".join(vm_data.get("custom_domains", [])) or "Gmail dots/plus"
                    col_v2.caption(f"Server: `{vm_data.get('imap_server', 'imap.gmail.com')}` | Domains: {doms_str}")
                    if col_v3.button("Test", key=f"test_vm_{vm_email}"):
                        ok, msg = multi_email_manager.test_imap_credentials(vm_email, vm_data.get("password", ""), vm_data.get("imap_server", "imap.gmail.com"), vm_data.get("imap_port", 993))
                        if ok: st.success(f"{vm_email}: {msg}")
                        else: st.error(f"{vm_email}: {msg}")
                    if col_v4.button("Delete", key=f"del_vm_{vm_email}"):
                        sched_tab.delete_master(vm_email)
                        st.success(f"Permanently deleted {vm_email} from vault and queue!")
                        st.rerun()

                    if not has_pwd:
                        with st.form(key=f"form_quick_pwd_{vm_email}"):
                            st.caption(f"Enter 16-character Google App Password for **{vm_email}** (Google Account -> Security -> 2-Step Verification -> App Passwords):")
                            c_p1, c_p2 = st.columns([0.75, 0.25])
                            quick_pwd = c_p1.text_input(
                                f"App Password for {vm_email}",
                                type="password",
                                placeholder="e.g. abcd efgh ijkl mnop",
                                label_visibility="collapsed",
                                key=f"pwd_fix_{vm_email}"
                            )
                            submit_quick = c_p2.form_submit_button("Save Password", use_container_width=True)
                            if submit_quick:
                                if quick_pwd.strip():
                                    multi_email_manager.update_master_password(vm_email, quick_pwd.strip())
                                    sched_tab.sync_with_vault()
                                    st.success(f"App Password permanently saved for {vm_email}!")
                                    st.rerun()
                                else:
                                    st.warning("Password cannot be empty.")
            else:
                st.info("No master mailboxes configured yet. Add your master email and app password above.")

        st.divider()

        # SECTION 2: IMPORT RAW EMAIL ALIASES (.TXT)
        st.markdown("#### Import Raw Email Aliases (.txt)")
        st.caption("Drop or paste your list of email aliases. **No passwords or special brackets required!** The bot automatically matches each alias to its corresponding master in your vault.")

        c_up1, c_up2 = st.columns([0.55, 0.45])
        with c_up1:
            up_f = st.file_uploader("Upload Aliases File (.txt)", type=["txt"], key="tab_multimaster_file_up")
            raw_text_paste = st.text_area(
                "Or Paste Aliases Directly (One per line)",
                height=150,
                placeholder="y.our_email@gmail.com\nyo.ur_email@gmail.com\nma.ster2@gmail.com\nmas.ter2@gmail.com",
                key="tab_multimaster_paste_area"
            )

            vault_master_options = ["Auto-Detect from Vault"] + list(vault_data.keys())
            fallback_choice = st.selectbox(
                "Fallback Master Mailbox (Used if domain cannot be auto-detected)",
                options=vault_master_options,
                index=0,
                key="tab_multimaster_fallback_sb"
            )
            actual_fallback = None if fallback_choice == "Auto-Detect from Vault" else fallback_choice

            col_act1, col_act2 = st.columns(2)
            if col_act1.button(":material/file_open: Import & Map Aliases", type="primary", use_container_width=True, key="btn_import_multi_txt"):
                content = ""
                if up_f is not None:
                    content = up_f.read().decode("utf-8", errors="ignore")
                elif raw_text_paste.strip():
                    content = raw_text_paste.strip()

                if content:
                    nm, na, unmatched = sched_tab.import_from_text(content, fallback_master=actual_fallback)
                    if unmatched:
                        st.warning(f"Imported {na} alias(es) across {nm} master(s). Notice: {len(unmatched)} aliases could not be matched: {', '.join(unmatched[:5])}{'...' if len(unmatched) > 5 else ''}")
                    else:
                        st.success(f"Successfully matched and imported {na} aliases across {nm} master mailbox(es)!")
                    st.rerun()
                else:
                    st.warning("Please upload a file or paste aliases first.")

            if os.path.exists("multi_email_state.json.bak"):
                if col_act2.button(":material/restore: Restore Aliases from Backup", type="secondary", use_container_width=True, key="btn_restore_multi_bak"):
                    ok, msg = sched_tab.restore_backup()
                    if ok:
                        st.success(msg)
                    else:
                        st.error(msg)
                    st.rerun()

            with st.expander(":material/warning: Queue Management & Danger Zone", expanded=False):
                st.caption("Clears pending aliases from the active queue. Completed history and master credentials remain safe.")
                chk_confirm_clear = st.checkbox("Confirm: I want to clear all pending aliases from the queue", key="chk_confirm_clear_queue")
                if st.button(":material/delete_forever: Clear Pending Aliases Queue", disabled=not chk_confirm_clear, type="secondary", key="btn_clear_multi_queue"):
                    sched_tab.clear_pending_aliases_only()
                    st.info("Pending aliases queue cleared. Master mailboxes and credentials remain intact.")
                    st.rerun()

        with c_up2:
            st.markdown("#### How Aliases Are Matched")
            st.info("""
* **Pure Gmail Dot Trick:**
  `y.our.email@gmail.com` $\\rightarrow$ stripped dots automatically pair with `youremail@gmail.com` in your vault.
* **Plus Addressing:**
  `master2+acc1@gmail.com` $\\rightarrow$ automatically pairs with `master2@gmail.com`.
* **Custom Catch-All Domains:**
  `sarah@mybrand.com` $\\rightarrow$ pairs with whichever master has `mybrand.com` linked in your vault.
* **100% Clean:** No passwords or syntax headers are ever needed in your `.txt` file!
            """)

        st.divider()

        # SECTION 3: DASHBOARD & COOLDOWN MONITOR
        col_dash_title, col_dash_reset = st.columns([0.70, 0.30])
        col_dash_title.markdown("#### Live Master Mailbox & Cooldown Dashboard")
        if col_dash_reset.button(":material/restart_alt: Reset Master Cooldowns", type="secondary", use_container_width=True, key="btn_reset_master_cooldowns_dash"):
            import batch_account_creator
            runner_instance = batch_account_creator.BatchAccountRunner.get_instance()
            sched_tab.reset_all_cooldowns()
            runner_instance.reset_cooldown()
            st.success("All master mailbox cooldowns have been reset to READY!")
            st.rerun()
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Total Master Inboxes", s_data["total_masters"])
        m2.metric("Pending Aliases", s_data["total_pending"])
        m3.metric("Successfully Created", s_data["total_completed"])
        m4.metric("Failed / Errors", s_data["total_failed"])

        if s_data["masters"]:
            st.dataframe(
                [
                    {
                        "Master Mailbox": m["master_email"],
                        "Pending Aliases": m["pending"],
                        "Completed": m["completed"],
                        "Last Used": m["last_used"],
                        "Cooldown Remaining": f"{m['cooldown_remaining_sec'] // 60}m {m['cooldown_remaining_sec'] % 60}s" if m['cooldown_remaining_sec'] > 0 else "Ready",
                        "Status": "READY" if m["is_ready"] else ("ON COOLDOWN" if m['cooldown_remaining_sec'] > 0 else "EMPTY / NO ALIASES")
                    }
                    for m in s_data["masters"]
                ],
                use_container_width=True
            )
        else:
            st.info("No master mailboxes currently loaded. Add your master accounts in the Vault above.")

        st.divider()
        # SECTION 4: EXECUTION ENGINE
        st.markdown("#### Automated Execution Engine")
        render_batch_creator_ui(default_method="multi_alias_file", key_prefix="batch_tab_multi_")

    elif _ac_active_tab == _ac_tabs[6]:
        st.subheader(":material/timer: Paced Batch Account Creator (Hourly Automation)")
        st.write("Autonomous multi-account provisioner with natural anti-detection pacing. Creates accounts at an hourly interval with randomized human jitter to safely build your bot network without triggering IP velocity traps or Arkose verification spikes.")
        st.divider()
        render_batch_creator_ui(default_method="herosms", key_prefix="batch_tab_")

    elif _ac_active_tab == _ac_tabs[7]:
        import subprocess
        import sys
        import run_tampermonkey_sequence

        st.subheader(":material/extension: Tampermonkey Laptop Sequential Runner")
        st.write(
            "Launches the **real browsers installed on your laptop** (not Playwright's browsers) in **Incognito / Private mode** "
            "one after another, controls `x_autonomous_laptop.user.js` with a per-browser timer on `http://127.0.0.1:8766`, "
            "and pushes created accounts to your **Oracle VM**."
        )
        st.info(
            "Make sure `x_autonomous_laptop.user.js` is installed in Tampermonkey in each browser and "
            "**Allow in Incognito / InPrivate / Private** is enabled in each browser's Extensions settings."
        )

        detected = run_tampermonkey_sequence.detect_installed_browsers()
        if not detected:
            st.error("No supported browsers (Chrome, Edge, Brave, Opera, Firefox) were detected on this laptop.")
        else:
            browser_keys = [b["key"] for b in detected]
            browser_labels = {b["key"]: b["label"] for b in detected}

            selected_browsers = st.multiselect(
                "Installed Laptop Browsers (Run Order)",
                options=browser_keys,
                default=browser_keys,
                format_func=lambda k: browser_labels.get(k, k),
                key="tm_seq_browsers",
            )

            c_tm1, c_tm2, c_tm3, c_tm_w = st.columns(4)
            tm_timeout = c_tm1.number_input("Timer per Browser (sec)", min_value=60, max_value=1800, value=300, step=30, key="tm_seq_timeout")
            tm_cooldown = c_tm2.number_input("Cooldown Between Browsers (sec)", min_value=0, max_value=600, value=15, step=5, key="tm_seq_cooldown")
            tm_cycles = c_tm3.number_input("Cycles", min_value=1, max_value=20, value=1, step=1, key="tm_seq_cycles")
            tm_wave_mins = c_tm_w.number_input("Wait Between Cycles (min)", min_value=0, max_value=1440, value=30, step=5, key="tm_seq_wave_mins")

            c_tm4, c_tm5 = st.columns(2)
            tm_push_oracle = c_tm4.checkbox("Push created accounts to Oracle VM", value=True, key="tm_seq_oracle")
            tm_start_sms = c_tm5.checkbox("Auto-start Telegram SMS Bridge (port 8765)", value=True, key="tm_seq_sms")

            _gcfg = {}
            if os.path.exists("global_config.json"):
                try:
                    with open("global_config.json", "r", encoding="utf-8") as _gf:
                        _gcfg = json.load(_gf) or {}
                except Exception:
                    _gcfg = {}
            _saved_tm_web = str(_gcfg.get("tampermonkey_website", "")).strip()

            c_web_in, c_web_btn = st.columns([0.78, 0.22])
            tm_website = c_web_in.text_input(
                "Profile Bio Website Link (saved across runs)",
                value=_saved_tm_web,
                placeholder="https://your-link.com",
                key="tm_seq_website",
            )
            if c_web_btn.button("Save Link", use_container_width=True, key="tm_seq_save_web"):
                _gcfg["tampermonkey_website"] = tm_website.strip()
                with open("global_config.json", "w", encoding="utf-8") as _gf:
                    json.dump(_gcfg, _gf, indent=4)
                st.success("Bio website link saved!")

            proc = st.session_state.get("tm_seq_proc")
            is_running = (proc is not None and proc.poll() is None) or run_tampermonkey_sequence.is_port_open("127.0.0.1", 8766)

            col_tm_start, col_tm_stop, col_tm_ref = st.columns([0.45, 0.35, 0.20])
            if col_tm_start.button(":material/play_arrow: Start Tampermonkey Sequence", type="primary", use_container_width=True, disabled=is_running or not selected_browsers, key="tm_seq_btn_start"):
                if tm_website.strip() != _saved_tm_web:
                    _gcfg["tampermonkey_website"] = tm_website.strip()
                    with open("global_config.json", "w", encoding="utf-8") as _gf:
                        json.dump(_gcfg, _gf, indent=4)
                cmd = [
                    sys.executable,
                    "-u",
                    "run_tampermonkey_sequence.py",
                    "--browsers",
                    ",".join(selected_browsers),
                    "--timeout",
                    str(int(tm_timeout)),
                    "--cooldown",
                    str(int(tm_cooldown)),
                    "--cycles",
                    str(int(tm_cycles)),
                    "--wave-interval",
                    str(int(tm_wave_mins)),
                ]
                if tm_website.strip():
                    cmd.extend(["--website", tm_website.strip()])
                if not tm_push_oracle:
                    cmd.append("--no-oracle")
                if tm_start_sms:
                    cmd.append("--start-sms-bridge")

                log_fh = open("tampermonkey_sequence.log", "w", encoding="utf-8")
                new_proc = subprocess.Popen(cmd, stdout=log_fh, stderr=subprocess.STDOUT)
                st.session_state["tm_seq_proc"] = new_proc
                st.success("Tampermonkey Sequential Runner started!")
                st.rerun()

            if col_tm_stop.button(":material/stop_circle: Stop Sequence", type="secondary", use_container_width=True, disabled=not is_running, key="tm_seq_btn_stop"):
                if proc is not None and proc.poll() is None:
                    proc.terminate()
                st.session_state["tm_seq_proc"] = None
                st.warning("Stop signal sent to Tampermonkey Sequential Runner.")
                st.rerun()

            if col_tm_ref.button(":material/refresh: Refresh Logs", use_container_width=True, key="tm_seq_btn_refresh"):
                st.rerun()

            if is_running:
                st.success("Status: **RUNNING** (Control Server active on `http://127.0.0.1:8766`)")
            else:
                st.caption("Status: **Idle**")

            if os.path.exists("tampermonkey_sequence.log"):
                try:
                    with open("tampermonkey_sequence.log", "r", encoding="utf-8", errors="replace") as lf:
                        lines = lf.readlines()
                    tail = "".join(lines[-40:])
                    st.code(tail or "(waiting for logs...)", language="text")
                except Exception as exc:
                    st.warning(f"Could not read tampermonkey_sequence.log: {exc}")
