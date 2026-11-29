import os
import sys
import time
import json
import pyotp
from playwright.sync_api import sync_playwright
from playwright_stealth import Stealth

os.environ["DISPLAY"] = ":99"

def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)

def cleanup_profile_locks(user_data_dir):
    if not os.path.exists(user_data_dir):
        return
    for fname in ["SingletonLock", "SingletonSocket", "SingletonCookie"]:
        fpath = os.path.join(user_data_dir, fname)
        if os.path.lexists(fpath):
            try: os.remove(fpath)
            except Exception: pass

def test_login():
    username = "cxen2rjc"
    password = "Bgkhy2ei"
    two_factor = "V4A4IEOBEEECEH6P"
    user_data_dir = os.path.abspath("./user_data/account 25")
    
    log(f"Starting test login for @{username} into {user_data_dir}...")
    cleanup_profile_locks(user_data_dir)
    
    with sync_playwright() as p:
        args = [
            "--disable-blink-features=AutomationControlled",
            "--enable-unsafe-webgpu",
            "--ignore-gpu-blocklist",
            "--enable-features=Vulkan",
            "--use-angle=swiftshader",
            "--use-vulkan=swiftshader",
            "--use-gl=swiftshader",
            "--no-sandbox",
            "--disable-infobars",
            "--disable-features=Translate",
            "--disable-sync"
        ]
        context = p.chromium.launch_persistent_context(
            user_data_dir=user_data_dir,
            executable_path="/usr/bin/google-chrome-stable",
            headless=False,
            args=args,
            ignore_default_args=["--enable-automation"],
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            viewport={"width": 1440, "height": 900}
        )
        
        page = context.pages[0] if context.pages else context.new_page()
        Stealth().apply_stealth_sync(page)
        
        # Capture console messages
        page.on("console", lambda msg: log(f"Browser Console [{msg.type}]: {msg.text[:120]}"))
        page.on("pageerror", lambda err: log(f"Browser Error: {err}"))
        
        try:
            log("Navigating to https://x.com/login...")
            page.goto("https://x.com/login", wait_until="domcontentloaded", timeout=60000)
            
            # Poll for username input or dialog ready for up to 45 seconds
            log("Waiting for login dialog to load completely...")
            user_input = None
            for sec in range(45):
                time.sleep(1)
                
                # Check for username input
                inputs = page.locator('input[autocomplete="username"], input[name="text"], input[type="text"]')
                for i in range(inputs.count()):
                    inp = inputs.nth(i)
                    if inp.is_visible():
                        user_input = inp
                        break
                        
                if user_input:
                    log(f"Username input found after {sec+1}s!")
                    break
                    
                if sec in [5, 10, 20, 30, 40]:
                    page.screenshot(path=f"login_probe_{sec}s.png")
                    log(f"Probe screenshot taken at {sec}s (URL: {page.url})")
            
            if not user_input:
                page.screenshot(path="login_timeout.png")
                # Dump page content / dialog text
                body_snippet = page.inner_text("body")[:300]
                log(f"Failed to find username input. Body: {body_snippet}")
                return False
                
            page.screenshot(path="login_step1_ready.png")
            log("Typing username...")
            user_input.click(force=True)
            time.sleep(0.5)
            user_input.fill(username)
            time.sleep(1.0)
            
            # Click Continue / Next
            next_btn = page.locator('button:has-text("Continue"), button:has-text("Next"), div[role="button"]:has-text("Continue"), div[role="button"]:has-text("Next")').first
            next_btn.wait_for(state="visible", timeout=10000)
            time.sleep(0.5)
            next_btn.click()
            log("Clicked Continue/Next button. Waiting for password or verification screen...")
            
            # Wait for next step: password or phone challenge
            pwd_input = None
            for sec in range(25):
                time.sleep(1)
                p_loc = page.locator('input[name="password"], input[type="password"]').first
                if p_loc.is_visible():
                    pwd_input = p_loc
                    log(f"Password field visible after {sec+1}s!")
                    break
                # Check if unusual activity prompt
                unusual = page.locator('input[data-testid="ocfEnterTextTextInput"]').first
                if unusual.is_visible():
                    log(f"Unusual activity input visible after {sec+1}s!")
                    break
            
            page.screenshot(path="login_step2.png")
            log("Screenshot saved: login_step2.png")
            
            # If unusual activity prompt asks for phone or email or username
            body_text = page.inner_text("body")
            if "phone or username" in body_text.lower() or "enter your phone number" in body_text.lower():
                log("Prompt asking for phone/username confirmation. Filling username...")
                unusual = page.locator('input[data-testid="ocfEnterTextTextInput"], input[name="text"]').first
                unusual.fill(username)
                time.sleep(1.0)
                page.locator('button:has-text("Continue"), button:has-text("Next")').first.click()
                time.sleep(3.0)
                pwd_input = page.locator('input[name="password"], input[type="password"]').first
            
            if pwd_input and pwd_input.is_visible(timeout=10000):
                log("Entering password...")
                pwd_input.click(force=True)
                time.sleep(0.5)
                pwd_input.fill(password)
                time.sleep(1.0)
                
                login_btn = page.locator('button[data-testid="LoginForm_Login_Button"], button:has-text("Log in"), button:has-text("Continue"), div[role="button"]:has-text("Log in")').first
                login_btn.click()
                log("Submitted password. Waiting for 2FA or home screen...")
                time.sleep(5.0)
            
            page.screenshot(path="login_step3.png")
            log("Screenshot saved: login_step3.png")
            
            # Check for 2FA / TOTP prompt
            body_text = page.inner_text("body")
            log(f"Post-password body text: {body_text[:250].replace(chr(10), ' ')}")
            
            totp_input = page.locator('input[data-testid="ocfEnterTextTextInput"], input[name="text"], input[type="text"]').first
            if "code" in body_text.lower() or "two-factor" in body_text.lower() or "authenticator" in body_text.lower() or "confirmation" in body_text.lower() or totp_input.is_visible():
                totp = pyotp.TOTP(two_factor)
                current_code = totp.now()
                log(f"Detected 2FA prompt! Generating TOTP code: {current_code}")
                
                totp_input.wait_for(state="visible", timeout=10000)
                totp_input.click(force=True)
                time.sleep(0.3)
                totp_input.fill(current_code)
                time.sleep(1.0)
                
                submit_2fa = page.locator('button[data-testid="ocfEnterTextNextButton"], button:has-text("Next"), button:has-text("Continue"), button:has-text("Confirm"), button:has-text("Log in")').first
                submit_2fa.click()
                log("Submitted 2FA code. Waiting for dashboard...")
                time.sleep(6.0)
            
            page.screenshot(path="login_step4.png")
            log("Screenshot saved: login_step4.png")
            
            # Dismiss any popups or onboarding
            for _ in range(3):
                skip_btn = page.locator('button:has-text("Skip for now"), button:has-text("Maybe later"), button:has-text("Not now")').first
                if skip_btn.is_visible(timeout=3000):
                    log("Dismissing onboarding popup...")
                    skip_btn.click()
                    time.sleep(2.0)
                    
            page.screenshot(path="login_final.png")
            log(f"Final URL: {page.url}")
            
            # Check cookies
            cookies = context.cookies()
            auth_token = next((c["value"] for c in cookies if c["name"] == "auth_token"), None)
            ct0 = next((c["value"] for c in cookies if c["name"] == "ct0"), None)
            
            log(f"auth_token captured: {bool(auth_token)}")
            log(f"ct0 captured: {bool(ct0)}")
            
            return {
                "success": bool(auth_token),
                "auth_token": auth_token,
                "ct0": ct0,
                "url": page.url
            }
        finally:
            context.close()
            cleanup_profile_locks(user_data_dir)

if __name__ == "__main__":
    res = test_login()
    print("Result:", res)
