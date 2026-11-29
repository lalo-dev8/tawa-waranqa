import pandas as pd
import streamlit as st

from tawa import app_data as D

s = D.summary()

st.title("Metodología y limitaciones")

st.header("Datos")
st.markdown(
    f"Base SQLite del Open Khipu Repository (licencia MIT): {s['n_quipus']} quipus, 54,403 cuerdas y 110,677 nudos. "
    "Todo se carga a memoria con pandas; el pipeline completo (`python -m tawa.pipeline`) tarda "
    f"{s['segundos']:.0f} segundos y deja los resultados en `results/`, que es lo único que lee esta app."
)

st.header("1. Decodificador de nudos")
st.markdown(
    "- `knot_cluster.TOTAL_VALUE` vale 0 en todos los registros: los valores se reconstruyen desde los nudos.\n"
    "- `knot_cluster.ORDINAL` cuenta desde el cordón principal hacia abajo: **las unidades están en el último grupo**.\n"
    "- Dígito de un grupo: L, BL y SP valen su número de vueltas; LL vale 3; E y TF valen 1; S vale la cantidad de nudos S.\n"
    "- **Ordinal corregido:** se recorre de abajo hacia arriba. Si el último grupo solo tiene nudos S, las unidades valen 0 "
    "y ese grupo ya son decenas.\n"
    "- **Posicional (principal):** por cada grupo de cuerdas se estima la distancia típica entre niveles decimales con "
    "`START_POS` y cada grupo de nudos se asigna al nivel más cercano. Así se recuperan los ceros intermedios (305 en vez "
    "de 35). Si la estimación no es confiable (menos de 5 distancias o dispersión mayor a 60 %), se usa el ordinal "
    "corregido y se marca.\n"
    "- En 100 quipus `NUM_TURNS` es nulo en 4,443 nudos largos; `knot_value_type` trae el dígito (coincide con "
    "`NUM_TURNS` en el 97.6 % de los nudos donde existen ambos) y se usa como respaldo marcado.\n"
    "- Cuerda sin nudos: valor desconocido (nunca 0). Cuerda rota (`TERMINATION = B`, *broken* en `termination_dc`): "
    "su valor es una cota inferior."
)

st.header("2. Parser del modelo (Q2)")
st.markdown(
    "1. **Bloque local:** en cada ventana de 6 grupos consecutivos se prueban los 10 cortes en 3 bloques contiguos y las "
    "6 asignaciones de esos bloques a 800, 580 y 500. El orden escrito en el modelo solo desempata.\n"
    "2. **Bloque estatal:** de 3 a 6 grupos justo antes o después de la ventana (hueco de hasta 1 grupo), cortados en "
    "800, 700 y 500.\n"
    "3. **Jerarquía:** cuerdas individuales con valores exactos 800, 700, 580, 500, 1,500, 1,380, 2,000, 1,880 o 3,880, "
    "y si están donde el parser las espera (colgante de la ventana, subsidiaria de una colgante de la ventana o cuerda superior).\n"
    "4. **Estadístico:** ajuste de un bloque = 1 - E / 0.25 (recortado entre 0 y 1), con E el error relativo máximo de sus "
    "tres cortes. F = 3 L + 2 S es lo que se compara contra el azar; T = F + H + G - P es el desempate visible.\n"
    "5. **Ranking:** por p de orden; desempate por T. Los gemelos cuentan una sola vez."
)
w = pd.DataFrame([{"componente": k, "peso": v} for k, v in s["modelo"]["pesos_T"].items()])
st.dataframe(w, hide_index=True)

st.header("3. Validación (Q3)")
st.markdown(
    "- **Nulo de orden:** permutar las colgantes dentro del quipu conservando el tamaño de los grupos.\n"
    "- **Nulos de valores:** quipus sintéticos con las mismas formas y valores muestreados del propio quipu o de todo el repositorio.\n"
    "- **Corrección global:** se repite la búsqueda completa en todos los quipus bajo el nulo y se guarda el máximo de "
    "cada repetición; el mejor observado se compara contra esa distribución. Además, q-valores de Benjamini-Hochberg.\n"
    "- **Control positivo:** el modelo plantado en quipus reales y sintéticos, exacto, con cuerda rota y con cuerda sin valor.\n"
    f"- **Control negativo:** el decodificador ingenuo. Semilla fija ({s['seed']}); {s['global_reps']} repeticiones globales "
    f"y {s['top_perms']} permutaciones adicionales para los mejores candidatos."
)

st.header("Supuestos y limitaciones")
st.markdown(
    "- Que los seis grupos locales sean **consecutivos** es un supuesto: si el quipu original los separaba, el parser no los ve.\n"
    "- Solo se usan los grupos de colgantes registrados en `cord_cluster` (nivel 1) y se omiten los grupos sin cuerdas.\n"
    "- El bloque estatal se busca solo junto a la ventana local; no se exploran escalas ni múltiplos del modelo.\n"
    "- Las tolerancias de 1 % y 5 % se reportan aparte de las coincidencias exactas y con su propio p-valor.\n"
    "- **Ningún quipu del OKR tiene procedencia registrada en Huánuco**; la comparación es estructural y numérica, no geográfica.\n"
    "- La relación entre el quipu leído en 1549 y los quipus conservados en museos es desconocida: un resultado negativo "
    "dice que el modelo, tal como lo reconstruyen las bases, no aparece en estos 619 quipus; no dice que la visita esté equivocada.\n"
    "- El decodificador posicional depende de que `START_POS` esté bien medido; donde no es confiable cae al ordinal corregido.\n"
    "- La detección de gemelos usa secuencias de valores y puede no ver copias con valores muy distintos.\n"
    "- No pudimos reproducir exactamente el falso positivo del 1,880 del análisis anterior porque no conservamos ese código."
)
st.caption("Uso de IA declarado en DECLARACION_IA.md. Código bajo licencia MIT.")
