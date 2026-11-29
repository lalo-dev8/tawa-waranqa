"""Parser del modelo de Huanuco: busca en cada quipu la arquitectura exacta del modelo.

1. Bloque local (la pista): en cada ventana de 6 grupos consecutivos se prueban los 10 cortes
   en 3 bloques contiguos y las 6 asignaciones de esos bloques a 800, 580 y 500.
2. Bloque estatal: justo antes o despues de la ventana (hueco de hasta 1 grupo), de 3 a 6 grupos
   cortados en 800, 700 y 500.
3. Codificacion jerarquica: cuerdas individuales con valores exactos del modelo.
4. Estadistico T = 3 local + 2 estatal + jerarquia + estructura - penalizacion (componentes visibles).

Todo se vectoriza con sumas prefijas para poder repetirlo miles de veces bajo los nulos de Q3.
"""

from __future__ import annotations

import itertools
from dataclasses import dataclass

import numpy as np
import pandas as pd

from .model import FIT_LIMIT, MODEL, T_WEIGHTS, TOLERANCE_BANDS

LOCAL_N = MODEL.local.n_groups
LOCAL_PERMS = np.array(list(itertools.permutations(MODEL.local.targets)), dtype=float)  # fila 0 = orden del modelo
STATE_PERMS = np.array(list(itertools.permutations(MODEL.state.targets)), dtype=float)


def fit(E: np.ndarray) -> np.ndarray:
    """Ajuste de un bloque segun su error relativo maximo: 1 exacto, 0 desde FIT_LIMIT."""
    return np.clip(1.0 - np.asarray(E, dtype=float) / FIT_LIMIT, 0.0, 1.0)


def _cuts(k: int) -> list[tuple[int, int]]:
    return [(a, b) for a in range(1, k - 1) for b in range(a + 1, k)]


LOCAL_CUTS = np.array(_cuts(LOCAL_N))  # (10, 2)


def _state_template() -> np.ndarray:
    """Candidatos del bloque estatal relativos a una ventana que empieza en 0: (s, c1, c2, e)."""
    rows = []
    for k in range(3, MODEL.max_state_groups + 1):
        for off in range(0, MODEL.max_gap_groups + 1):
            for a, b in _cuts(k):
                s = LOCAL_N + off
                rows.append((s, s + a, s + b, s + k))  # despues de la ventana
                e = -off
                s2 = e - k
                rows.append((s2, s2 + a, s2 + b, e))  # antes de la ventana
    return np.array(rows)


STATE_TEMPLATE = _state_template()  # (80, 4)


@dataclass
class QuipuSeq:
    khipu_id: int
    group_ids: np.ndarray
    sums: np.ndarray  # suma por grupo (NaN -> 0 con bandera de cota inferior)
    sizes: np.ndarray
    cord_values: np.ndarray  # valores de colgantes en orden (NaN = sin valor)
    cord_ids: np.ndarray
    cord_lb: np.ndarray  # cuerda rota o sin valor legible
    gaps: np.ndarray
    colors: list

    @property
    def n(self) -> int:
        return len(self.sums)


def build_sequences(groups: pd.DataFrame, pendants: pd.DataFrame, min_groups: int = LOCAL_N) -> dict[int, QuipuSeq]:
    """Secuencias por quipu con grupos no vacios en orden. Los grupos sin colgantes se omiten."""
    groups = groups[groups["n_cords"] > 0].sort_values(["KHIPU_ID", "ORDINAL"])
    pend = pendants[pendants["CORD_LEVEL"] == 1]
    order = groups[["KHIPU_ID", "CLUSTER_ID", "ORDINAL"]]
    pend = pend.merge(order, on=["KHIPU_ID", "CLUSTER_ID"]).sort_values(["KHIPU_ID", "ORDINAL", "CLUSTER_ORDINAL"])
    seqs = {}
    pend_by_k = dict(tuple(pend.groupby("KHIPU_ID")))
    for k, g in groups.groupby("KHIPU_ID"):
        if len(g) < min_groups or k not in pend_by_k:
            continue
        p = pend_by_k[k]
        sizes = p.groupby("ORDINAL", sort=True).size().reindex(g["ORDINAL"]).fillna(0).astype(int).to_numpy()
        vals = p["value"].to_numpy(dtype=float)
        lb = (p["is_lower_bound"].fillna(False).to_numpy(dtype=bool)) | np.isnan(vals)
        seqs[int(k)] = QuipuSeq(
            khipu_id=int(k),
            group_ids=g["CLUSTER_ID"].to_numpy(),
            sums=group_sums(vals[None, :], sizes)[0],
            sizes=sizes,
            cord_values=vals,
            cord_ids=p["CORD_ID"].to_numpy(),
            cord_lb=lb,
            gaps=g["gap_before"].fillna(0).to_numpy(dtype=float),
            colors=g["dominant_color"].fillna("").tolist(),
        )
    return seqs


def group_sums(values: np.ndarray, sizes: np.ndarray) -> np.ndarray:
    """values (R, m) -> sumas por grupo (R, n). Un campo vacio no es cero: aqui suma como 0 pero
    el grupo queda marcado como cota inferior aparte."""
    v = np.nan_to_num(values, nan=0.0)
    idx = np.concatenate([[0], np.cumsum(sizes)[:-1]])
    return np.add.reduceat(v, idx, axis=1)


def _errors(P: np.ndarray, cand: np.ndarray, perms: np.ndarray, valid: np.ndarray | None = None):
    """P (R, n+1) sumas prefijas; cand (..., 4) indices absolutos (s, c1, c2, e).
    Devuelve error relativo maximo por candidato (R, ...) y la permutacion ganadora."""
    shape = cand.shape[:-1]
    c = cand.reshape(-1, 4)
    if valid is not None:
        c = np.where(valid.reshape(-1, 1), c, 0)
    lo = P[:, c[:, [0, 1, 2]]]
    hi = P[:, c[:, [1, 2, 3]]]
    B = hi - lo  # (R, C, 3)
    err = np.abs(B[:, :, None, :] - perms[None, None, :, :]) / perms[None, None, :, :]
    err = err.max(axis=3)  # (R, C, 6)
    best_perm = err.argmin(axis=2)
    best = err.min(axis=2)
    if valid is not None:
        best = np.where(valid.reshape(1, -1), best, np.inf)
    return best.reshape((P.shape[0],) + shape), best_perm.reshape((P.shape[0],) + shape), B.reshape((P.shape[0],) + shape + (3,))


def _candidates(n: int):
    W = n - LOCAL_N + 1
    w = np.arange(W)
    local = np.stack(
        [np.repeat(w[:, None], 10, 1), w[:, None] + LOCAL_CUTS[None, :, 0], w[:, None] + LOCAL_CUTS[None, :, 1],
         np.repeat((w + LOCAL_N)[:, None], 10, 1)],
        axis=-1,
    )  # (W, 10, 4)
    state = w[:, None, None] + STATE_TEMPLATE[None, :, :]  # (W, 80, 4)
    valid = (state[..., 0] >= 0) & (state[..., 3] <= n)
    return local, state, valid


def fit_scores(sums: np.ndarray, chunk_budget: float = 4e6):
    """sums (R, n) -> por fila: F = 3 L + 2 S maximo sobre ventanas, y el mejor error local.

    L = fit(E_local), S = fit(E_state) con fit(E) = max(0, 1 - E / 0.25). F es el estadistico numerico
    que se compara contra los nulos (los componentes de jerarquia y estructura solo entran en T).
    """
    R, n = sums.shape
    local, state, valid = _candidates(n)
    W = local.shape[0]
    per_row = W * (10 + 80) * 6 * 3
    chunk = max(1, int(chunk_budget // per_row))
    F = np.empty(R)
    Emin = np.empty(R)
    for i in range(0, R, chunk):
        s = sums[i:i + chunk]
        P = np.concatenate([np.zeros((s.shape[0], 1)), np.cumsum(s, axis=1)], axis=1)
        el, _, _ = _errors(P, local, LOCAL_PERMS)
        el = el.min(axis=2)  # (r, W)
        es, _, _ = _errors(P, state, STATE_PERMS, valid)
        es = es.min(axis=2)
        Fw = T_WEIGHTS["local"] * fit(el) + T_WEIGHTS["state"] * fit(es)
        F[i:i + chunk] = Fw.max(axis=1)
        Emin[i:i + chunk] = el.min(axis=1)
    return F, Emin


def analyze(seq: QuipuSeq, hierarchy: pd.DataFrame | None = None) -> dict:
    """Detalle completo del mejor ajuste observado de un quipu (para el ranking y la app)."""
    n = seq.n
    P = np.concatenate([[0.0], np.cumsum(seq.sums)])[None, :]
    local, state, valid = _candidates(n)
    el, lperm, lB = _errors(P, local, LOCAL_PERMS)
    es, sperm, sB = _errors(P, state, STATE_PERMS, valid)
    el, lperm, lB, es, sperm, sB = el[0], lperm[0], lB[0], es[0], sperm[0], sB[0]

    lcut = el.argmin(axis=1)
    el_w = el.min(axis=1)
    scand = es.argmin(axis=1)
    es_w = es.min(axis=1)
    Lw = fit(el_w)
    Sw = fit(es_w)
    Fw = T_WEIGHTS["local"] * Lw + T_WEIGHTS["state"] * Sw
    w = int(np.argmax(Fw))
    c = int(lcut[w])
    s_idx, c1, c2, e_idx = (int(x) for x in local[w, c])
    perm = LOCAL_PERMS[lperm[w, c]]
    blocks_local = [
        {"bloque": i + 1, "grupos": list(range(lo, hi)), "suma": float(lB[w, c, i]), "objetivo": float(perm[i])}
        for i, (lo, hi) in enumerate([(s_idx, c1), (c1, c2), (c2, e_idx)])
    ]
    sc = int(scand[w])
    ss, sc1, sc2, se = (int(x) for x in state[w, sc])
    sperm_v = STATE_PERMS[sperm[w, sc]]
    blocks_state = [
        {"bloque": i + 1, "grupos": list(range(lo, hi)), "suma": float(sB[w, sc, i]), "objetivo": float(sperm_v[i])}
        for i, (lo, hi) in enumerate([(ss, sc1), (sc1, sc2), (sc2, se)])
    ] if np.isfinite(es_w[w]) else []

    # penalizacion: fraccion de colgantes de la ventana rotos o sin valor
    starts = np.concatenate([[0], np.cumsum(seq.sizes)])
    cords_in = slice(starts[s_idx], starts[e_idx])
    penalty = float(seq.cord_lb[cords_in].mean()) if seq.sizes[s_idx:e_idx].sum() else 1.0

    # estructura: espacios en los limites de bloque vs internos, y color compartido en los 6 grupos
    gaps = seq.gaps
    boundary = [gaps[c1], gaps[c2]]
    internal = [gaps[i] for i in range(s_idx + 1, e_idx) if i not in (c1, c2)]
    gap_score = float(np.mean([b > max(internal) for b in boundary])) if internal else 0.0
    cols = [x for x in seq.colors[s_idx:e_idx] if x]
    color_share = max((cols.count(x) for x in set(cols)), default=0) / LOCAL_N
    structure = 0.5 * gap_score + 0.5 * color_share

    # jerarquia: cuerdas con valores exactos del modelo dentro o junto a la ventana
    hier_hits = []
    if hierarchy is not None and len(hierarchy):
        h = hierarchy[hierarchy["KHIPU_ID"] == seq.khipu_id]
        near_groups = set(seq.group_ids[max(0, s_idx - 1):min(n, e_idx + 1)])
        win_cords = set(seq.cord_ids[cords_in])
        for r in h.itertuples():
            if r.value in MODEL.hierarchy_targets:
                where = "superior" if r.kind == "superior" else (
                    "subsidiaria_en_ventana" if r.PENDANT_FROM in win_cords else "otra")
                hier_hits.append({"CORD_ID": int(r.CORD_ID), "valor": float(r.value), "tipo": r.kind, "ubicacion": where})
        pend_hits = [
            {"CORD_ID": int(cid), "valor": float(v), "tipo": "colgante", "ubicacion": "colgante_en_ventana"}
            for cid, v in zip(seq.cord_ids[cords_in], seq.cord_values[cords_in]) if v in MODEL.hierarchy_targets
        ]
        hier_hits += pend_hits
    expected = [x for x in hier_hits if x["ubicacion"] in ("superior", "subsidiaria_en_ventana", "colgante_en_ventana")]
    hierarchy_score = min(1.0, len({x["valor"] for x in expected}) / 3)

    E_local = float(el_w[w])
    E_state = float(es_w[w])
    band = next((name for name, tol in TOLERANCE_BANDS.items() if E_local <= tol + 1e-12), "fuera_de_banda")
    local_lb = [bool(seq.cord_lb[starts[g]:starts[g + 1]].any()) for g in range(s_idx, e_idx)]
    T = (
        T_WEIGHTS["local"] * float(Lw[w]) + T_WEIGHTS["state"] * float(Sw[w]) + T_WEIGHTS["hierarchy"] * hierarchy_score
        + T_WEIGHTS["structure"] * structure + T_WEIGHTS["penalty"] * penalty
    )
    return {
        "KHIPU_ID": seq.khipu_id,
        "n_grupos": n,
        "ventana_inicio": s_idx,
        "F": float(Fw[w]),
        "T": T,
        "L_local": float(Lw[w]),
        "S_estatal": float(Sw[w]),
        "H_jerarquia": hierarchy_score,
        "G_estructura": structure,
        "P_penalizacion": penalty,
        "E_local": E_local,
        "E_estatal": E_state,
        "banda_local": band,
        "orden_local": "-".join(str(int(x)) for x in perm),
        "orden_es_modelo": bool(lperm[w, c] == 0),
        "bloques_local": blocks_local,
        "bloques_estatal": blocks_state,
        "sumas_ventana": [float(x) for x in seq.sums[s_idx:e_idx]],
        "grupos_cota_inferior": local_lb,
        "gap_score": gap_score,
        "color_share": color_share,
        "jerarquia_hits": hier_hits,
        "total_local": float(sum(b["suma"] for b in blocks_local)),
        "total_estatal": float(sum(b["suma"] for b in blocks_state)) if blocks_state else None,
    }


def exact_target_cords(values: pd.DataFrame, tables: dict) -> pd.DataFrame:
    """Todas las cuerdas del repositorio con valor exacto igual a un numero del modelo."""
    cord = tables["cord"][["KHIPU_ID", "CORD_ID", "CORD_LEVEL", "CORD_CLASSIFICATION"]]
    v = values[["CORD_ID", "value", "is_lower_bound"]].merge(cord, on="CORD_ID")
    hits = v[v["value"].isin(MODEL.hierarchy_targets)].copy()
    hits["tipo"] = np.select(
        [hits["CORD_LEVEL"] < 0, hits["CORD_LEVEL"] == 1, hits["CORD_LEVEL"] >= 2], ["superior", "colgante", "subsidiaria"], "otra"
    )
    return hits
