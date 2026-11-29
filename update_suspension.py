import re

def update_app():
    with open("app.py", "r", encoding="utf-8") as f:
        content = f.read()

    new_func = """
def check_suspension_status(profile):
    \"\"\"Checks if an account is suspended.\"\"\"
    user_data_dir = profile.get("user_data_dir")
    with sync_playwright() as p:
        if is_session_locked(user_data_dir):
            return "Locked (Skipped)"
            
        context = None
        try:
            context = p.chromium.launch_persistent_context(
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
            page = context.new_page()
            try:
                import json, os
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

            pass  # Stealth removed to fix Prelude crash
            
            try:
                page.goto("https://x.com/home", wait_until="domcontentloaded", timeout=45000)
            except Exception:
                pass
                
            time.sleep(random.uniform(4.0, 6.0))
            
            url = page.url.lower()
            if "login" in url or "logout" in url:
                return "Logged Out"
            
            content_lower = page.content().lower()
            
            is_suspended = (
                page.locator('text="Account suspended"').count() > 0 or
                page.locator('text="Your account is suspended"').count() > 0 or
                page.locator('text="This account is suspended"').count() > 0 or
                page.locator('text="permanently suspended"').count() > 0 or
                page.locator('text="temporarily restricted"').count() > 0 or
                page.locator('text="has been suspended"').count() > 0 or
                page.locator('text="Caution: This account is temporarily restricted"').count() > 0 or
                "account suspended" in content_lower or
                "permanently suspended" in content_lower or
                "temporarily restricted" in content_lower or
                "verify your account" in content_lower
            )
            
            return "Suspended/Restricted" if is_suspended else "Active"
        except Exception as e:
            return f"Error: {e}"
        finally:
            if context:
                try: context.close()
                except: pass
"""

    pattern = re.compile(r'def check_suspension_status\(profile\):.*?finally:\n(?: +if context:\n(?: +try: context\.close\(\)\n(?: +except: pass\n\n?)?)?)?', re.DOTALL)
    
    if pattern.search(content):
        content = pattern.sub(new_func.strip() + "\n\n", content)
        with open("app.py", "w", encoding="utf-8") as f:
            f.write(content)
        print("Updated check_suspension_status!")
    else:
        print("Function not found.")

if __name__ == "__main__":
    update_app()
