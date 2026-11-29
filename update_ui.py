import re

def update_ui():
    with open("app.py", "r", encoding="utf-8") as f:
        content = f.read()

    new_ui = """
        if "suspension_check_results" in st.session_state:
            st.write("**Suspension Check Results**")
            
            res_data = []
            for p_id, status in st.session_state.suspension_check_results:
                badge = status
                res_data.append({"Account": p_id, "Status": badge, "Details": status})
                
            import pandas as pd
            st.dataframe(pd.DataFrame(res_data), hide_index=True, use_container_width=True)
            
            suspended = [r for r in res_data if r["Status"] == "Suspended/Restricted"]
            if suspended:
                st.error(f"Total Suspended/Restricted Accounts: {len(suspended)}.")
"""

    pattern = re.compile(r'if "suspension_check_results" in st\.session_state:.*?st\.error\(f"Total Suspended/Restricted Accounts: \{len\(suspended\)\}\."\)', re.DOTALL)
    
    if pattern.search(content):
        content = pattern.sub(new_ui.strip(), content)
        with open("app.py", "w", encoding="utf-8") as f:
            f.write(content)
        print("Updated UI code!")
    else:
        print("UI block not found.")

if __name__ == "__main__":
    update_ui()
