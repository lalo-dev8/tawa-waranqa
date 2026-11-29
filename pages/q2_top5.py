import pandas as pd
import streamlit as st

from tawa import app_data as D

s = D.summary()
top6 = s["top6"]
details = s["top6_detalle"]

st.title("Q2: los cinco quipus que mejor representan el modelo")
st.markdown(
    "El ranking no es un puntaje inventado. Un parser busca en cada quipu la arquitectura del modelo: "
    "**seis grupos consecutivos** que se cortan en bloques de **800, 580 y 500** (servicios locales, la pista oficial) "
    "y, junto a ellos, grupos que se cortan en **800, 700 y 500** (servicios estatales). Los candidatos se ordenan por "
    "la **probabilidad de que su mejor ajuste aparezca por azar** al reordenar sus propias cuerdas (p de orden); "
    "el estadístico T desempata. Para entrar al ranking, el **bloque local tiene que estar identificado**: sus tres "
    f"bloques a menos de 25 % de 800, 580 y 500. Cumplen {s['n_elegibles']} de {s['n_quipus_con_6_grupos']} quipus con "
    "seis grupos o más."
)
st.warning(
    f"Ninguno de los candidatos sobrevive la corrección por haber buscado en {s['n_quipus_con_6_grupos']} quipus "
    f"(p de familia del mejor = {s['p_familia_mejor']:.2f}) ni la de Benjamini-Hochberg. Son los quipus que más se "
    "acercan al modelo, no una confirmación de que lo contengan."
)

rows = []
for r in top6:
    rows.append({
        "puesto": r["rank"],
        "quipu": r["OKR_NUM"],
        "procedencia": r["PROVENANCE"] or "sin registro",
        "p orden": r["p_orden"],
        "p familia": r["p_familia"],
        "q BH": r["q_bh"],
        "T": r["T"],
        "local (L)": r["L_local"],
        "estatal (S)": r["S_estatal"],
        "jerarquía (H)": r["H_jerarquia"],
        "estructura (G)": r["G_estructura"],
        "penalización (P)": r["P_penalizacion"],
        "error local": r["E_local"],
        "suma local": r["total_local"],
        "suma estatal": r["total_estatal"],
    })
df = pd.DataFrame(rows)
st.dataframe(
    df,
    hide_index=True,
    width="stretch",
    column_config={
        "p orden": st.column_config.NumberColumn(format="%.4f"),
        "p familia": st.column_config.NumberColumn(format="%.3f"),
        "q BH": st.column_config.NumberColumn(format="%.3f"),
        "T": st.column_config.NumberColumn(format="%.2f"),
        "local (L)": st.column_config.ProgressColumn(min_value=0, max_value=1, format="%.2f"),
        "estatal (S)": st.column_config.ProgressColumn(min_value=0, max_value=1, format="%.2f"),
        "jerarquía (H)": st.column_config.NumberColumn(format="%.2f"),
        "estructura (G)": st.column_config.NumberColumn(format="%.2f"),
        "penalización (P)": st.column_config.NumberColumn(format="%.2f"),
        "error local": st.column_config.NumberColumn(format="%.3f"),
        "suma local": st.column_config.NumberColumn(format="%d"),
        "suma estatal": st.column_config.NumberColumn(format="%d"),
    },
)
st.caption(
    "T = 3 L + 2 S + H + G - P. L y S valen 1 si los tres bloques coinciden exactamente y bajan linealmente hasta 0 "
    "cuando algún bloque se aleja 25 % de su objetivo. H: valores exactos del modelo en cuerdas individuales donde el "
    "parser los espera. G: espacios mayores en los límites de bloque y color compartido en los seis grupos. "
    "P: fracción de cuerdas rotas o sin valor en la ventana."
)

if len(top6) >= 6:
    st.error(f"**Sexto: {top6[5]['OKR_NUM']}.** {s['sexto_razon']}")


def block_table(blocks):
    return pd.DataFrame(
        [{"bloque": b["bloque"], "grupos (posición)": ", ".join(str(g + 1) for g in b["grupos"]),
          "suma observada": int(b["suma"]), "objetivo": int(b["objetivo"]),
          "diferencia": int(b["suma"] - b["objetivo"]),
          "error": f"{abs(b['suma'] - b['objetivo']) / b['objetivo']:.1%}"} for b in blocks]
    )


for r in top6[:5]:
    d = details[str(r["KHIPU_ID"])]
    with st.container(border=True):
        st.subheader(f"{r['rank']}. {r['OKR_NUM']} · {r['PROVENANCE'] or 'procedencia sin registro'}")
        c1, c2, c3, c4, c5 = st.columns(5)
        c1.metric("p de orden", D.fmt_p(r["p_orden"]))
        c2.metric("p valores propios", D.fmt_p(r.get("p_valores_propios")))
        c3.metric("p valores globales", D.fmt_p(r.get("p_valores_globales")))
        c4.metric("p de familia", D.fmt_p(r["p_familia"]))
        c5.metric("T", f"{r['T']:.2f}")
        D.draw(r["KHIPU_ID"], d, height=430, key=f"q2_{r['KHIPU_ID']}")
        a, b = st.columns(2)
        with a:
            st.markdown(f"**Bloque local** (orden encontrado {d['orden_local']}; "
                        f"{'coincide con' if d['orden_es_modelo'] else 'distinto de'} el orden escrito en el modelo)")
            st.dataframe(block_table(d["bloques_local"]), hide_index=True, width="stretch")
        with b:
            st.markdown("**Bloque estatal** (adyacente, hasta 1 grupo de hueco)")
            if d["bloques_estatal"]:
                st.dataframe(block_table(d["bloques_estatal"]), hide_index=True, width="stretch")
            else:
                st.write("No hay espacio para un bloque estatal junto a la ventana.")
        hits = d.get("jerarquia_hits") or []
        quality = (f"{r.get('n_cords', 0):.0f} cuerdas, {r.get('pct_broken', 0):.0%} rotas, "
                   f"{r.get('pct_valued', 0):.0%} con valor legible")
        st.markdown(
            f"**Calidad de datos:** {quality}. **Grupos con cota inferior en la ventana:** "
            f"{sum(d['grupos_cota_inferior'])} de 6. **Valores exactos del modelo en cuerdas individuales:** "
            + (", ".join(f"{int(h['valor'])} ({h['tipo']}, {h['ubicacion'].replace('_', ' ')})" for h in hits) or "ninguno")
            + f". **Museo:** {r.get('MUSEUM_NAME') or 'sin dato'}."
        )

m = s["mencion_estatal"]
dm = details[str(m["KHIPU_ID"])]
with st.container(border=True):
    st.subheader(f"Mención aparte: {m['OKR_NUM']}, el mejor bloque estatal")
    st.markdown(
        "Tres grupos consecutivos suman "
        + " + ".join(f"**{int(b['suma'])}**" for b in dm["bloques_estatal"])
        + " frente a " + " + ".join(str(int(b["objetivo"])) for b in dm["bloques_estatal"])
        + f" (error máximo {dm['E_estatal']:.1%}, total {D.fmt_int(dm['total_estatal'])} frente a 2,000). Es el acercamiento "
        "más preciso a una mitad del modelo en todo el repositorio, pero no tiene un bloque local reconocible al lado, "
        f"por eso no entra al ranking. p de orden = {D.fmt_p(m['p_orden'])}, p de familia = {D.fmt_p(m['p_familia'])}."
    )
    D.draw(m["KHIPU_ID"], {**dm, "L_local": 0.0}, height=430, key="q2_mencion")
