import streamlit as st

from tawa import app_data as D

s = D.summary()
top = s["top6"][0]
det = s["top6_detalle"][str(top["KHIPU_ID"])]
pc = s["control_positivo"]
pc_rate = sum(r["detectado_global"] for r in pc) / len(pc) if pc else 0

st.title("Cuatro mil, contados en cuerdas")
st.markdown(
    "**Tawa waranqa** significa *cuatro mil* en el quechua de Cusco: la unidad de 4,000 unidades domésticas "
    "con la que los inkas contaban a los chupaychu de Huánuco (visita de 1549). En el quechua de Huánuco, cuatro se "
    "dice *chusku*; *tawa* es también la raíz de Tawantinsuyu."
)

c1, c2, c3 = st.columns(3)
c1.metric("Servicios estatales", "2,000", "(800 + 700) + 500", delta_color="off")
c2.metric("Servicios locales (6 grupos)", "1,880", "(800 + 580) + 500", delta_color="off")
c3.metric("Total", "3,880", "dentro de una unidad de 4,000", delta_color="off")

best_e = s["mejor_E_local_observado"]
st.subheader("Resultado clave")
st.info(
    f"Buscamos la arquitectura del modelo en los {s['n_quipus']} quipus del Open Khipu Repository. "
    f"**Ningún quipu la reproduce**: el bloque local más cercano queda a {best_e:.1%} de error y, corrigiendo por haber "
    f"buscado en {s['n_quipus_con_6_grupos']} quipus, el mejor candidato no se distingue del azar "
    f"(p de familia = {s['p_familia_mejor']:.2f}). El método sí encuentra el modelo cuando está: lo detecta en el "
    f"{pc_rate:.0%} de los quipus donde lo plantamos."
)

st.subheader(f"Candidato 1: {top['OKR_NUM']} ({top['PROVENANCE'] or 'procedencia sin registrar'})")
st.caption(
    f"p de orden = {D.fmt_p(top['p_orden'])} (permutando sus propias cuerdas), p de familia = {D.fmt_p(top['p_familia'])}. "
    "En naranja, el bloque local; en azul, el bloque estatal. Las cifras arriba de cada bloque son la suma observada "
    "frente a la esperada; abajo, la suma de cada grupo."
)
D.draw(top["KHIPU_ID"], det, height=480, key="inicio_top")

c1, c2, c3, c4 = st.columns(4)
c1.metric("Quipus analizados", s["n_quipus"])
c2.metric("Con 6 grupos o más", s["n_quipus_con_6_grupos"])
c3.metric("Repeticiones del nulo global", s["global_reps"])
c4.metric("Detección en control positivo", f"{pc_rate:.0%}")

st.markdown(
    "**Cómo leer esta app:** *Q2 Top 5* muestra los cinco quipus que mejor representan el modelo y por qué el sexto "
    "queda fuera; *Q1 Explorador* permite buscar cualquier patrón de valores en grupos consecutivos y verlo dibujado; "
    "*Q3 Validación* muestra por qué un parecido no es evidencia si el azar lo produce igual de seguido."
)
