import re
with open("app.py", "r") as f:
    lines = f.readlines()

current_tab = None
for i, line in enumerate(lines):
    if "with tab" in line:
        current_tab = line.strip()
        print(f"\n[{i}] {current_tab}")
    elif "st.expander" in line:
        print(f"  [{i}] {line.strip()}")
    elif "st.header" in line or "st.subheader" in line:
        print(f"  [{i}] {line.strip()}")
