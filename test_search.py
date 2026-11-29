from playwright.sync_api import sync_playwright
import sys
import time

def scrape_search(query, user_data_dir, max_results=5):
    with sync_playwright() as p:
        browser = p.chromium.launch_persistent_context(
            user_data_dir=user_data_dir,
            headless=True
        )
        page = browser.pages[0] if browser.pages else browser.new_page()
        try:
            # Go to X search
            encoded_query = query.replace('#', '%23').replace(' ', '%20')
            url = f"https://x.com/search?q={encoded_query}&src=typed_query&f=user" # search users tab
            print(f"Navigating to {url}")
            page.goto(url, wait_until="domcontentloaded", timeout=30000)
            page.wait_for_selector('[data-testid="UserCell"]', timeout=20000)
            
            usernames = set()
            scrolls = 0
            while len(usernames) < max_results and scrolls < 3:
                cells = page.locator('[data-testid="UserCell"]').all()
                for cell in cells:
                    try:
                        # Extract the @username part
                        links = cell.locator('a[role="link"]').all()
                        for link in links:
                            href = link.get_attribute("href")
                            if href and not href.startswith('/search'):
                                username = href.strip('/')
                                if username not in usernames:
                                    usernames.add(username)
                                    print(f"Found: {username}")
                    except: pass
                
                if len(usernames) >= max_results: break
                page.mouse.wheel(0, 1500)
                time.sleep(2)
                scrolls += 1
                
            return list(usernames)[:max_results]
        except Exception as e:
            print(f"Error: {e}")
            return []
        finally:
            browser.close()

if __name__ == "__main__":
    scrape_search(sys.argv[1], sys.argv[2])
