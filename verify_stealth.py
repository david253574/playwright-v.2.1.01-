from playwright.sync_api import sync_playwright
import sys

def verify():
    with sync_playwright() as p:
        print("Launching persistent context...")
        context = p.chromium.launch_persistent_context(
            user_data_dir="./user_data/verify_stealth",
            channel="chrome",
            headless=True,
            args=["--disable-blink-features=AutomationControlled", "--enable-unsafe-webgpu", "--ignore-gpu-blocklist", "--enable-features=Vulkan", "--use-angle=swiftshader", "--use-vulkan=swiftshader", "--use-gl=swiftshader", "--disable-infobars"],
            ignore_default_args=["--enable-automation"],
            permissions=["camera", "microphone"],
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        )
        
        context.add_init_script("Object.defineProperty(navigator, 'webdriver', { get: () => undefined }); Object.defineProperty(navigator, 'gpu', { get: () => undefined }); Object.defineProperty(navigator, 'platform', { get: () => 'Win32' }); Object.defineProperty(navigator, 'deviceMemory', { get: () => 8 }); Object.defineProperty(navigator, 'hardwareConcurrency', { get: () => 8 });")
        
        page = context.new_page()
        page.goto("about:blank")
        
        print("\n--- JAVASCRIPT ENVIRONMENT TEST ---")
        
        webdriver = page.evaluate("navigator.webdriver")
        print(f"navigator.webdriver: {webdriver} (Expected: None)")
        
        platform = page.evaluate("navigator.platform")
        print(f"navigator.platform: {platform} (Expected: Win32)")
        
        ua = page.evaluate("navigator.userAgent")
        print(f"navigator.userAgent: {ua}")
        
        hardware = page.evaluate("navigator.hardwareConcurrency")
        print(f"navigator.hardwareConcurrency: {hardware} (Expected: 8)")
        
        memory = page.evaluate("navigator.deviceMemory")
        print(f"navigator.deviceMemory: {memory} (Expected: 8)")
        
        print("\n--- PERMISSION TEST ---")
        try:
            cam_state = page.evaluate("navigator.permissions.query({name: 'camera'}).then(res => res.state)")
            print(f"Camera permission state: {cam_state} (Expected: granted or prompt)")
        except Exception as e:
            print(f"Could not query camera: {e}")
            
        context.close()
        print("Test complete.")

if __name__ == "__main__":
    verify()
