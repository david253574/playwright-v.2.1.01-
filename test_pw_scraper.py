from playwright.sync_api import sync_playwright
import sys
import time

def scrape(username, user_data_dir=None):
    with sync_playwright() as p:
        if user_data_dir:
            browser = p.chromium.launch_persistent_context(
                user_data_dir=user_data_dir,
                headless=True
            )
            page = browser.pages[0] if browser.pages else browser.new_page()
        else:
            browser = p.chromium.launch(headless=True, args=["--disable-blink-features=AutomationControlled", "--enable-unsafe-webgpu", "--ignore-gpu-blocklist", "--enable-features=Vulkan", "--use-angle=swiftshader", "--use-vulkan=swiftshader", "--use-gl=swiftshader"])
            page = browser.new_page()
            
        try:
            page.goto(f"https://x.com/{username}", wait_until="domcontentloaded", timeout=15000)
            page.wait_for_selector('[data-testid="UserDescription"]', timeout=15000)
            bio = page.locator('[data-testid="UserDescription"]').inner_text()
            
            followers_text = "0"
            try:
                followers_text = page.locator('a[href$="/verified_followers"] span, a[href$="/followers"] span').first.inner_text()
            except: pass
            
            print(f"Bio: {bio}")
            print(f"Followers: {followers_text}")
        except Exception as e:
            print(f"Error: {e}")
            page.screenshot(path="test_scrape_error.png")
        finally:
            browser.close()

if __name__ == "__main__":
    scrape(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
