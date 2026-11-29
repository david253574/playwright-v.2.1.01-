from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    browser = p.chromium.launch(args=["--disable-blink-features=AutomationControlled", "--enable-unsafe-webgpu", "--ignore-gpu-blocklist", "--enable-features=Vulkan", "--use-angle=swiftshader", "--use-vulkan=swiftshader", "--use-gl=swiftshader"])
    page = browser.new_page()
    page.set_content('<div><span>hello</span></div>')
    print(page.locator('span').is_visible(timeout=1000))
    browser.close()
