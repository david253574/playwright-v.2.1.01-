import streamlit as st
import pandas as pd

if "select_all" not in st.session_state:
    st.session_state.select_all = False

if st.button("Toggle Select All"):
    st.session_state.select_all = not st.session_state.select_all
    if "my_editor" in st.session_state:
        del st.session_state["my_editor"]
    st.rerun()
    
df = pd.DataFrame([{"Select": st.session_state.select_all, "Name": f"Item {i}"} for i in range(5)])

edited = st.data_editor(df, key="my_editor")
st.write(edited)
