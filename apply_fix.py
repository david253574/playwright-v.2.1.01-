import os
import glob

def process_file(filepath):
    with open(filepath, 'r') as f:
        content = f.read()

    original_content = content

    content = content.replace("Stealth().apply_stealth_sync(page)", "pass  # Stealth removed to fix Prelude crash")

    old_ignore = 'ignore_default_args=["--enable-automation"]'
    new_ignore = 'ignore_default_args=["--enable-automation"], permissions=["camera", "microphone"], user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"'
    content = content.replace(old_ignore, new_ignore)

    old_new_page = 'page = context.new_page()'
    new_new_page = """context.add_init_script("Object.defineProperty(navigator, 'webdriver', { get: () => undefined }); Object.defineProperty(navigator, 'platform', { get: () => 'Win32' }); Object.defineProperty(navigator, 'deviceMemory', { get: () => 8 }); Object.defineProperty(navigator, 'hardwareConcurrency', { get: () => 8 });")
            page = context.new_page()"""
    content = content.replace(old_new_page, new_new_page)

    if content != original_content:
        with open(filepath, 'w') as f:
            f.write(content)
        print(f"Patched {filepath}")

for filepath in glob.glob("*.py"):
    if filepath not in ["apply_fix.py", "test_stealth.py", "test_stealth_fixed.py"]:
        process_file(filepath)
print("Done patching.")
