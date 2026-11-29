import streamlit as st

if "pool_selections" not in st.session_state:
    st.session_state.pool_selections = {"acc1": []}

comm_names = ["CommA", "CommB", "CommC"]

st.write("Current pool selections:", st.session_state.pool_selections)

if st.button("Assign CommA"):
    pool = list(st.session_state.pool_selections.get("acc1", []))
    if "CommA" not in pool:
        pool.append("CommA")
        st.session_state.pool_selections["acc1"] = pool
        st.session_state["pool_acc1"] = pool
    st.rerun()

if st.button("Assign CommB"):
    pool = list(st.session_state.pool_selections.get("acc1", []))
    if "CommB" not in pool:
        pool.append("CommB")
        st.session_state.pool_selections["acc1"] = pool
        st.session_state["pool_acc1"] = pool
    st.rerun()

sel = st.multiselect(
    "Select",
    options=comm_names,
    default=st.session_state.pool_selections.get("acc1", []),
    key="pool_acc1"
)
st.session_state.pool_selections["acc1"] = sel
