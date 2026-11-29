import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

from tawa import app_data as D
from tawa.search import search

st.title("Q1: explorador de patrones de posición, valor y color")
st.markdown(
    "Define valores objetivo y cuántos grupos consecutivos deben repartirlos. El buscador recorre los grupos de "
    "colgantes de todos los quipus, prueba todos los cortes en bloques contiguos y devuelve las ventanas cuyas sumas "
    "coinciden dentro de la tolerancia. Un campo vacío no es cero: las sumas con cuerdas rotas o sin valor se marcan "
    "como cota inferior."
)

groups = D.table("groups")
khipus = D.table("khipus").set_index("KHIPU_ID")


@st.cache_data(show_spinner="Buscando en todos los quipus...")
def run_search(targets: tuple, n_groups: int, tol: float, ordered: bool, only_lower: bool) -> pd.DataFrame:
    return search(groups, list(targets), n_groups, tol, ordered, only_lower)


with st.form("buscador"):
    c1, c2, c3 = st.columns([2, 1, 1])
    raw = c1.text_input("Valores objetivo (separados por coma)", "800, 580, 500")
    n_groups = c2.number_input("Grupos consecutivos", min_value=1, max_value=12, value=6)
    tol = c3.slider("Tolerancia (%)", 0, 25, 10) / 100
    c4, c5 = st.columns(2)
    ordered = c4.checkbox("Importa el orden de los bloques", value=False)
    only_lower = c5.checkbox("Solo se permite quedar por debajo si hay cuerdas rotas o sin valor", value=False)
    st.form_submit_button("Buscar", type="primary")

try:
    targets = tuple(float(x) for x in raw.replace(";", ",").split(",") if x.strip())
except ValueError:
    st.error("Escribe números separados por comas, por ejemplo 800, 580, 500.")
    st.stop()
if not targets or len(targets) > n_groups or len(targets) > 6:
    st.error("Necesitas entre 1 y 6 objetivos, y no más objetivos que grupos.")
    st.stop()

res = run_search(targets, int(n_groups), tol, ordered, only_lower)
st.write(f"**{len(res)} ventanas** en **{res['KHIPU_ID'].nunique() if len(res) else 0} quipus** cumplen el patrón.")

if len(res):
    res = res.assign(
        quipu=res["KHIPU_ID"].map(khipus["OKR_NUM"]),
        procedencia=res["KHIPU_ID"].map(khipus["PROVENANCE"]).replace("", "sin registro"),
    )
    show = res[["quipu", "procedencia", "ventana_inicio", "sumas_bloques", "objetivos", "error_max", "cota_inferior"]].rename(
        columns={"ventana_inicio": "primer grupo", "sumas_bloques": "sumas observadas", "error_max": "error máximo",
                 "cota_inferior": "con cota inferior"}
    )
    show["primer grupo"] = show["primer grupo"] + 1
    event = st.dataframe(show, hide_index=True, width="stretch", on_select="rerun", selection_mode="single-row",
                         column_config={"error máximo": st.column_config.NumberColumn(format="%.3f")})
    sel = event.selection.rows[0] if event and event.selection.rows else 0
    r = res.iloc[sel]
    analysis = {"bloques_local": [{"grupos": b, "suma": sm, "objetivo": ob} for b, sm, ob in
                                  zip(r["bloques"], r["suma_por_bloque"], r["objetivo_por_bloque"])]}
    st.caption("Selecciona una fila para dibujar ese quipu. Arrastra para desplazarte y usa la rueda para acercar.")
    D.draw(int(r["KHIPU_ID"]), analysis, title=f"{r['quipu']} · {r['procedencia']}", height=480, key="q1_draw")

st.divider()
st.header("Vistas globales")

tab1, tab2, tab3 = st.tabs(["Sumas de grupo", "Color en ventanas de 6 grupos", "Por procedencia"])
with tab1:
    g = groups[groups["sum_value"] > 0]
    fig = px.histogram(np.log10(g["sum_value"]), nbins=60, labels={"value": "log10(suma del grupo)"},
                       color_discrete_sequence=["#8a5a2b"])
    for v, name in [(np.log10(500), "500"), (np.log10(580), "580"), (np.log10(800), "800"), (np.log10(1880), "1,880")]:
        fig.add_vline(x=v, line_dash="dot", line_color="#2a6db3", annotation_text=name)
    fig.update_layout(showlegend=False, height=380, yaxis_title="grupos", plot_bgcolor="#fbf8f2")
    st.plotly_chart(fig, width="stretch")
    st.caption(f"{len(groups):,} grupos de colgantes. La mayoría suma menos de 100: los bloques de cientos que pide el "
               "modelo son raros, y por eso cualquier acercamiento hay que medirlo contra el azar.")
with tab2:
    rows = []
    for k, gk in groups[groups["n_cords"] > 0].sort_values(["KHIPU_ID", "ORDINAL"]).groupby("KHIPU_ID"):
        cols = gk["dominant_color"].tolist()
        for w in range(len(cols) - 5):
            win = [c for c in cols[w:w + 6] if c]
            if len(win) == 6:
                rows.append(len(set(win)))
    dist = pd.Series(rows).value_counts().sort_index()
    fig = px.bar(x=dist.index, y=dist.values, labels={"x": "colores dominantes distintos en 6 grupos", "y": "ventanas"},
                 color_discrete_sequence=["#8a5a2b"])
    fig.update_layout(height=360, plot_bgcolor="#fbf8f2")
    st.plotly_chart(fig, width="stretch")
    st.caption("Una ventana con un solo color dominante sugiere una unidad temática; muchas ventanas lo tienen, así que "
               "el color por sí solo no basta para identificar los seis grupos locales.")
with tab3:
    cand = D.table("candidates")
    cand = cand.assign(procedencia=cand["PROVENANCE"].replace("", "sin registro"))
    topprov = cand["procedencia"].value_counts().head(10).index
    fig = px.strip(cand[cand["procedencia"].isin(topprov)], x="procedencia", y="F", hover_name="OKR_NUM",
                   color_discrete_sequence=["#8a5a2b"])
    fig.update_layout(height=420, plot_bgcolor="#fbf8f2", yaxis_title="F (ajuste numérico al modelo)")
    st.plotly_chart(fig, width="stretch")
    s = D.summary()
    st.caption(
        "Ningún quipu del repositorio tiene procedencia registrada en Huánuco. Procedencias de sierra encontradas: "
        + ", ".join(sorted({f"{r['PROVENANCE'] or r['REGION']}" for r in s["procedencia"]["sierra"] if r["PROVENANCE"] or r["REGION"]}))
        + "."
    )
