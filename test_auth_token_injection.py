import os
import time
from playwright.sync_api import sync_playwright

test_dir = "./user_data/test_account_cookie_6"
os.makedirs(test_dir, exist_ok=True)
auth_token = "fake_auth_token_12345"

print("Injecting cookie...")
with sync_playwright() as pw:
    b = pw.chromium.launch_persistent_context(
        user_data_dir=test_dir,
        headless=True,
        args=["--disable-blink-features=AutomationControlled", "--enable-unsafe-webgpu", "--ignore-gpu-blocklist", "--enable-features=Vulkan", "--use-angle=swiftshader", "--use-gl=swiftshader"]
    )
    
    # Adding expires!
    b.add_cookies([{"name": "auth_token", "value": auth_token, "domain": ".example.com", "path": "/", "secure": True, "expires": int(time.time()) + 31536000}])
    time.sleep(1)
    b.close()

print("Verifying cookie injection...")
with sync_playwright() as pw:
    b = pw.chromium.launch_persistent_context(
        user_data_dir=test_dir,
        headless=True,
        args=["--disable-blink-features=AutomationControlled", "--enable-unsafe-webgpu", "--ignore-gpu-blocklist", "--enable-features=Vulkan", "--use-angle=swiftshader", "--use-gl=swiftshader"]
    )
    cookies = b.cookies()
    b.close()

auth_cookies = [c for c in cookies if c['name'] == 'auth_token' and c['domain'] == '.example.com']
if auth_cookies and auth_cookies[0]['value'] == "fake_auth_token_12345":
    print("SUCCESS! The auth_token was successfully injected and persisted across sessions.")
else:
    print(f"FAILED! Cookies found: {cookies}")
