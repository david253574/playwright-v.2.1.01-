"""
threads_engine.diagnostic_audit
-------------------------------
Live stealth diagnostic audit testing the threads_engine browser context
against standard detection scanners:
1. bot.sannysoft.com (WebDriver, Chrome, Permissions, WebGL, Plugins)
2. httpbin.org/headers (Client Hints, User-Agent, Host alignment)
"""

import asyncio
import os
import sys

# Ensure workspace root is in path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from threads_engine.config import ThreadsEngineConfig
from threads_engine.browser.launcher import ThreadsBrowserFactory


async def run_diagnostic_audit():
    print("=" * 60)
    print("  THREADS ENGINE - LIVE STEALTH DIAGNOSTIC AUDIT")
    print("=" * 60)

    # Use display :0 if available
    if "DISPLAY" not in os.environ:
        os.environ["DISPLAY"] = ":0"

    config = ThreadsEngineConfig(headless=True)
    factory = ThreadsBrowserFactory(config)

    screenshot_dir = os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "storage"
    )
    os.makedirs(screenshot_dir, exist_ok=True)
    screenshot_path = os.path.join(screenshot_dir, "sannysoft_audit.png")

    print("\n[Phase 1] Launching stealth context via rebrowser-playwright...")
    context = await factory.launch(account_id="diagnostic_test")
    page = await factory.get_default_page()

    # 1. Inspect Client Headers on httpbin
    print("\n[Phase 2] Verifying Client Hints & User-Agent on httpbin.org/headers...")
    try:
        await page.goto("https://httpbin.org/headers", wait_until="domcontentloaded", timeout=15000)
        content = await page.inner_text("body")
        print("  Received Headers:")
        for line in content.strip().split("\n"):
            if any(k in line.lower() for k in ["sec-ch-ua", "user-agent", "platform"]):
                print(f"    {line.strip()}")
    except Exception as e:
        print(f"  Warning querying httpbin: {e}")

    # 2. Run bot.sannysoft.com
    print("\n[Phase 3] Navigating to https://bot.sannysoft.com/ ...")
    try:
        await page.goto("https://bot.sannysoft.com/", wait_until="networkidle", timeout=30000)
        await asyncio.sleep(2)  # Allow background JS tests to resolve

        # Capture screenshot
        await page.screenshot(path=screenshot_path, full_page=True)
        print(f"  Screenshot saved to: {screenshot_path}")

        # Extract test table results
        results = await page.evaluate('''() => {
            const rows = document.querySelectorAll('table tr');
            const data = [];
            for (const row of rows) {
                const cols = row.querySelectorAll('td, th');
                if (cols.length >= 2) {
                    const name = cols[0].innerText.trim();
                    const val = cols[1].innerText.trim();
                    const isFailed = cols[1].classList.contains('result-failed') || 
                                     cols[1].style.backgroundColor.includes('red') ||
                                     cols[1].getAttribute('class') === 'failed';
                    data.push({ name, val, isFailed });
                }
            }
            return data;
        }''')

        print("\n  Sannysoft Test Table Evaluation:")
        passed_count = 0
        failed_count = 0
        for item in results:
            name, val, is_failed = item["name"], item["val"], item["isFailed"]
            # Clean up display string
            val_clean = val.replace("\n", " ").strip()
            if len(val_clean) > 60:
                val_clean = val_clean[:57] + "..."

            status_mark = "❌ FAIL" if is_failed else "✓ PASS"
            if is_failed:
                failed_count += 1
            else:
                passed_count += 1

            print(f"    [{status_mark}] {name:32} : {val_clean}")

        print(f"\n  Summary: {passed_count} Passed, {failed_count} Failed")

    except Exception as e:
        print(f"  Error running Sannysoft test: {e}")

    # 3. Direct Runtime Feature Audit
    print("\n[Phase 4] Inspecting Internal DOM & Runtime State...")
    runtime_data = await page.evaluate('''() => {
        const gl = document.createElement('canvas').getContext('webgl');
        const dbg = gl.getExtension('WEBGL_debug_renderer_info');
        return {
            webdriver: navigator.webdriver,
            plugins_length: navigator.plugins.length,
            languages: navigator.languages,
            platform: navigator.platform,
            hardwareConcurrency: navigator.hardwareConcurrency,
            deviceMemory: navigator.deviceMemory,
            webgl_vendor: dbg ? gl.getParameter(dbg.UNMASKED_VENDOR_WEBGL) : null,
            webgl_renderer: dbg ? gl.getParameter(dbg.UNMASKED_RENDERER_WEBGL) : null,
            to_string_webdriver: Object.getOwnPropertyDescriptor(navigator, 'webdriver'),
            to_string_get_parameter: WebGLRenderingContext.prototype.getParameter.toString(),
        };
    }''')

    for k, v in runtime_data.items():
        print(f"    {k:26}: {v}")

    await factory.close()
    print("\n" + "=" * 60)
    print("  STEALTH DIAGNOSTIC AUDIT COMPLETE")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(run_diagnostic_audit())
