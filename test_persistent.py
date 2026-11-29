from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    try:
        context = p.chromium.launch_persistent_context(
            user_data_dir="./chrome_profile_test",
            executable_path="/usr/bin/google-chrome-stable",
            headless=False,
            args=[
                "--disable-blink-features=AutomationControlled", "--enable-unsafe-webgpu", "--ignore-gpu-blocklist", "--enable-features=Vulkan", "--use-angle=swiftshader", "--use-vulkan=swiftshader", "--use-gl=swiftshader",
                "--disable-infobars",
                "--disable-features=Translate",
                "--disable-sync"
            ],
            ignore_default_args=["--enable-automation"], permissions=["camera", "microphone"], user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        )
        context.add_init_script("Object.defineProperty(navigator, 'webdriver', { get: () => undefined }); Object.defineProperty(navigator, 'gpu', { get: () => undefined }); Object.defineProperty(navigator, 'platform', { get: () => 'Win32' }); Object.defineProperty(navigator, 'deviceMemory', { get: () => 8 }); Object.defineProperty(navigator, 'hardwareConcurrency', { get: () => 8 });")
        page = context.new_page()
        print("Navigating...")
        page.goto("https://x.com/i/communities", wait_until="domcontentloaded", timeout=15000)
        print("Done")
    except Exception as e:
        print(f"Error: {e}")
    finally:
        if 'context' in locals():
            context.close()
