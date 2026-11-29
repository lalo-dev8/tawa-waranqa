from pathlib import Path

import streamlit as st

ASSETS = Path(__file__).parent / "assets"

st.set_page_config(page_title="Tawa Waranqa", page_icon=str(ASSETS / "favicon.png"), layout="wide")
st.logo(str(ASSETS / "logo_sidebar.png"), size="large", icon_image=str(ASSETS / "favicon.png"))
st.markdown(f"<style>{(ASSETS / 'style.css').read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)

pages = [
    st.Page("pages/inicio.py", title="Inicio", icon=":material/home:", default=True),
    st.Page("pages/q2_top5.py", title="Q2 Top 5", icon=":material/format_list_numbered:"),
    st.Page("pages/q1_explorador.py", title="Q1 Explorador", icon=":material/search:"),
    st.Page("pages/q3_validacion.py", title="Q3 Validación", icon=":material/query_stats:"),
    st.Page("pages/metodologia.py", title="Metodología y limitaciones", icon=":material/menu_book:"),
]
nav = st.navigation(pages)

st.markdown(
    """
    <div class="tw-header">
      <div class="tw-brand">Tawa Waranqa</div>
      <div class="tw-sub">Los 619 quipus del Open Khipu Repository frente al modelo de Huánuco (1549)</div>
      <div class="tw-weave"></div>
    </div>
    """,
    unsafe_allow_html=True,
)
st.sidebar.markdown(
    '<div class="tw-side-note"><b>Tawa waranqa</b>: "cuatro mil" en quechua, la unidad de 4,000 '
    "unidades domésticas de los chupaychu de Huánuco.</div>",
    unsafe_allow_html=True,
)

nav.run()
