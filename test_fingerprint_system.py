import os
import shutil
import hashlib
from playwright.sync_api import sync_playwright
import browser_manager
import fingerprint_manager

def get_page_fingerprint(page):
    """Evaluates and extracts active fingerprint signals seen by web scripts."""
    return page.evaluate("""() => {
        let webglVendor = 'N/A';
        let webglRenderer = 'N/A';
        try {
            const canvas = document.createElement('canvas');
            const gl = canvas.getContext('webgl') || canvas.getContext('experimental-webgl');
            if (gl) {
                const dbg = gl.getExtension('WEBGL_debug_renderer_info');
                if (dbg) {
                    webglVendor = gl.getParameter(dbg.UNMASKED_VENDOR_WEBGL);
                    webglRenderer = gl.getParameter(dbg.UNMASKED_RENDERER_WEBGL);
                }
            }
        } catch(e) {}

        // Canvas hash test
        let canvasHash = 'N/A';
        try {
            const c = document.createElement('canvas');
            c.width = 200;
            c.height = 50;
            const ctx = c.getContext('2d');
            ctx.textBaseline = 'top';
            ctx.font = '14px Arial';
            ctx.fillStyle = '#f60';
            ctx.fillRect(10, 10, 80, 30);
            ctx.fillStyle = '#069';
            ctx.fillText('FingerprintTest', 15, 15);
            canvasHash = c.toDataURL();
        } catch(e) {}

        return {
            webdriver: navigator.webdriver,
            platform: navigator.platform,
            userAgent: navigator.userAgent,
            hardwareConcurrency: navigator.hardwareConcurrency,
            deviceMemory: navigator.deviceMemory,
            screenWidth: screen.width,
            screenHeight: screen.height,
            webglVendor: webglVendor,
            webglRenderer: webglRenderer,
            canvasHash: canvasHash
        };
    }""")

def run_test():
    print("=" * 60)
    print("RUNNING FINGERPRINT VALIDATION TEST")
    print("=" * 60)
    
    test_dir_a = "./user_data/test_fp_account_A"
    test_dir_b = "./user_data/test_fp_account_B"
    
    shutil.rmtree(test_dir_a, ignore_errors=True)
    shutil.rmtree(test_dir_b, ignore_errors=True)
    
    try:
        with sync_playwright() as p:
            # 1. Launch Account A
            print("\n[Step 1] Launching Profile A...")
            ctx_a, eng_a = browser_manager.launch_browser_context(
                playwright_instance=p,
                engine="chrome",
                user_data_dir=test_dir_a,
                headless=True,
                log_fn=print
            )
            page_a = ctx_a.pages[0] if ctx_a.pages else ctx_a.new_page()
            page_a.goto("about:blank")
            fp_a_1 = get_page_fingerprint(page_a)
            ctx_a.close()
            
            print(f"Profile A (Run 1):")
            print(f"  UA:       {fp_a_1['userAgent'][:60]}...")
            print(f"  Platform: {fp_a_1['platform']}")
            print(f"  CPU/RAM:  {fp_a_1['hardwareConcurrency']} cores / {fp_a_1['deviceMemory']} GB")
            print(f"  Renderer: {fp_a_1['webglRenderer']}")
            print(f"  Canvas:   {hashlib.md5(fp_a_1['canvasHash'].encode()).hexdigest()}")

            # 2. Launch Account B
            print("\n[Step 2] Launching Profile B...")
            ctx_b, eng_b = browser_manager.launch_browser_context(
                playwright_instance=p,
                engine="chrome",
                user_data_dir=test_dir_b,
                headless=True,
                log_fn=print
            )
            page_b = ctx_b.pages[0] if ctx_b.pages else ctx_b.new_page()
            page_b.goto("about:blank")
            fp_b = get_page_fingerprint(page_b)
            ctx_b.close()
            
            print(f"Profile B:")
            print(f"  UA:       {fp_b['userAgent'][:60]}...")
            print(f"  Platform: {fp_b['platform']}")
            print(f"  CPU/RAM:  {fp_b['hardwareConcurrency']} cores / {fp_b['deviceMemory']} GB")
            print(f"  Renderer: {fp_b['webglRenderer']}")
            print(f"  Canvas:   {hashlib.md5(fp_b['canvasHash'].encode()).hexdigest()}")

            # 3. Re-launch Account A (Persistence test)
            print("\n[Step 3] Re-launching Profile A (Persistence test)...")
            ctx_a2, eng_a2 = browser_manager.launch_browser_context(
                playwright_instance=p,
                engine="chrome",
                user_data_dir=test_dir_a,
                headless=True,
                log_fn=print
            )
            page_a2 = ctx_a2.pages[0] if ctx_a2.pages else ctx_a2.new_page()
            page_a2.goto("about:blank")
            fp_a_2 = get_page_fingerprint(page_a2)
            ctx_a2.close()
            
            print(f"Profile A (Run 2):")
            print(f"  UA:       {fp_a_2['userAgent'][:60]}...")
            print(f"  Platform: {fp_a_2['platform']}")
            print(f"  CPU/RAM:  {fp_a_2['hardwareConcurrency']} cores / {fp_a_2['deviceMemory']} GB")
            print(f"  Renderer: {fp_a_2['webglRenderer']}")
            print(f"  Canvas:   {hashlib.md5(fp_a_2['canvasHash'].encode()).hexdigest()}")

        # Assertions
        print("\n" + "=" * 60)
        print("VERIFYING ASSERTIONS:")
        print("=" * 60)

        # A vs B Uniqueness
        canvas_a_hash = hashlib.md5(fp_a_1['canvasHash'].encode()).hexdigest()
        canvas_b_hash = hashlib.md5(fp_b['canvasHash'].encode()).hexdigest()
        
        diff_count = 0
        if fp_a_1['userAgent'] != fp_b['userAgent']: diff_count += 1
        if fp_a_1['webglRenderer'] != fp_b['webglRenderer']: diff_count += 1
        if fp_a_1['hardwareConcurrency'] != fp_b['hardwareConcurrency']: diff_count += 1
        if canvas_a_hash != canvas_b_hash: diff_count += 1
        
        print(f"1. Profile A vs B Uniqueness: {diff_count} differing vector(s) detected.")
        assert diff_count > 0, "Profiles A and B should not be identical!"
        print("   -> PASS: Profiles A and B have distinct fingerprints.")

        # A1 vs A2 Persistence
        canvas_a2_hash = hashlib.md5(fp_a_2['canvasHash'].encode()).hexdigest()
        assert fp_a_1['userAgent'] == fp_a_2['userAgent'], "Profile A UserAgent changed on relaunch!"
        assert fp_a_1['webglRenderer'] == fp_a_2['webglRenderer'], "Profile A Renderer changed on relaunch!"
        assert fp_a_1['hardwareConcurrency'] == fp_a_2['hardwareConcurrency'], "Profile A CPU cores changed on relaunch!"
        assert canvas_a_hash == canvas_a2_hash, "Profile A Canvas hash changed on relaunch!"
        print("2. Profile A Persistence: 100% identical across separate launches.")
        print("   -> PASS: Persistence verified.")

        # WebDriver flag
        assert fp_a_1['webdriver'] is None, "navigator.webdriver is not hidden!"
        print("3. Stealth navigator.webdriver: correctly undefined.")
        print("   -> PASS: Stealth verified.")

        print("\nALL FINGERPRINT TESTS PASSED SUCCESSFULLY!")

    finally:
        shutil.rmtree(test_dir_a, ignore_errors=True)
        shutil.rmtree(test_dir_b, ignore_errors=True)

if __name__ == "__main__":
    run_test()
