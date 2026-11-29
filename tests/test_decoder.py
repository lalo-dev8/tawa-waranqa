"""Tests del decodificador con cuerdas sinteticas: 354, 305, 40, 1, 11 y una cuerda rota."""

import numpy as np
import pandas as pd
import pytest

from tawa.decoder import KNOT_TYPES, add_digits, decode


def make_clusters(cords):
    """cords: {cord_id: [(ordinal, start_pos, type_code, n_knots, num_turns), ...]} de arriba hacia abajo."""
    rows = []
    for cord_id, groups in cords.items():
        for cluster_id, (ordinal, start_pos, type_code, n, turns) in enumerate(groups):
            row = {f"n_{t}": 0 for t in KNOT_TYPES + ["?"]}
            row[f"n_{type_code}"] = n
            row.update(
                {
                    "CORD_ID": cord_id,
                    "CLUSTER_ID": cluster_id,
                    "turns_sum": float(turns) if turns is not None else 0.0,
                    "turns_null": turns is None and type_code in {"L", "BL", "SP"},
                    "CLUSTER_ORDINAL": ordinal,
                    "CLUSTER_START_POS": start_pos,
                    "KHIPU_ID": 1,
                    "CORD_GROUP_ID": 1,
                    "TERMINATION": "K",
                }
            )
            rows.append(row)
    return add_digits(pd.DataFrame(rows))


def value_of(groups, mode="corrected"):
    out = decode(make_clusters({1: groups}), mode)
    return out.loc[out["CORD_ID"] == 1, "value"].iloc[0]


@pytest.mark.parametrize(
    "groups,expected",
    [
        # 354: centenas S=3 (arriba), decenas S=5, unidades L de 4 vueltas (abajo, ultimo ordinal)
        ([(1, 2.0, "S", 3, None), (2, 8.0, "S", 5, None), (3, 14.0, "L", 1, 4)], 354),
        # 40: el unico grupo solo tiene S: unidades = 0 implicito y ese grupo son decenas
        ([(1, 8.0, "S", 4, None)], 40),
        # 1: un solo nudo E = 1
        ([(1, 14.0, "E", 1, None)], 1),
        # 11: decenas S=1, unidades E
        ([(1, 8.0, "S", 1, None), (2, 14.0, "E", 1, None)], 11),
    ],
)
def test_ordinal_corregido(groups, expected):
    assert value_of(groups) == expected


def test_305_cero_intermedio_se_pierde_con_ordinal():
    """305: las decenas valen 0 y no tienen nudos, asi que ese nivel no existe como grupo.
    El ordinal corregido lee 35; el posicional usa START_POS y recupera 305."""
    groups = [(1, 2.0, "S", 3, None), (2, 14.0, "L", 1, 5)]
    assert value_of(groups, "corrected") == 35

    # para el posicional hacen falta varias cuerdas en el grupo para estimar la distancia entre niveles (6)
    cords = {i: [(1, 2.0, "S", 2, None), (2, 8.0, "S", 3, None), (3, 14.0, "L", 1, 4)] for i in range(2, 6)}
    cords[1] = groups
    out = decode(make_clusters(cords), "positional").set_index("CORD_ID")
    assert out.loc[1, "value"] == 305
    assert out.loc[2, "value"] == 234


def test_cuerda_rota_es_cota_inferior_y_sin_nudos_es_nan():
    from tawa.decoder import cord_values

    clusters = make_clusters({1: [(1, 2.0, "S", 3, None), (2, 14.0, "L", 1, 4)]})
    tables = {"cord": pd.DataFrame({"KHIPU_ID": [1, 1], "CORD_ID": [1, 2], "TERMINATION": ["B", "K"]})}
    out = cord_values(tables, clusters, "corrected").set_index("CORD_ID")
    assert out.loc[1, "value"] == 34
    assert bool(out.loc[1, "is_lower_bound"])
    assert not bool(out.loc[2, "has_knots"])
    assert np.isnan(out.loc[2, "value"])


def test_cuerda_sin_turns_es_nan_no_cero():
    groups = [(1, 2.0, "S", 3, None), (2, 14.0, "L", 1, None)]
    assert np.isnan(value_of(groups))


def test_ingenuo_invierte_el_orden():
    groups = [(1, 2.0, "S", 3, None), (2, 8.0, "S", 5, None), (3, 14.0, "L", 1, 4)]
    assert value_of(groups, "corrected") == 354
    # el ingenuo toma el grupo de arriba (solo S) como si fuera el ultimo: pierde las unidades
    assert value_of(groups, "naive") == 30 + 500 + 4000
