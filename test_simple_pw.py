from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.launch(headless=False, executable_path="/usr/bin/google-chrome-stable", args=["--disable-blink-features=AutomationControlled", "--enable-unsafe-webgpu", "--ignore-gpu-blocklist", "--enable-features=Vulkan", "--use-angle=swiftshader", "--use-vulkan=swiftshader", "--use-gl=swiftshader"])
    page = browser.new_page()
    print("Navigating...")
    page.goto("https://x.com/i/communities", wait_until="domcontentloaded", timeout=15000)
    print("Done")
    browser.close()
