import os
import glob

def process_file(filepath):
    with open(filepath, 'r') as f:
        content = f.read()

    original_content = content

    old_new_page = 'page = context.pages[0] if context.pages else context.new_page()'
    new_new_page = """context.add_init_script("Object.defineProperty(navigator, 'webdriver', { get: () => undefined }); Object.defineProperty(navigator, 'platform', { get: () => 'Win32' }); Object.defineProperty(navigator, 'deviceMemory', { get: () => 8 }); Object.defineProperty(navigator, 'hardwareConcurrency', { get: () => 8 });")
            page = context.pages[0] if context.pages else context.new_page()"""
    content = content.replace(old_new_page, new_new_page)

    if content != original_content:
        with open(filepath, 'w') as f:
            f.write(content)
        print(f"Patched {filepath}")

for filepath in glob.glob("*.py"):
    if filepath not in ["apply_fix.py", "apply_fix2.py", "test_stealth.py", "test_stealth_fixed.py"]:
        process_file(filepath)
print("Done patching.")
