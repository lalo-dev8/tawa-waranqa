"""Caracteristicas por quipu: secuencia de grupos de colgantes, jerarquia, colores, calidad,
procedencia y deteccion de gemelos (quipus casi identicos que no cuentan como evidencia independiente)."""

from __future__ import annotations

from collections import Counter

import numpy as np
import pandas as pd

SIERRA_KEYWORDS = [
    "huanuco", "huánuco", "pasco", "junin", "junín", "tarma", "jauja", "ayacucho", "huari",
    "cuzco", "cusco", "leymebamba", "chachapoyas", "cajamarca", "sierra", "highland",
]


def khipu_labels(tables: dict) -> pd.DataFrame:
    km = tables["khipu_main"][
        ["KHIPU_ID", "OKR_NUM", "PROVENANCE", "REGION", "MUSEUM_NAME", "MUSEUM_DESCR", "NICKNAME", "COMPLETE",
         "CONDITIONOFKHIPU", "DUPLICATE_FLAG", "DUPLICATE_ID", "NOTES"]
    ].copy()
    for col in ["PROVENANCE", "REGION", "MUSEUM_NAME", "MUSEUM_DESCR", "NOTES", "CONDITIONOFKHIPU", "OKR_NUM"]:
        km[col] = km[col].fillna("").astype(str).str.strip().str.strip('"')
    km["OKR_NUM"] = km["OKR_NUM"].where(km["OKR_NUM"] != "", "ID" + km["KHIPU_ID"].astype(str))
    return km


def cord_colors(tables: dict) -> pd.DataFrame:
    """Color principal por cuerda (primer tramo) con RGB del diccionario de Ascher."""
    acc = tables["ascher_cord_color"]
    acc = acc[acc["PCORD_FLAG"] != 1].sort_values(["CORD_ID", "RANGE_BEG"])
    first = acc.groupby("CORD_ID").first().reset_index()[["CORD_ID", "FULL_COLOR", "COLOR_CD_1"]]
    first["FULL_COLOR"] = first["FULL_COLOR"].fillna("").astype(str).str.strip()
    return first


def color_rgb_map(tables: dict) -> dict:
    dc = tables["ascher_color_dc"].dropna(subset=["R_DEC", "G_DEC", "B_DEC"])
    return {
        str(r.AS_COLOR_CD).strip(): "#{:02x}{:02x}{:02x}".format(int(r.R_DEC * 255), int(r.G_DEC * 255), int(r.B_DEC * 255))
        for r in dc.itertuples()
    }


def pendant_table(tables: dict, values: pd.DataFrame) -> pd.DataFrame:
    """Colgantes (CORD_LEVEL 1) con valor decodificado, grupo, orden y color."""
    cord = tables["cord"][
        ["KHIPU_ID", "CORD_ID", "CLUSTER_ID", "CLUSTER_ORDINAL", "CORD_ORDINAL", "ATTACH_POS", "CORD_LEVEL",
         "PENDANT_FROM", "TERMINATION", "CORD_CLASSIFICATION", "CORD_LENGTH"]
    ]
    v = values[["CORD_ID", "value", "has_knots", "is_lower_bound", "anomaly"]]
    out = cord.merge(v, on="CORD_ID", how="left").merge(cord_colors(tables), on="CORD_ID", how="left")
    out["FULL_COLOR"] = out["FULL_COLOR"].fillna("")
    return out


def group_table(tables: dict, values: pd.DataFrame) -> pd.DataFrame:
    """Una fila por grupo de colgantes (cord_cluster con CLUSTER_LEVEL = 1), en el orden del quipu."""
    cc = tables["cord_cluster"]
    cc = cc[cc["CLUSTER_LEVEL"] == 1][["KHIPU_ID", "CLUSTER_ID", "ORDINAL", "START_POSITION", "END_POSITION", "NUM_CORDS", "SPACING"]]
    cords = pendant_table(tables, values)
    pend = cords[cords["CORD_LEVEL"] == 1]

    def colors(s):
        c = [x for x in s if x]
        return "|".join(c)

    agg = pend.groupby(["KHIPU_ID", "CLUSTER_ID"]).agg(
        n_cords=("CORD_ID", "size"),
        n_valued=("value", lambda s: int(s.notna().sum())),
        n_no_value=("value", lambda s: int(s.isna().sum())),
        n_broken=("is_lower_bound", lambda s: int(s.fillna(False).sum())),
        sum_value=("value", lambda s: float(s.sum()) if s.notna().any() else np.nan),
        colors=("FULL_COLOR", colors),
        cord_ids=("CORD_ID", lambda s: list(map(int, s))),
        values=("value", lambda s: [None if pd.isna(x) else float(x) for x in s]),
    ).reset_index()

    g = cc.merge(agg, on=["KHIPU_ID", "CLUSTER_ID"], how="left")
    g = g.sort_values(["KHIPU_ID", "ORDINAL"]).reset_index(drop=True)
    g["n_cords"] = g["n_cords"].fillna(0).astype(int)
    g["n_no_value"] = g["n_no_value"].fillna(0).astype(int)
    g["n_broken"] = g["n_broken"].fillna(0).astype(int)
    g["n_valued"] = g["n_valued"].fillna(0).astype(int)
    prev_end = g.groupby("KHIPU_ID")["END_POSITION"].shift()
    g["gap_before"] = (g["START_POSITION"] - prev_end).where(prev_end.notna(), g["SPACING"])
    g["gap_before"] = g["gap_before"].fillna(g["SPACING"])
    g["group_idx"] = g.groupby("KHIPU_ID").cumcount()
    g["dominant_color"] = g["colors"].fillna("").apply(lambda s: Counter(s.split("|")).most_common(1)[0][0] if s else "")
    # la suma es cota inferior si alguna cuerda esta rota o tiene nudos sin valor legible
    g["sum_is_lower_bound"] = (g["n_broken"] > 0) | (g["n_no_value"] > 0)
    return g


def hierarchy_table(tables: dict, values: pd.DataFrame) -> pd.DataFrame:
    """Subsidiarias y cuerdas superiores, con el valor y el colgante o grupo del que dependen."""
    cords = pendant_table(tables, values)
    subs = cords[cords["CORD_LEVEL"] >= 2].copy()
    subs["kind"] = "subsidiaria"
    top = cords[(cords["CORD_LEVEL"] < 0) | (cords["CORD_CLASSIFICATION"].fillna("").str.strip() == "T")].copy()
    top["kind"] = "superior"
    return pd.concat([subs, top], ignore_index=True)


def provenance_table(tables: dict) -> pd.DataFrame:
    km = khipu_labels(tables)
    text = (km["PROVENANCE"] + " " + km["REGION"] + " " + km["MUSEUM_DESCR"] + " " + km["NOTES"]).str.lower()
    km["is_huanuco"] = text.str.contains("huanuco|huánuco|chupaychu|chupachu")
    km["is_sierra"] = text.apply(lambda s: any(k in s for k in SIERRA_KEYWORDS))
    return km


def quality_table(tables: dict, values: pd.DataFrame) -> pd.DataFrame:
    v = values.merge(tables["cord"][["CORD_ID", "CORD_LEVEL"]], on="CORD_ID")
    q = v.groupby("KHIPU_ID").agg(
        n_cords=("CORD_ID", "size"),
        n_pendants=("CORD_LEVEL", lambda s: int((s == 1).sum())),
        pct_broken=("is_lower_bound", "mean"),
        pct_valued=("value", lambda s: float(s.notna().mean())),
        n_anomalies=("anomaly_flag", "sum"),
    )
    return q.reset_index()


def detect_twins(pendants: pd.DataFrame, min_values: int = 8, threshold: float = 0.2, min_shared: int = 4,
                 strong_shared: int = 20, n: int = 3):
    """Gemelos: pares de quipus que comparten secuencias ordenadas de valores (n-gramas de colgantes).

    DUPLICATE_FLAG no marca ninguno, asi que se detectan por contenido. Comparar multiconjuntos
    de valores confunde coincidencias de numeros chicos (1, 2, 3...) con copias; los n-gramas de
    valores consecutivos en el mismo orden si delatan una copia. Se unen con union-find y cada
    grupo de gemelos cuenta como una sola evidencia en el ranking.
    """
    p = pendants.sort_values(["KHIPU_ID", "group_order", "CLUSTER_ORDINAL"])
    grams = {}
    for k, g in p.groupby("KHIPU_ID"):
        seq = [None if pd.isna(x) else round(float(x), 3) for x in g["value"]]
        if sum(x is not None and x > 0 for x in seq) < min_values:
            continue
        s = {tuple(seq[i:i + n]) for i in range(len(seq) - n + 1)}
        s = {t for t in s if all(x is not None for x in t) and sum(t) >= 10}
        if len(s) >= 3:
            grams[k] = s

    keys = sorted(grams)
    parent = {k: k for k in keys}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    index: dict = {}
    for k in keys:
        for t in grams[k]:
            index.setdefault(t, []).append(k)
    shared = Counter()
    for owners in index.values():
        if len(owners) > 20:
            continue
        for i, a in enumerate(owners):
            for b in owners[i + 1:]:
                shared[(a, b)] += 1

    pairs = []
    for (a, b), inter in shared.items():
        j = inter / (len(grams[a]) + len(grams[b]) - inter)
        if (j >= threshold and inter >= min_shared) or (inter >= strong_shared and j >= 0.1):
            pairs.append((a, b, round(j, 3), inter))
            parent[find(a)] = find(b)

    twin_group = {k: find(k) for k in keys}
    return pd.DataFrame(pairs, columns=["KHIPU_A", "KHIPU_B", "jaccard_ngrams", "ngrams_compartidos"]), twin_group
