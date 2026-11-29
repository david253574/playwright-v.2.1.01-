import glob

def process_file(filepath):
    with open(filepath, 'r') as f:
        content = f.read()

    original_content = content
    
    old_script = "Object.defineProperty(navigator, 'webdriver', { get: () => undefined });"
    new_script = "Object.defineProperty(navigator, 'webdriver', { get: () => undefined }); Object.defineProperty(navigator, 'gpu', { get: () => undefined });"
    
    content = content.replace(old_script, new_script)

    if content != original_content:
        with open(filepath, 'w') as f:
            f.write(content)
        print(f"Applied WebGPU fix to {filepath}")

for filepath in glob.glob("*.py"):
    if filepath not in ["apply_fix.py", "apply_fix2.py", "apply_gpu_fix.py", "test_stealth.py"]:
        process_file(filepath)
print("GPU Patch complete.")
