from playwright.sync_api import sync_playwright
from playwright_stealth import Stealth

user_data_dir = "./user_data/account_fixed"

with sync_playwright() as p:
    context = p.chromium.launch_persistent_context(
        user_data_dir=user_data_dir,
        executable_path="/usr/bin/google-chrome",
        headless=False,
        permissions=['camera', 'microphone'],
        user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        args=[
            "--disable-blink-features=AutomationControlled", "--enable-unsafe-webgpu", "--ignore-gpu-blocklist", "--enable-features=Vulkan", "--use-angle=swiftshader", "--use-vulkan=swiftshader", "--use-gl=swiftshader",
            "--disable-infobars",
            "--start-maximized"
        ],
        ignore_default_args=["--enable-automation"]
    )
    
    # Spoof Windows Platform & Device Specs
    context.add_init_script("""
        Object.defineProperty(navigator, 'webdriver', { get: () => undefined }); Object.defineProperty(navigator, 'gpu', { get: () => undefined });
        Object.defineProperty(navigator, 'platform', { get: () => 'Win32' });
        Object.defineProperty(navigator, 'deviceMemory', { get: () => 8 });
        Object.defineProperty(navigator, 'hardwareConcurrency', { get: () => 8 });
    """)

    page = context.pages[0] if context.pages else context.new_page()
    
    try:
        Stealth().apply_stealth_sync(page)
        print("Stealth applied successfully")
    except Exception as e:
        print("Stealth error:", e)

    print("Navigating to X signup...")
    page.goto("https://x.com/i/flow/signup")
    print("Browser is open on your screen! You can now test the signup flow.")
    
    # Keep browser open for 5 minutes so user can test
    page.wait_for_timeout(300000)
    
    context.close()
