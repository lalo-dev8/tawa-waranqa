# Tawa Waranqa

**Tawa waranqa** significa *cuatro mil* en el quechua de Cusco, sede del hackatón. Era la unidad de 4,000 unidades domésticas con la que los inkas contaban a los chupaychu de Huánuco. En el quechua de Huánuco, cuatro se dice *chusku*; *tawa* es también la raíz de Tawantinsuyu.

Este proyecto analiza los 619 quipus del Open Khipu Repository (OKR) y busca en ellos el modelo de Huánuco reconstruido en las bases del Hackatón Global del Quipu 2026.

- **App:** [ENLACE A LA APP EN STREAMLIT COMMUNITY CLOUD]
- **Video (1 minuto):** [ENLACE AL VIDEO] 

## El modelo

La visita de 1549 a los chupaychu (Juan de Mori y Hernando Alonso Malpartida) la escribió un escribano español a partir de la lectura de un quipu hecha por un andino. Las bases del hackatón reconstruyen el modelo así:

| Bloque | Composición | Total |
|---|---|---|
| Servicios estatales | (800 + 700) + 500 | 2,000 |
| Servicios locales (seis grupos, la pista oficial) | (800 + 580) + 500 | 1,880 |
| Total | | 3,880, dentro de una unidad de 4,000 |

Reglas que respetamos: el modelo es asimétrico, no se fuerzan los datos y un campo vacío no es cero.

## Resultado en una frase

**Ningún quipu del OKR reproduce el modelo de Huánuco.** El bloque local más cercano queda a 5.7 % de error y, corrigiendo por haber buscado en 325 quipus, el mejor candidato no se distingue del azar (p de familia = 0.89). El método sí encuentra el modelo cuando está: lo detecta en el 100 % de los quipus reales y sintéticos donde lo plantamos (entre 97.5 % y 100 % tras la corrección global).

Un resultado negativo honesto vale más que uno forzado: los cinco candidatos de abajo son los quipus que **más se acercan** al modelo, no una confirmación de que lo contengan.

## Q2: los cinco quipus que mejor representan el modelo

El ranking no es un puntaje inventado. Un parser busca en cada quipu la arquitectura exacta del modelo, empezando por los seis grupos de servicios locales, y los candidatos se ordenan por la **probabilidad de que su mejor ajuste aparezca por azar** al reordenar sus propias cuerdas (p de orden, 1,200 permutaciones). El estadístico T desempata. Para entrar al ranking, el bloque local tiene que estar identificado (sus tres bloques a menos de 25 % de 800, 580 y 500): cumplen 22 de los 325 quipus con seis grupos o más.

| # | Quipu | Procedencia | Bloque local observado (objetivo 800, 580, 500) | p de orden | p de familia | q de BH | T |
|---|---|---|---|---|---|---|---|
| 1 | KH0466 | Ica | 469 / 788 / 632 (500, 800, 580) | 0.0017 | 1.00 | 0.40 | 1.87 |
| 2 | KH0061 | sin registro | 860 / 461 / 582 (800, 500, 580) | 0.0033 | 1.00 | 0.40 | 1.63 |
| 3 | KH0042 | Pachacamac | 424 / 514 / 645 (500, 580, 800) | 0.0100 | 1.00 | 0.65 | 1.07 |
| 4 | KH0428 | Huaca Pérez, Lima | 577 / 533 / 716 (580, 500, 800) | 0.0375 | 1.00 | 1.00 | 2.68 |
| 5 | KH0058 | unknown | 670 / 412 / 511 (800, 500, 580) | 0.0508 | 1.00 | 1.00 | 1.35 |
| 6 | KH0156 | Nazca | 435 / 521 / 655 (500, 580, 800) | 0.0508 | 1.00 | 1.00 | 1.33 |

**Por qué el sexto queda fuera:** KH0156 empata en p de orden con KH0058 (0.0508) y queda fuera por el desempate con T (1.325 frente a 1.347): su bloque local se aleja un poco más del modelo y no tiene apoyo estructural adicional.

Evidencia por candidato (detalle completo en la app y en `results/summary.json`):

- **KH0466 (Ica, Ethnologisches Museum de Berlín).** Seis grupos consecutivos (posiciones 3 a 8) se cortan en 469, 788 y 632. Es el patrón menos probable por azar entre los elegibles (también con los nulos de valores: 0.005 con valores propios y 0.007 con valores globales). Debilidad: 42 % de cuerdas rotas en el quipu y 47 % de cuerdas rotas o sin valor en la ventana, así que 469 puede ser una cota inferior de 500. No hay bloque estatal al lado.
- **KH0061 (colección Ana María Soldi, Lima).** 860, 461 y 582: el 582 está a 2 unidades del 580. Debilidad grave: 94 % de las cuerdas de la ventana están rotas o sin valor.
- **KH0042 (Pachacamac, Smithsonian).** 424, 514 y 645, con datos casi completos (2 % de penalización). Es el candidato más limpio, pero el más lejano en valores.
- **KH0428 (Huaca Pérez, Quai Branly).** Es el único con los dos bloques a la vez: local 577, 533 y 716, y estatal 711, 634 y 574 (total 1,919 frente a 2,000). El 577 está a 3 unidades del 580. T más alto del top (2.68).
- **KH0058 (procedencia desconocida, Museo Nacional de Arqueología, Antropología e Historia del Perú).** 670, 412 y 511, con 94 % de cuerdas con valor legible.

**Mención aparte, KH0031 (procedencia "Aankoop", compra):** tres grupos consecutivos suman 795, 496 y 703 frente a 800, 500 y 700 (error máximo 0.8 %, total 1,994). Es el acercamiento más preciso a una mitad del modelo en todo el repositorio, pero no tiene bloque local al lado y no sobrevive la corrección global.

## Q1: patrones de posición, valor y color compatibles con el modelo

La respuesta es un **buscador visual** (página *Q1 Explorador*): defines valores objetivo, número de grupos consecutivos, tolerancia y si importa el orden, y devuelve los quipus que cumplen con su dibujo (colores reales de Ascher, nudos en su posición, espacios proporcionales y los bloques resaltados). Lo que muestra:

- **Posición:** solo 22 quipus tienen seis grupos consecutivos repartibles en 800, 580 y 500 con menos de 25 % de error; ninguno con menos de 5 %. El más cercano en números es KH0123 (Ica: 477, 840 y 613; 5.7 %), pero su p de orden es 0.77: reordenar sus propias cuerdas produce ajustes igual de buenos.
- **Espaciado:** el parser mide si los límites de bloque coinciden con espacios más grandes entre grupos. En los candidatos, el apoyo es parcial (componente G entre 0.42 y 0.50 de 1).
- **Valor:** en todo el repositorio solo 8 cuerdas valen exactamente un número del modelo (dos 500, cuatro 580, un 700 y un 800). Ninguna cuerda vale 1,380, 1,500, 1,880, 2,000 ni 3,880. Solo en 2 quipus (KH0431 y KH0492) una de esas cuerdas está donde el parser la espera, y ninguno de los dos tiene el bloque local identificado.
- **Color:** muchas ventanas de seis grupos tienen un solo color dominante, así que el color por sí solo no identifica los seis grupos locales.
- **Procedencia:** ningún quipu del OKR tiene procedencia registrada en Huánuco. De los de sierra (Leymebamba, Cuzco, Huari), solo KH0237 (Leymebamba) tiene el bloque local identificado, con 21.5 % de error y p de orden 0.43: no entra al top 5.

## Q3: cómo demostramos que no es coincidencia

| Prueba | Qué hace | Resultado |
|---|---|---|
| Nulo de orden | Permuta las colgantes dentro del quipu conservando el tamaño de los grupos | 6 de 325 quipus con p < 0.05 (por azar se esperarían unos 16) |
| Nulos de valores | Quipus sintéticos con valores del propio quipu o de todo el repositorio | Reportados por candidato (tabla de Q2) |
| Corrección global | 200 repeticiones de la búsqueda completa bajo el nulo; se guarda el máximo de cada una | Mejor F observado 3.05 frente a un umbral de 4.10 (percentil 95): p de familia = 0.89 |
| Benjamini-Hochberg | q-valores sobre los p de orden de los 325 quipus | Ningún q < 0.05 |
| Bandas de tolerancia | ¿Algún quipu alcanza la banda bajo el nulo? | Exacta: 0.005; 1 %: 0.030; 5 %: 0.81. Observados en cualquier banda: 0 |
| Control positivo | Modelo plantado en 40 quipus reales y 40 sintéticos: exacto, con cuerda rota y con cuerda sin valor | Detección del 100 % en el propio quipu; 97.5 % a 100 % tras la corrección global |
| Control negativo | Decodificador ingenuo y ventanas exactas de 1,880 | Ver abajo |

### La lección del 1,880 (control negativo)

`knot_cluster.ORDINAL` cuenta desde el cordón principal hacia abajo: **las unidades están en el último grupo de nudos, no en el primero**. Una versión anterior de este análisis asumió "ordinal 1 = unidades" y encontró algo espectacular: tres quipus (KH0504, KH0492 y KH0164) que sumaban exactamente 1,880, el total de servicios locales. Era un artefacto. Con la lectura corregida sus totales son 56,822, 54,605 y 9,816.

No conservamos el código de esa versión, así que no reproducimos el 1,880 exacto, pero sí el síntoma: con el decodificador ingenuo el 89.5 % de los valores de dos o más cifras terminan en 0 (se pierden las unidades), frente a 32.4 % con la lectura corregida. Y la lección se repite con datos bien leídos: KH0147 (Pachacamac) tiene seis grupos consecutivos que suman exactamente 1,880 (484 + 7 + 895 + 5 + 0 + 489), pero reordenando las cuerdas al azar se esperan 0.42 ventanas así en el repositorio, y su reparto interno no se parece a 800, 580 y 500. Los mejores candidatos del decodificador ingenuo tienen p de orden bajos (hasta 0.002), y ninguno sobrevive la corrección global (p de familia = 1.0). **Por eso Q3 vive dentro de Q2.**

### Los decodificadores contra la verdad de terreno

Las sumas internas de los propios quipus (una colgante igual a la suma de sus subsidiarias, una cuerda igual a la suma del resto de su grupo, la suma de un grupo igual a una cuerda vecina o superior; siempre con suma de 10 o más y al menos dos sumandos no nulos) son nuestra verdad de terreno:

| Decodificador | Relaciones de suma | Colgante = subsidiarias | Cuerda = resto del grupo | Grupo = vecina o superior | Valores ≥ 10 múltiplos de 10 |
|---|---|---|---|---|---|
| Ingenuo (ordinal 1 = unidades) | 44 | 4 | 13 | 27 | 89.5 % |
| Ordinal corregido | 186 | 27 | 61 | 98 | 32.4 % |
| **Posicional (principal)** | **191** | 28 | 66 | 97 | 32.4 % |

El decodificador posicional recupera más de cuatro veces las relaciones del ingenuo y algunas más que el ordinal corregido, porque recupera ceros intermedios (305 en vez de 35).

## Metodología

1. **Decodificador** (`tawa/decoder.py`). `TOTAL_VALUE` vale 0 en todos los registros, así que los valores se reconstruyen nudo por nudo. Dígito de un grupo: L, BL y SP valen su número de vueltas; LL vale 3; E y TF valen 1; S vale la cantidad de nudos. EE no tiene valor documentado y se marca. El **ordinal corregido** recorre de abajo hacia arriba; si el último grupo solo tiene nudos S, las unidades valen 0. El **posicional** estima, por grupo de cuerdas, la distancia típica entre niveles decimales con `START_POS` y asigna cada grupo de nudos al nivel más cercano; si la estimación no es confiable usa el ordinal corregido y lo marca (se usa en el 58 % de las cuerdas con dos o más grupos de nudos). En 100 quipus `NUM_TURNS` es nulo en 4,443 nudos largos; `knot_value_type` trae el dígito (coincide con `NUM_TURNS` en el 97.6 % de los nudos donde existen ambos) y se usa como respaldo marcado. Una cuerda sin nudos vale NaN, nunca 0; una cuerda rota (`TERMINATION = B`, *broken* en `termination_dc`, 9,392 cuerdas) es una cota inferior.
2. **Características** (`tawa/features.py`). Secuencia de grupos de colgantes por quipu con suma, cuerdas sin valor, cuerdas rotas, espacio previo y color dominante; jerarquía de subsidiarias y cuerdas superiores; procedencia; calidad. `DUPLICATE_FLAG` no marca ningún duplicado, así que los **gemelos** se detectan por secuencias de valores compartidas (trigramas de colgantes consecutivas): KH0140 y KH0483, KH0304 y KH0303, KH0305 y KH0301, KH0192 y KH0470, KH0097 y KH0586. Un par de gemelos cuenta una sola vez en el ranking.
3. **Parser** (`tawa/model.py`, `tawa/parser.py`). El modelo vive como datos. En cada ventana de 6 grupos consecutivos se prueban los 10 cortes en 3 bloques contiguos y las 6 asignaciones a 800, 580 y 500 (el orden del modelo solo desempata y el orden encontrado se registra). Junto a la ventana (hueco de hasta 1 grupo) se busca el bloque estatal de 3 a 6 grupos cortado en 800, 700 y 500. Se buscan cuerdas individuales con los valores del modelo donde el parser las espera. Ajuste de un bloque = 1 - E / 0.25 (entre 0 y 1), con E el error relativo máximo de sus tres cortes. **F = 3 L + 2 S** se compara contra el azar; **T = F + H + G - P** desempata, con H jerarquía, G estructura (espacios en los límites de bloque y color compartido) y P la fracción de cuerdas rotas o sin valor de la ventana. Todo está vectorizado con sumas prefijas.
4. **Nulos** (`tawa/nulls.py`). Semilla fija 20261129; 200 repeticiones globales y 1,000 permutaciones adicionales para los 12 mejores candidatos.

## Supuestos y limitaciones

- Que los seis grupos locales sean **consecutivos** es un supuesto; si el quipu original los separaba, el parser no los ve.
- Solo se usan los grupos de colgantes de nivel 1 registrados en `cord_cluster`, y se omiten los grupos sin cuerdas.
- No se exploran escalas ni múltiplos del modelo.
- La relación entre el quipu leído en 1549 y los quipus conservados en museos es desconocida. El resultado dice que el modelo, tal como lo reconstruyen las bases, no aparece en estos 619 quipus; no dice que la visita esté equivocada.
- El decodificador posicional depende de que `START_POS` esté bien medido.
- La detección de gemelos usa secuencias de valores y puede no ver copias con valores muy distintos.
- Las 3,036 cuerdas con un nudo de unidades fuera de su posición se conservan y se marcan como anomalía.

## Cómo ejecutar

```bash
pip install -r requirements.txt
python -m tawa.pipeline          # genera results/ en menos de 2 minutos
streamlit run streamlit_app.py   # la app lee results/ y no recalcula nada
pytest                           # tests del decodificador, el parser y el buscador
```

Opciones del pipeline: `--global-reps 200 --top-perms 1000 --top-k 12 --seed 20261129`.

## Estructura

```
streamlit_app.py    navegación de la app
pages/              inicio, Q2 top 5, Q1 explorador, Q3 validación, metodología
tawa/               db, decoder, features, model, parser, nulls, search, render, pipeline, app_data
tests/              tests con cuerdas y quipus sintéticos
data/               khipu.db del OKR y su ficha (fuente, licencia y cita)
results/            resultados precalculados que lee la app
```

## Datos, cita y licencia

Datos: Open Khipu Repository, licencia MIT (ver [data/README.md](data/README.md)).

> Open Khipu Repository Team (2022). *Open Khipu Repository*. https://github.com/khipulab/open-khipu-repository

