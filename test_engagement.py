from playwright.sync_api import sync_playwright
import sys

def scrape_engagement(username, user_data_dir):
    with sync_playwright() as p:
        browser = p.chromium.launch_persistent_context(user_data_dir, headless=True, args=["--disable-blink-features=AutomationControlled", "--enable-unsafe-webgpu", "--ignore-gpu-blocklist", "--enable-features=Vulkan", "--use-angle=swiftshader", "--use-vulkan=swiftshader", "--use-gl=swiftshader"])
        page = browser.pages[0] if browser.pages else browser.new_page()
        try:
            page.goto(f"https://x.com/{username}", wait_until="domcontentloaded", timeout=30000)
            page.wait_for_selector('[data-testid="tweet"]', timeout=20000)
            
            tweets = page.locator('[data-testid="tweet"]').all()[:3]
            recent_posts = []
            total_views = 0
            
            for t in tweets:
                text = t.inner_text()
                recent_posts.append(text[:100].replace('\n', ' '))
                # try to find views (usually in aria-label of the analytics button or similar)
            
            print(recent_posts)
            
        except Exception as e:
            print(f"Error: {e}")
        finally:
            browser.close()

if __name__ == "__main__":
    scrape_engagement(sys.argv[1], sys.argv[2])
