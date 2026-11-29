"""Decodificadores de nudos: ingenuo (control negativo), ordinal corregido y posicional.

Terminologia:
- grupo de nudos: fila de knot_cluster (varios nudos de una misma cuerda).
- lugar decimal (place): 0 unidades, 1 decenas, 2 centenas, etc.
- digito de un grupo: L/BL/SP -> NUM_TURNS; LL -> 3; E/TF -> 1; S -> cantidad de nudos S.

knot_cluster.ORDINAL crece desde el cordon principal hacia abajo: las unidades estan en el
ULTIMO grupo, no en el primero. El decodificador ingenuo asume lo contrario y sirve de control negativo.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

KNOT_TYPES = ["L", "BL", "SP", "LL", "E", "TF", "S", "EE"]
UNIT_TYPES = ["L", "BL", "SP", "LL", "E", "TF"]
TURNS_TYPES = ["L", "BL", "SP"]

DECODERS = ["naive", "corrected", "positional"]


def build_cluster_table(tables: dict) -> pd.DataFrame:
    """Una fila por grupo de nudos con conteos por tipo, vueltas y metadatos de su cuerda."""
    knot = tables["knot"][["CORD_ID", "CLUSTER_ID", "TYPE_CODE", "NUM_TURNS", "knot_value_type"]].copy()
    knot["TYPE_CODE"] = knot["TYPE_CODE"].fillna("?").str.strip()
    known = knot["TYPE_CODE"].isin(KNOT_TYPES)
    knot.loc[~known, "TYPE_CODE"] = "?"

    # En ~100 quipus NUM_TURNS es nulo pero knot_value_type trae el digito del nudo largo
    # (coinciden en el 97.6 % de los nudos donde existen ambos). Se usa como respaldo marcado.
    kvt = pd.to_numeric(knot["knot_value_type"], errors="coerce")
    use_kvt = knot["TYPE_CODE"].isin(TURNS_TYPES) & knot["NUM_TURNS"].isna() & kvt.between(2, 9)
    knot["turns_from_kvt"] = use_kvt
    knot.loc[use_kvt, "NUM_TURNS"] = kvt[use_kvt]

    counts = knot.groupby(["CORD_ID", "CLUSTER_ID", "TYPE_CODE"]).size().unstack(fill_value=0)
    for t in KNOT_TYPES + ["?"]:
        if t not in counts.columns:
            counts[t] = 0
    counts = counts[KNOT_TYPES + ["?"]].add_prefix("n_")

    turns = knot[knot["TYPE_CODE"].isin(TURNS_TYPES)]
    turns = turns.assign(turns_isna=turns["NUM_TURNS"].isna())
    turns_agg = turns.groupby(["CORD_ID", "CLUSTER_ID"]).agg(
        turns_sum=("NUM_TURNS", "sum"), turns_null=("turns_isna", "any"), turns_kvt=("turns_from_kvt", "any")
    )

    clusters = counts.join(turns_agg, how="left").reset_index()
    clusters["turns_sum"] = clusters["turns_sum"].fillna(0.0)
    clusters["turns_null"] = clusters["turns_null"].fillna(False).astype(bool)
    clusters["turns_kvt"] = clusters["turns_kvt"].fillna(False).astype(bool)

    kc = tables["knot_cluster"][["CORD_ID", "CLUSTER_ID", "ORDINAL", "START_POS"]].rename(
        columns={"ORDINAL": "CLUSTER_ORDINAL", "START_POS": "CLUSTER_START_POS"}
    )
    cord = tables["cord"][["KHIPU_ID", "CORD_ID", "CLUSTER_ID", "TERMINATION"]].rename(columns={"CLUSTER_ID": "CORD_GROUP_ID"})
    clusters = clusters.merge(kc, on=["CORD_ID", "CLUSTER_ID"], how="left").merge(cord, on="CORD_ID", how="left")
    return add_digits(clusters)


def add_digits(clusters: pd.DataFrame) -> pd.DataFrame:
    """Digito crudo de cada grupo (sin lugar decimal todavia) y banderas de anomalia."""
    c = clusters.copy()
    n_unit = c[[f"n_{t}" for t in UNIT_TYPES]].sum(axis=1)
    c["is_unit_group"] = n_unit > 0
    unit_digit = c["turns_sum"] + 3 * c["n_LL"] + c["n_E"] + c["n_TF"]
    c["digit"] = np.where(c["is_unit_group"], unit_digit, c["n_S"]).astype(float)
    c.loc[c["is_unit_group"] & c["turns_null"], "digit"] = np.nan

    n_kinds = (c[[f"n_{t}" for t in UNIT_TYPES + ["S"]]] > 0).sum(axis=1)
    flags = pd.DataFrame(index=c.index)
    flags["EE_sin_valor_documentado"] = c["n_EE"] > 0
    flags["num_turns_nulo"] = c["is_unit_group"] & c["turns_null"]
    if "turns_kvt" in c.columns:
        flags["vueltas_desde_knot_value_type"] = c["turns_kvt"]
    flags["tipos_mixtos_en_grupo"] = n_kinds > 1
    flags["tipo_no_reconocido"] = c["n_?"] > 0
    only_unrecognized = (n_kinds == 0) & ((c["n_EE"] > 0) | (c["n_?"] > 0))
    c.loc[only_unrecognized, "digit"] = np.nan
    c["row_anomaly"] = _join_flags(flags)
    return c


def _join_flags(flags: pd.DataFrame) -> pd.Series:
    out = pd.Series("", index=flags.index)
    for col in flags.columns:
        out = out.where(~flags[col], out + col + ";")
    return out


def _assign_places(c: pd.DataFrame, mode: str, spacing: pd.Series | None = None) -> pd.DataFrame:
    """Devuelve c con la columna place segun el decodificador."""
    if mode == "naive":
        # la misma regla del corregido pero leyendo desde el cordon principal (ordinal 1 = unidades)
        c = c.sort_values(["CORD_ID", "CLUSTER_ORDINAL"], na_position="first").copy()
        shift = (~c.groupby("CORD_ID")["is_unit_group"].transform("first")).astype(int)
        c["place"] = c.groupby("CORD_ID").cumcount() + shift
        return c

    c = c.sort_values(["CORD_ID", "CLUSTER_ORDINAL"], ascending=[True, False], na_position="last").copy()
    c["row_in_cord"] = c.groupby("CORD_ID").cumcount()
    shift = (~c.groupby("CORD_ID")["is_unit_group"].transform("first")).astype(int)

    if mode == "corrected":
        c["place"] = c["row_in_cord"] + shift
        return c

    if mode == "positional":
        spacing = spacing.reindex(c.index)
        anchor = c.groupby("CORD_ID")["CLUSTER_START_POS"].transform("first")
        raw = ((anchor - c["CLUSTER_START_POS"]) / spacing).round()
        ok = raw.notna() & spacing.notna()
        raw = raw.where(ok, c["row_in_cord"]).astype(float)
        a = raw - c["row_in_cord"]
        b = a.groupby(c["CORD_ID"]).cummax()
        c["place"] = (b + c["row_in_cord"]).astype(int) + shift
        c["positional_used"] = ok.groupby(c["CORD_ID"]).transform("all")
        return c

    raise ValueError(mode)


def group_spacing(c: pd.DataFrame, min_diffs: int = 5, max_cv: float = 0.6) -> pd.Series:
    """Distancia tipica entre niveles decimales por grupo de cuerdas (KHIPU_ID, CORD_GROUP_ID).

    Se estima con todas las diferencias consecutivas de START_POS de las cuerdas del grupo.
    Si hay pocos datos o mucha dispersion, devuelve NaN y ese grupo cae al ordinal corregido.
    """
    s = c.sort_values(["CORD_ID", "CLUSTER_START_POS"], ascending=[True, False])
    diffs = -s.groupby("CORD_ID")["CLUSTER_START_POS"].diff()
    s = s.assign(diff=diffs)
    s = s[s["diff"] > 0]
    stats = s.groupby(["KHIPU_ID", "CORD_GROUP_ID"])["diff"].agg(["median", "std", "count"])
    reliable = (stats["count"] >= min_diffs) & ((stats["std"].fillna(0) / stats["median"]) <= max_cv)
    spacing = stats["median"].where(reliable)
    key = pd.MultiIndex.from_frame(c[["KHIPU_ID", "CORD_GROUP_ID"]])
    return pd.Series(spacing.reindex(key).to_numpy(), index=c.index)


def decode(clusters: pd.DataFrame, mode: str) -> pd.DataFrame:
    """Valor por cuerda segun el decodificador. Cuerdas sin nudos no aparecen (se tratan como NaN)."""
    c = clusters
    spacing = group_spacing(c) if mode == "positional" else None
    c = _assign_places(c, mode, spacing)

    if mode in ("corrected", "positional"):
        out_of_pos = (c["place"] > 0) & c["is_unit_group"]
        c["row_anomaly"] = c["row_anomaly"].where(~out_of_pos, c["row_anomaly"] + "tipo_unidad_fuera_de_posicion;")

    c["contrib"] = c["digit"] * (10.0 ** c["place"])
    g = c.groupby("CORD_ID")
    has_nan = c["digit"].isna().groupby(c["CORD_ID"]).any()
    value = g["contrib"].sum(min_count=1).where(~has_nan)
    out = pd.DataFrame(
        {
            "KHIPU_ID": g["KHIPU_ID"].first(),
            "value": value,
            "n_knot_groups": g.size(),
            "anomaly": g["row_anomaly"].sum(),
        }
    )
    if mode == "positional":
        out["positional_used"] = g["positional_used"].first()
    return out.reset_index()


def cord_values(tables: dict, clusters: pd.DataFrame, mode: str) -> pd.DataFrame:
    """Tabla completa por cuerda: value, has_knots, is_lower_bound y anomaly para TODAS las cuerdas."""
    dec = decode(clusters, mode)
    cord = tables["cord"][["KHIPU_ID", "CORD_ID", "TERMINATION"]]
    out = cord.merge(dec.drop(columns=["KHIPU_ID"]), on="CORD_ID", how="left")
    out["has_knots"] = out["n_knot_groups"].fillna(0) > 0
    out["is_lower_bound"] = out["TERMINATION"].fillna("").str.strip() == "B"
    out["anomaly"] = out["anomaly"].fillna("")
    out.loc[out["anomaly"].str.contains("tipo_unidad_fuera_de_posicion|num_turns_nulo|EE_sin"), "anomaly_flag"] = True
    out["anomaly_flag"] = out["anomaly_flag"].fillna(False).astype(bool)
    return out.drop(columns=["TERMINATION"])


def sum_relations(values: pd.DataFrame, tables: dict, min_sum: float = 10) -> pd.DataFrame:
    """Relaciones de suma no triviales (verdad de terreno interna de los quipus).

    Se cuentan tres tipos, siempre con suma >= min_sum y al menos 2 sumandos no nulos y no cero:
    1. cuerda colgante = suma de sus subsidiarias (PENDANT_FROM);
    2. una cuerda del grupo = suma de las demas cuerdas del mismo grupo;
    3. suma de un grupo = valor de alguna cuerda del grupo vecino (anterior o siguiente)
       o de una cuerda superior (CORD_LEVEL negativo) del mismo quipu.
    """
    cord = tables["cord"][["KHIPU_ID", "CORD_ID", "CLUSTER_ID", "PENDANT_FROM", "CORD_LEVEL"]]
    v = cord.merge(values[["CORD_ID", "value"]], on="CORD_ID", how="left")
    rel = []

    subs = v[(v["CORD_LEVEL"] >= 2) & (v["value"] > 0)]
    sub_agg = subs.groupby("PENDANT_FROM")["value"].agg(["sum", "count"])
    sub_agg = sub_agg[(sub_agg["count"] >= 2) & (sub_agg["sum"] >= min_sum)]
    parent = v.set_index("CORD_ID")["value"]
    hit = sub_agg[np.isclose(sub_agg["sum"], parent.reindex(sub_agg.index).to_numpy())]
    for cid in hit.index:
        rel.append({"KHIPU_ID": int(v.loc[v["CORD_ID"] == cid, "KHIPU_ID"].iloc[0]), "type": "colgante=suma_subsidiarias", "CORD_ID": cid})

    pend = v[(v["CORD_LEVEL"] == 1) & v["CLUSTER_ID"].notna()]
    pos = pend[pend["value"] > 0]
    gsum = pos.groupby(["KHIPU_ID", "CLUSTER_ID"])["value"].agg(["sum", "count"]).reset_index()

    m = pos.merge(gsum, on=["KHIPU_ID", "CLUSTER_ID"])
    inner = m[(m["count"] >= 3) & np.isclose(m["value"] * 2, m["sum"]) & (m["value"] >= min_sum)]
    for r in inner.itertuples():
        rel.append({"KHIPU_ID": r.KHIPU_ID, "type": "cuerda=suma_resto_del_grupo", "CORD_ID": r.CORD_ID})

    order = (
        tables["cord_cluster"][["KHIPU_ID", "CLUSTER_ID", "ORDINAL"]]
        .rename(columns={"ORDINAL": "GORD"})
    )
    gsum = gsum.merge(order, on=["KHIPU_ID", "CLUSTER_ID"], how="left")
    pend_g = pend.merge(order, on=["KHIPU_ID", "CLUSTER_ID"], how="left")
    top = v[(v["CORD_LEVEL"] < 0) & (v["value"] > 0)]
    big = gsum[(gsum["count"] >= 2) & (gsum["sum"] >= min_sum)]
    for r in big.itertuples():
        neigh = pend_g[(pend_g["KHIPU_ID"] == r.KHIPU_ID) & ((pend_g["GORD"] - r.GORD).abs() == 1)]
        cands = pd.concat([neigh[["CORD_ID", "value"]], top.loc[top["KHIPU_ID"] == r.KHIPU_ID, ["CORD_ID", "value"]]])
        match = cands[np.isclose(cands["value"], r.sum)]
        if len(match):
            rel.append({"KHIPU_ID": r.KHIPU_ID, "type": "suma_grupo=cuerda_vecina_o_superior", "CORD_ID": int(match["CORD_ID"].iloc[0])})

    return pd.DataFrame(rel, columns=["KHIPU_ID", "type", "CORD_ID"])


def decoder_comparison(tables: dict, clusters: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Corre los 3 decodificadores y compara relaciones de suma recuperadas y otras metricas."""
    rows = []
    values = {}
    for mode in DECODERS:
        vals = cord_values(tables, clusters, mode)
        values[mode] = vals
        rels = sum_relations(vals, tables)
        known = vals.loc[vals["has_knots"] & vals["value"].notna(), "value"]
        multi = known[known >= 10]
        rows.append(
            {
                "decodificador": mode,
                "relaciones_suma": len(rels),
                "colgante=suma_subsidiarias": int((rels["type"] == "colgante=suma_subsidiarias").sum()),
                "cuerda=suma_resto_del_grupo": int((rels["type"] == "cuerda=suma_resto_del_grupo").sum()),
                "suma_grupo=cuerda_vecina_o_superior": int((rels["type"] == "suma_grupo=cuerda_vecina_o_superior").sum()),
                "cuerdas_con_valor": int(len(known)),
                "pct_multiplos_de_10": round(100 * float((multi % 10 == 0).mean()), 1) if len(multi) else np.nan,
                "anomalias_tipo_unidad_fuera": int(vals["anomaly"].str.contains("tipo_unidad_fuera_de_posicion").sum()),
            }
        )
    return pd.DataFrame(rows), values
