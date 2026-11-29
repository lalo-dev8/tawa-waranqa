"""El parser debe encontrar el modelo cuando se planta y no inventarlo cuando no esta."""

import numpy as np

from tawa.nulls import p_value, permute_rows, plant_model
from tawa.parser import QuipuSeq, analyze, fit_scores, group_sums
from tawa.search import search


def make_seq(values, sizes):
    values = np.asarray(values, dtype=float)
    sizes = np.asarray(sizes)
    return QuipuSeq(
        khipu_id=1, group_ids=np.arange(len(sizes)), sums=group_sums(values[None, :], sizes)[0], sizes=sizes,
        cord_values=values, cord_ids=np.arange(len(values)), cord_lb=np.isnan(values),
        gaps=np.ones(len(sizes)), colors=["W"] * len(sizes),
    )


def test_modelo_exacto_da_ajuste_perfecto():
    # 6 grupos locales: (300 + 500) (280 + 300) (200 + 300) y 3 estatales: 800, 700, 500
    sizes = np.array([1] * 9)
    vals = np.array([300, 500, 280, 300, 200, 300, 800, 700, 500], dtype=float)
    a = analyze(make_seq(vals, sizes))
    assert a["E_local"] == 0
    assert a["E_estatal"] == 0
    assert a["banda_local"] == "exacto"
    assert a["orden_local"] == "800-580-500"
    assert a["orden_es_modelo"]
    assert a["total_local"] == 1880


def test_orden_distinto_se_registra():
    sizes = np.array([1] * 6)
    vals = np.array([250, 250, 400, 400, 290, 290], dtype=float)
    a = analyze(make_seq(vals, sizes))
    assert a["E_local"] == 0
    assert a["orden_local"] == "500-800-580"
    assert not a["orden_es_modelo"]


def test_modelo_plantado_es_significativo():
    rng = np.random.default_rng(0)
    sizes = rng.integers(2, 6, size=14)
    vals = rng.integers(0, 60, size=int(sizes.sum())).astype(float)
    planted, _ = plant_model(vals, sizes, 3, rng)
    F, E = fit_scores(group_sums(planted[None, :], sizes))
    nullF, _ = fit_scores(group_sums(permute_rows(planted, 300, rng), sizes))
    assert E[0] == 0
    assert p_value(nullF, F[0]) < 0.01


def test_datos_al_azar_no_dan_ajuste():
    rng = np.random.default_rng(1)
    sizes = rng.integers(2, 6, size=14)
    vals = rng.integers(0, 40, size=int(sizes.sum())).astype(float)
    F, _ = fit_scores(group_sums(vals[None, :], sizes))
    assert F[0] == 0


def test_buscador_encuentra_ventana_exacta():
    import pandas as pd

    sums = [5, 300, 500, 280, 300, 200, 300, 7]
    groups = pd.DataFrame({"KHIPU_ID": 1, "ORDINAL": range(1, 9), "n_cords": 1, "sum_value": sums, "sum_is_lower_bound": False})
    res = search(groups, [800, 580, 500], 6, 0.0)
    assert len(res) == 1
    assert res.iloc[0]["ventana_inicio"] == 1
    assert res.iloc[0]["error_max"] == 0
