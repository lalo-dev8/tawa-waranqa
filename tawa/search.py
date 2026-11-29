"""Q1: buscador de patrones de posicion y valor en las secuencias de grupos de colgantes."""

from __future__ import annotations

import itertools

import numpy as np
import pandas as pd


def search(groups: pd.DataFrame, targets: list[float], n_groups: int = 6, tolerance: float = 0.0,
           ordered: bool = False, only_lower: bool = False) -> pd.DataFrame:
    """Ventanas de n_groups grupos consecutivos que se cortan en len(targets) bloques contiguos cuyas
    sumas coinciden con los objetivos (en orden o en cualquier orden) con error relativo <= tolerance.

    only_lower: si True, una suma solo puede quedar por debajo del objetivo cuando el bloque
    tiene cuerdas rotas o sin valor (cota inferior)."""
    k = len(targets)
    if k < 1 or n_groups < k:
        return pd.DataFrame()
    cuts = [c for c in itertools.combinations(range(1, n_groups), k - 1)]
    perms = [tuple(targets)] if ordered else sorted(set(itertools.permutations(targets)))
    T = np.array(perms, dtype=float)  # (p, k)
    rows = []
    g = groups[groups["n_cords"] > 0].sort_values(["KHIPU_ID", "ORDINAL"])
    for khipu_id, gk in g.groupby("KHIPU_ID"):
        sums = gk["sum_value"].fillna(0).to_numpy(dtype=float)
        lb = gk["sum_is_lower_bound"].fillna(False).to_numpy(dtype=bool)
        n = len(sums)
        if n < n_groups:
            continue
        P = np.concatenate([[0.0], np.cumsum(sums)])
        Lb = np.concatenate([[0], np.cumsum(lb)])
        for w in range(n - n_groups + 1):
            for cut in cuts:
                edges = [w, *[w + c for c in cut], w + n_groups]
                B = np.array([P[edges[i + 1]] - P[edges[i]] for i in range(k)])
                blk_lb = np.array([Lb[edges[i + 1]] - Lb[edges[i]] > 0 for i in range(k)])
                err = np.abs(B[None, :] - T) / T
                if only_lower:
                    above = B[None, :] > T * (1 + 1e-12)
                    below_unexplained = (B[None, :] < T) & ~blk_lb[None, :]
                    err = np.where(above | below_unexplained, np.where(err == 0, 0, np.inf), err)
                e = err.max(axis=1)
                j = int(np.argmin(e))
                if e[j] <= tolerance + 1e-12:
                    rows.append({
                        "KHIPU_ID": int(khipu_id),
                        "ventana_inicio": w,
                        "cortes": "|".join(str(c) for c in cut),
                        "sumas_bloques": " + ".join(str(int(x)) for x in B),
                        "objetivos": " + ".join(str(int(x)) for x in T[j]),
                        "error_max": float(e[j]),
                        "grupos": [int(x) for x in range(w, w + n_groups)],
                        "bloques": [list(range(edges[i], edges[i + 1])) for i in range(k)],
                        "objetivo_por_bloque": [float(x) for x in T[j]],
                        "suma_por_bloque": [float(x) for x in B],
                        "cota_inferior": bool(blk_lb.any()),
                    })
    out = pd.DataFrame(rows)
    if len(out):
        out = out.sort_values(["error_max", "KHIPU_ID"]).drop_duplicates(["KHIPU_ID", "ventana_inicio"]).reset_index(drop=True)
    return out
