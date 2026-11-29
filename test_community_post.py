import json
import time
from playwright.sync_api import sync_playwright

def test():
    with open('profiles.json', 'r') as f:
        profiles = json.load(f)
    
    profile = next(p for p in profiles if p['id'] == 'account 20')
    
    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            user_data_dir=profile['user_data_dir'],
            headless=True
        )
        context.add_init_script("Object.defineProperty(navigator, 'webdriver', { get: () => undefined }); Object.defineProperty(navigator, 'gpu', { get: () => undefined }); Object.defineProperty(navigator, 'platform', { get: () => 'Win32' }); Object.defineProperty(navigator, 'deviceMemory', { get: () => 8 }); Object.defineProperty(navigator, 'hardwareConcurrency', { get: () => 8 });")
        page = context.new_page()
        
        page.goto("https://x.com/i/communities/1795790407137804473", wait_until="domcontentloaded")
        page.wait_for_selector('a[href="/i/communities/1795790407137804473/compose"]', timeout=20000)
        
        page.locator('a[href="/i/communities/1795790407137804473/compose"]').first.click()
        page.wait_for_selector('div[data-testid="tweetTextarea_0"]', timeout=10000)
        
        page.locator('div[data-testid="tweetTextarea_0"]').first.fill("test community post ignoring")
        
        time.sleep(2)
        
        post_btn = page.locator('button[data-testid="tweetButton"]')
        with page.expect_response(lambda response: "CreateTweet" in response.url, timeout=15000) as response_info:
            post_btn.click(force=True)
            
        print("CreateTweet Response Intercepted!")
        resp_text = response_info.value.text()
        print("Length:", len(resp_text))
        
        with open("createtweet_response.json", "w") as f:
            f.write(resp_text)
            
        import re
        match = re.search(r'"tweet_results"\s*:\s*\{.*?"rest_id"\s*:\s*"(\d+)"', resp_text)
        if match:
            print("Strict Match:", match.group(1))
        else:
            print("Strict Match Failed.")
            
        match2 = re.search(r'"rest_id"\s*:\s*"(\d+)"', resp_text)
        if match2:
            print("Loose Match:", match2.group(1))
            
        context.close()

if __name__ == "__main__":
    test()
