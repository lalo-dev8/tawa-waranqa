import streamlit as st

st.set_page_config(page_title="Tawa Waranqa", page_icon=":material/linear_scale:", layout="wide")

pages = [
    st.Page("pages/inicio.py", title="Inicio", icon=":material/home:", default=True),
    st.Page("pages/q2_top5.py", title="Q2 Top 5", icon=":material/format_list_numbered:"),
    st.Page("pages/q1_explorador.py", title="Q1 Explorador", icon=":material/search:"),
    st.Page("pages/q3_validacion.py", title="Q3 Validación", icon=":material/query_stats:"),
    st.Page("pages/metodologia.py", title="Metodología y limitaciones", icon=":material/menu_book:"),
]
st.navigation(pages).run()
