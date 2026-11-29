import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from tawa import app_data as D

s = D.summary()
maxF = D.null_array("null_maxF")
cand = D.table("candidates")

st.title("Q3: ¿cómo sabemos que no es coincidencia?")
st.markdown(
    "Cada ajuste se compara contra lo que produce el azar con los mismos datos. Si reordenar las cuerdas de un quipu "
    "o inventar quipus con valores típicos produce ajustes igual de buenos, el parecido no es evidencia."
)

st.header("1. Corrección global: buscamos en todo el repositorio")
fig = go.Figure()
fig.add_histogram(x=maxF, nbinsx=30, marker_color="#c9b79c", name="mejor F por repetición del nulo")
fig.add_vline(x=s["mejor_F_observado"], line_color="#8a5a2b", line_width=3,
              annotation_text=f"mejor observado: {s['mejor_F_observado']:.2f}")
fig.add_vline(x=s["max_F_nulo_p95"], line_dash="dot", line_color="#2a6db3",
              annotation_text=f"umbral 95 %: {s['max_F_nulo_p95']:.2f}", annotation_position="top left")
fig.update_layout(height=360, plot_bgcolor="#fbf8f2", xaxis_title="F máximo entre todos los quipus", yaxis_title="repeticiones",
                  showlegend=False)
st.plotly_chart(fig, width="stretch")
st.markdown(
    f"En cada una de las **{s['global_reps']} repeticiones** se reordenan al azar las cuerdas de los "
    f"{s['n_quipus_con_6_grupos']} quipus (conservando el tamaño de los grupos) y se repite la búsqueda completa. "
    f"El mejor ajuste observado ({s['mejor_F_observado']:.2f}) queda por debajo de lo que el azar alcanza en la mayoría de "
    f"las repeticiones: **p de familia = {s['p_familia_mejor']:.2f}**."
)

st.subheader("Bandas de tolerancia")
bands = pd.DataFrame([
    {"banda": k, "quipus observados en la banda": v["quipus_observados"],
     "probabilidad de que algún quipu la alcance por azar": v["p_familia_algun_quipu"]}
    for k, v in s["bandas"].items()
])
st.dataframe(bands, hide_index=True, width="stretch",
             column_config={"probabilidad de que algún quipu la alcance por azar": st.column_config.NumberColumn(format="%.3f")})
st.caption(f"Mejor error local observado: {s['mejor_E_local_observado']:.1%}. Bajo el nulo, alcanzar la banda de 5 % en "
           "algún quipu es lo habitual; una coincidencia exacta sí sería rara, pero no aparece.")

st.subheader("p-valores por quipu y Benjamini-Hochberg")
c1, c2, c3 = st.columns(3)
c1.metric("Quipus con p de orden < 0.05", int((cand["p_orden"] < 0.05).sum()))
c2.metric("Esperados por azar (5 %)", f"{0.05 * len(cand):.0f}")
c3.metric("Con q de BH < 0.05", int((cand["q_bh"] < 0.05).sum()))
st.caption("Si no hubiera ninguna señal, alrededor del 5 % de los quipus tendría p < 0.05 solo por azar. "
           "El número observado no supera lo esperado por azar, y ningún q-valor de Benjamini-Hochberg baja de 0.05.")

st.header("2. Control positivo: el método encuentra el modelo cuando está")
pc = D.table("positive_control")
rates = pc.groupby(["fuente", "variante"]).agg(
    casos=("p_orden", "size"), deteccion_en_el_quipu=("detectado_local", "mean"), deteccion_global=("detectado_global", "mean"),
    p_mediano=("p_orden", "median")).reset_index()
st.dataframe(rates, hide_index=True, width="stretch", column_config={
    "deteccion_en_el_quipu": st.column_config.ProgressColumn("detección (p de orden < 0.05)", min_value=0, max_value=1, format="%.2f"),
    "deteccion_global": st.column_config.ProgressColumn("detección tras corrección global", min_value=0, max_value=1, format="%.2f"),
    "p_mediano": st.column_config.NumberColumn(format="%.4f")})
st.caption("Plantamos el modelo completo (bloque local en 2 + 2 + 2 grupos y bloque estatal en 1 + 1 + 1) en quipus reales "
           "y sintéticos, de forma exacta, con una cuerda rota (le faltan entre 5 y 24 unidades) y con una cuerda sin "
           "valor. Si el modelo estuviera en el repositorio, lo veríamos.")

st.header("3. Control negativo: el decodificador ingenuo")
neg = s["control_negativo"]
st.markdown(
    "Leer los nudos al revés (ordinal 1 = unidades, el grupo más cercano al cordón principal) cambia todos los valores. "
    "La versión anterior de este análisis, hecha con ese error, reportó que KH0504, KH0492 y KH0164 sumaban "
    "exactamente 1,880, el total de servicios locales. Con la lectura corregida sus totales son otros:"
)
tot = pd.DataFrame([{"quipu": k, **{m: D.fmt_int(v) for m, v in d.items()}} for k, d in neg["totales_quipus_1880"].items()])
st.dataframe(tot.rename(columns={"naive": "ingenuo", "corrected": "ordinal corregido", "positional": "posicional"}),
             hide_index=True, width="stretch")
st.caption("Nuestro decodificador ingenuo reproduce el síntoma (pierde las unidades: casi todos los valores de dos o más cifras "
           "terminan en 0), pero no el 1,880 exacto, porque no conservamos el código anterior. La lección se mantiene: ")
st.markdown(
    f"- Con el decodificador principal hay **{len(neg['ventanas_6_grupos_suma_1880']['principal'])}** ventana(s) de 6 grupos "
    f"que suman exactamente 1,880 ("
    + (", ".join(f"{h['OKR_NUM']}: {' + '.join(str(int(x)) for x in h['sumas'])}" for h in neg["ventanas_6_grupos_suma_1880"]["principal"]) or "ninguna")
    + f"). Reordenando las cuerdas al azar se esperan **{neg['ventanas_6_grupos_suma_1880']['esperado_por_azar_principal']:.2f}**: "
    "un 1,880 exacto aparece por azar con frecuencia y, además, su reparto interno no es 800, 580 y 500.\n"
    "- Los mejores candidatos del decodificador ingenuo tienen p de orden bajos, pero ninguno sobrevive la corrección global:"
)
st.dataframe(pd.DataFrame(neg["top_ingenuo"]).drop(columns=["KHIPU_ID"]).rename(columns={"OKR_NUM": "quipu"}),
             hide_index=True, width="stretch",
             column_config={"p_orden": st.column_config.NumberColumn(format="%.4f"), "p_familia": st.column_config.NumberColumn(format="%.3f"),
                            "F": st.column_config.NumberColumn(format="%.2f")})

st.header("4. Los decodificadores, contra la verdad de terreno de los propios quipus")
dec = pd.DataFrame(s["decodificadores"]).rename(columns={"naive": "ingenuo"})
dec["decodificador"] = dec["decodificador"].map({"naive": "ingenuo (control negativo)", "corrected": "ordinal corregido",
                                                 "positional": "posicional (principal)"})
st.dataframe(dec, hide_index=True, width="stretch")
st.caption("Relaciones de suma no triviales (suma de 10 o más, con al menos dos sumandos no nulos): una colgante igual a la "
           "suma de sus subsidiarias, una cuerda igual a la suma del resto de su grupo, o la suma de un grupo igual a una "
           "cuerda vecina o superior. El decodificador que recupera más relaciones internas es el que lee bien los nudos.")
