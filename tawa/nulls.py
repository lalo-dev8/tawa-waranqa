"""Q3: demostrar que no es coincidencia.

- Nulo de orden: permuta los colgantes dentro del quipu conservando el tamano de los grupos.
- Nulo de valores: quipus sinteticos con valores muestreados del propio quipu y de todo el repositorio.
- Correccion global: repite la busqueda en todos los quipus bajo el nulo y guarda el maximo por repeticion
  (error de familia por haber buscado en todo el repositorio). Ademas, q-valores de Benjamini-Hochberg.
- Control positivo: planta el modelo en quipus sinteticos y reales y mide la tasa de deteccion.
- Control negativo: el decodificador ingenuo.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .model import MODEL
from .parser import QuipuSeq, fit_scores, group_sums

SEED = 20261129


def permute_rows(values: np.ndarray, R: int, rng: np.random.Generator) -> np.ndarray:
    return rng.permuted(np.tile(values, (R, 1)), axis=1)


def order_null(seq: QuipuSeq, R: int, rng: np.random.Generator):
    F, E = fit_scores(group_sums(permute_rows(seq.cord_values, R, rng), seq.sizes))
    return F, E


def value_null(seq: QuipuSeq, R: int, rng: np.random.Generator, pool: np.ndarray):
    """Valores muestreados con reemplazo de pool (incluye NaN en su proporcion real)."""
    vals = rng.choice(pool, size=(R, len(seq.cord_values)), replace=True)
    return fit_scores(group_sums(vals, seq.sizes))


def p_value(null: np.ndarray, obs: float) -> float:
    return float((1 + np.sum(null >= obs - 1e-12)) / (1 + len(null)))


def bh_qvalues(p: np.ndarray) -> np.ndarray:
    p = np.asarray(p, dtype=float)
    n = len(p)
    order = np.argsort(p)
    ranked = p[order] * n / np.arange(1, n + 1)
    q = np.minimum.accumulate(ranked[::-1])[::-1]
    out = np.empty(n)
    out[order] = np.minimum(q, 1.0)
    return out


def global_null(seqs: dict[int, QuipuSeq], R: int, rng: np.random.Generator):
    """R repeticiones de la busqueda completa bajo el nulo de orden.

    Devuelve la matriz F nula (R x quipus) para p-valores por quipu, el maximo por repeticion
    (correccion de familia) y el mejor error local por repeticion (bandas exacta, 1 % y 5 %)."""
    keys = sorted(seqs)
    Fmat = np.empty((R, len(keys)))
    Emat = np.empty((R, len(keys)))
    for j, k in enumerate(keys):
        F, E = order_null(seqs[k], R, rng)
        Fmat[:, j] = F
        Emat[:, j] = E
    return keys, Fmat, Emat


def plant_model(values: np.ndarray, sizes: np.ndarray, start: int, rng: np.random.Generator,
                variant: str = "exacto") -> tuple[np.ndarray, np.ndarray]:
    """Planta el modelo completo: bloque local (2+2+2 grupos = 800, 580, 500) y, a continuacion,
    el bloque estatal (1+1+1 grupos = 800, 700, 500). Devuelve valores nuevos y bandera de cota inferior."""
    v = values.copy()
    lb = np.zeros(len(v), dtype=bool)
    starts = np.concatenate([[0], np.cumsum(sizes)])
    plan = [((start, start + 2), 800), ((start + 2, start + 4), 580), ((start + 4, start + 6), 500)]
    if start + 9 <= len(sizes):
        plan += [((start + 6, start + 7), 800), ((start + 7, start + 8), 700), ((start + 8, start + 9), 500)]
    for (g0, g1), target in plan:
        idx = np.arange(starts[g0], starts[g1])
        w = rng.dirichlet(np.ones(len(idx)))
        parts = np.floor(w * target).astype(int)
        parts[rng.integers(len(idx))] += target - parts.sum()
        v[idx] = parts
    window = np.arange(starts[start], starts[start + 6])
    if variant == "rota":
        i = rng.choice(window[v[window] > 30]) if (v[window] > 30).any() else rng.choice(window)
        v[i] = v[i] - min(v[i], rng.integers(5, 25))
        lb[i] = True
    elif variant == "faltante":
        small = window[(v[window] > 0) & (v[window] <= 25)]
        i = rng.choice(small) if len(small) else rng.choice(window)
        v[i] = np.nan
        lb[i] = True
    return v, lb


def positive_control(seqs: dict[int, QuipuSeq], global_max95: float, rng: np.random.Generator,
                     n_real: int = 40, n_synth: int = 40, R: int = 200, pool: np.ndarray | None = None) -> pd.DataFrame:
    """Tasa de deteccion del modelo plantado: p de orden < 0.05 y F por encima del percentil 95 global."""
    rows = []
    eligible = [k for k, s in seqs.items() if s.n >= 9 and np.all(s.sizes >= 1)]
    real_keys = rng.choice(eligible, size=min(n_real, len(eligible)), replace=False)
    sources = [("real", int(k)) for k in real_keys] + [("sintetico", i) for i in range(n_synth)]
    for source, key in sources:
        if source == "real":
            base = seqs[key]
            sizes, values = base.sizes, base.cord_values
        else:
            n = int(rng.integers(9, 20))
            sizes = rng.integers(2, 7, size=n)
            values = rng.choice(pool, size=int(sizes.sum()), replace=True)
        start = int(rng.integers(0, len(sizes) - 9 + 1))
        for variant in ("exacto", "rota", "faltante"):
            v, _ = plant_model(values, sizes, start, rng, variant)
            obs_F, obs_E = fit_scores(group_sums(v[None, :], sizes))
            nullF, _ = fit_scores(group_sums(permute_rows(v, R, rng), sizes))
            p = p_value(nullF, obs_F[0])
            rows.append(
                {
                    "fuente": source,
                    "quipu": key,
                    "variante": variant,
                    "F": float(obs_F[0]),
                    "E_local": float(obs_E[0]),
                    "p_orden": p,
                    "detectado_local": bool(p < 0.05),
                    "detectado_global": bool(obs_F[0] > global_max95),
                }
            )
    return pd.DataFrame(rows)


def count_exact_window_sums(seqs: dict[int, QuipuSeq], target: float = MODEL.local.total, width: int = 6) -> list:
    """Ventanas de `width` grupos consecutivos cuya suma es exactamente `target` (por defecto 1,880)."""
    hits = []
    for k, s in seqs.items():
        if s.n < width:
            continue
        P = np.concatenate([[0.0], np.cumsum(s.sums)])
        for w in np.flatnonzero(np.isclose(P[width:] - P[:-width], target)):
            hits.append({"KHIPU_ID": int(k), "ventana_inicio": int(w), "sumas": [float(x) for x in s.sums[w:w + width]]})
    return hits


def expected_exact_window_sums(seqs: dict[int, QuipuSeq], R: int, rng: np.random.Generator,
                               target: float = MODEL.local.total, width: int = 6) -> float:
    """Numero esperado de ventanas que suman exactamente `target` si se reordenan las cuerdas al azar."""
    total = 0
    for s in seqs.values():
        sums = group_sums(permute_rows(s.cord_values, R, rng), s.sizes)
        P = np.concatenate([np.zeros((R, 1)), np.cumsum(sums, axis=1)], axis=1)
        total += int(np.isclose(P[:, width:] - P[:, :-width], target).sum())
    return total / R
