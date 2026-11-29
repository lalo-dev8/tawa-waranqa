"""Pipeline completo: python -m tawa.pipeline [--global-reps 200] [--top-perms 1000] [--top-k 12]

Genera results/ (parquet y json) que la app lee sin recalcular nada.
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd

from . import decoder as dec
from . import features as F
from . import nulls as N
from . import parser as P
from .db import load_all
from .model import MODEL, T_WEIGHTS, TOLERANCE_BANDS

RESULTS = Path(__file__).resolve().parent.parent / "results"
MAIN_DECODER = "positional"


def _log(msg: str, t0: float) -> None:
    print(f"[{time.time() - t0:6.1f}s] {msg}", flush=True)


def _jsonable(o):
    if isinstance(o, dict):
        return {str(k): _jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_jsonable(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        return None if not np.isfinite(o) else float(o)
    if isinstance(o, np.bool_):
        return bool(o)
    if isinstance(o, np.ndarray):
        return _jsonable(o.tolist())
    return o


def sixth_reason(fifth: dict, sixth: dict) -> str:
    if sixth["p_orden"] > fifth["p_orden"] + 1e-12:
        return (
            f"Queda fuera porque su p-valor de orden ({sixth['p_orden']:.4f}) es mayor que el del quinto "
            f"({fifth['p_orden']:.4f}): su patron es mas facil de obtener por azar reordenando sus propias cuerdas."
        )
    return (
        f"Empata en p-valor con el quinto ({sixth['p_orden']:.4f}) y queda fuera por el desempate con T "
        f"({sixth['T']:.3f} frente a {fifth['T']:.3f})."
    )


def run(global_reps: int = 200, top_perms: int = 1000, top_k: int = 12, seed: int = N.SEED) -> dict:
    t0 = time.time()
    RESULTS.mkdir(exist_ok=True)
    rng = np.random.default_rng(seed)
    tables = load_all()
    _log("tablas cargadas", t0)

    # Paso 1: decodificadores
    clusters = dec.build_cluster_table(tables)
    comparison, values_by = dec.decoder_comparison(tables, clusters)
    comparison.to_parquet(RESULTS / "decoders.parquet")
    values = values_by[MAIN_DECODER]
    values.to_parquet(RESULTS / "cord_values.parquet")
    _log("decodificadores comparados", t0)

    # Paso 2: caracteristicas
    labels = F.provenance_table(tables)
    groups = F.group_table(tables, values)
    pendants = F.pendant_table(tables, values)
    hierarchy = F.hierarchy_table(tables, values)
    quality = F.quality_table(tables, values)
    order = tables["cord_cluster"][["CLUSTER_ID", "ORDINAL"]].rename(columns={"ORDINAL": "group_order"})
    twins, twin_group = F.detect_twins(pendants[pendants["CORD_LEVEL"] == 1].merge(order, on="CLUSTER_ID", how="left"))
    groups.drop(columns=["cord_ids", "values"]).to_parquet(RESULTS / "groups.parquet")
    pendants.to_parquet(RESULTS / "pendants.parquet")
    labels.to_parquet(RESULTS / "khipus.parquet")
    quality.to_parquet(RESULTS / "quality.parquet")
    twins.to_parquet(RESULTS / "twins.parquet")
    _log(f"caracteristicas: {len(groups)} grupos, {len(twins)} pares de gemelos", t0)

    # Paso 3: parser (Q2)
    seqs = P.build_sequences(groups, pendants)
    observed = {k: P.analyze(s, hierarchy) for k, s in seqs.items()}
    _log(f"parser: {len(seqs)} quipus con >= 6 grupos", t0)

    # Paso 4: nulos y correccion global (Q3)
    keys, Fnull, Enull = N.global_null(seqs, global_reps, rng)
    maxF = Fnull.max(axis=1)
    minE = Enull.min(axis=1)
    obsF = np.array([observed[k]["F"] for k in keys])
    p_order = np.array([N.p_value(Fnull[:, j], obsF[j]) for j in range(len(keys))])
    p_fwer = np.array([N.p_value(maxF, f) for f in obsF])
    q_bh = N.bh_qvalues(p_order)
    _log(f"nulo global: {global_reps} repeticiones de la busqueda completa", t0)

    cand = pd.DataFrame(
        [{k2: v for k2, v in observed[k].items() if not isinstance(v, (list, dict))} for k in keys]
    )
    cand["p_orden"] = p_order
    cand["p_familia"] = p_fwer
    cand["q_bh"] = q_bh
    cand["n_perm_orden"] = global_reps
    cand["twin_group"] = cand["KHIPU_ID"].map(twin_group).fillna(cand["KHIPU_ID"]).astype(int)

    # refinamiento de los mejores con mas permutaciones y nulos de valores
    pool_global = pendants.loc[pendants["CORD_LEVEL"] == 1, "value"].to_numpy(dtype=float)
    # Elegible para el ranking: el bloque local (la pista) esta identificado, sus 3 bloques a menos de 25 %.
    cand["elegible"] = cand["L_local"] > 0
    best_state = cand.sort_values("S_estatal", ascending=False).head(1)
    prelim = pd.concat([cand[cand["elegible"]].sort_values(["p_orden", "T"], ascending=[True, False]).head(top_k), best_state])
    for k in prelim["KHIPU_ID"].unique():
        s = seqs[k]
        i = cand.index[cand["KHIPU_ID"] == k][0]
        fo, _ = N.order_null(s, top_perms, rng)
        fv_own, _ = N.value_null(s, top_perms, rng, s.cord_values)
        fv_glob, _ = N.value_null(s, top_perms, rng, pool_global)
        f_obs = observed[k]["F"]
        cand.loc[i, "p_orden"] = N.p_value(np.concatenate([fo, Fnull[:, keys.index(k)]]), f_obs)
        cand.loc[i, "n_perm_orden"] = top_perms + global_reps
        cand.loc[i, "p_valores_propios"] = N.p_value(fv_own, f_obs)
        cand.loc[i, "p_valores_globales"] = N.p_value(fv_glob, f_obs)
    cand["q_bh"] = N.bh_qvalues(cand["p_orden"].to_numpy())
    _log(f"refinamiento de los {top_k} mejores con {top_perms} permutaciones", t0)

    # Ranking: p-valor de orden, desempate T; un grupo de gemelos cuenta una sola vez
    cand = cand.merge(labels[["KHIPU_ID", "OKR_NUM", "PROVENANCE", "REGION", "MUSEUM_NAME", "is_huanuco", "is_sierra"]], on="KHIPU_ID")
    cand = cand.merge(quality, on="KHIPU_ID", how="left")
    ranked = cand[cand["elegible"]].sort_values(["p_orden", "T"], ascending=[True, False])
    ranked["gemelo_de_mejor"] = ranked.duplicated("twin_group")
    ranking = ranked[~ranked["gemelo_de_mejor"]].reset_index(drop=True)
    mention = cand.loc[cand["KHIPU_ID"] == int(best_state["KHIPU_ID"].iloc[0])].iloc[0].to_dict()
    ranking["rank"] = np.arange(1, len(ranking) + 1)
    cand.to_parquet(RESULTS / "candidates.parquet")
    ranking.to_parquet(RESULTS / "ranking.parquet")

    top6 = ranking.head(6)
    details = {int(k): observed[int(k)] for k in list(top6["KHIPU_ID"]) + [mention["KHIPU_ID"]]}
    top_records = top6.to_dict("records")
    sixth = sixth_reason(top_records[4], top_records[5]) if len(top_records) >= 6 else ""

    # bandas de tolerancia: probabilidad de que algun quipu alcance la banda bajo el nulo
    obs_minE = min(o["E_local"] for o in observed.values())
    bands = {
        name: {
            "quipus_observados": int(sum(o["E_local"] <= tol + 1e-12 for o in observed.values())),
            "p_familia_algun_quipu": float((1 + np.sum(minE <= tol + 1e-12)) / (1 + len(minE))),
        }
        for name, tol in TOLERANCE_BANDS.items()
    }

    # Control positivo
    pc = N.positive_control(seqs, float(np.quantile(maxF, 0.95)), rng, pool=pool_global)
    pc.to_parquet(RESULTS / "positive_control.parquet")
    pc_summary = pc.groupby(["fuente", "variante"])[["detectado_local", "detectado_global"]].mean().reset_index()
    _log("control positivo", t0)

    # Control negativo: decodificador ingenuo
    naive_vals = values_by["naive"]
    g_naive = F.group_table(tables, naive_vals)
    seqs_naive = P.build_sequences(g_naive, F.pendant_table(tables, naive_vals))
    named = labels[labels["OKR_NUM"].isin(["KH0504", "KH0492", "KH0164"])][["KHIPU_ID", "OKR_NUM"]]
    totals = {}
    for r in named.itertuples():
        totals[r.OKR_NUM] = {
            m: float(values_by[m].loc[values_by[m]["KHIPU_ID"] == r.KHIPU_ID, "value"].sum()) for m in dec.DECODERS
        }
    lab_okr = labels.set_index("KHIPU_ID")["OKR_NUM"]
    hits_naive = N.count_exact_window_sums(seqs_naive)
    hits_main = N.count_exact_window_sums(seqs)
    for h in hits_naive + hits_main:
        h["OKR_NUM"] = lab_okr.get(h["KHIPU_ID"], "")
    exact_1880 = {
        "ingenuo": hits_naive,
        "principal": hits_main,
        "esperado_por_azar_principal": N.expected_exact_window_sums(seqs, 50, rng),
        "esperado_por_azar_ingenuo": N.expected_exact_window_sums(seqs_naive, 50, rng),
    }
    naive_obs = sorted(((P.fit_scores(s.sums[None, :])[0][0], k) for k, s in seqs_naive.items()), reverse=True)[:5]
    naive_top = []
    for f_obs, k in naive_obs:
        fo, _ = N.order_null(seqs_naive[k], 500, rng)
        naive_top.append({"KHIPU_ID": int(k), "OKR_NUM": labels.set_index("KHIPU_ID").loc[k, "OKR_NUM"],
                          "F": float(f_obs), "p_orden": N.p_value(fo, f_obs), "p_familia": N.p_value(maxF, f_obs)})
    _log("control negativo", t0)

    # Jerarquia: cuerdas con valores exactos del modelo en todo el repositorio
    exact = P.exact_target_cords(values, tables)
    exact.to_parquet(RESULTS / "exact_target_cords.parquet")

    # Datos para dibujar: grupos de nudos con su posicion
    kc = clusters[["CORD_ID", "CLUSTER_ID", "CLUSTER_ORDINAL", "CLUSTER_START_POS", "digit", "is_unit_group",
                   "n_S", "n_L", "n_E", "n_LL", "n_BL", "n_SP", "n_TF", "n_EE", "turns_sum", "KHIPU_ID"]]
    kc.to_parquet(RESULTS / "knot_clusters.parquet")
    (RESULTS / "colors.json").write_text(json.dumps(F.color_rgb_map(tables)), encoding="utf-8")
    np.save(RESULTS / "null_maxF.npy", maxF)
    np.save(RESULTS / "null_minE.npy", minE)

    summary = {
        "generado": time.strftime("%Y-%m-%d %H:%M:%S"),
        "seed": seed,
        "decodificador_principal": MAIN_DECODER,
        "modelo": {"local": list(MODEL.local.targets), "estatal": list(MODEL.state.targets), "total": MODEL.total,
                   "unidad": MODEL.unit, "pesos_T": T_WEIGHTS},
        "n_quipus": int(len(labels)),
        "n_quipus_con_6_grupos": int(len(seqs)),
        "global_reps": global_reps,
        "top_perms": top_perms,
        "max_F_nulo_p95": float(np.quantile(maxF, 0.95)),
        "mejor_F_observado": float(obsF.max()),
        "p_familia_mejor": float(N.p_value(maxF, obsF.max())),
        "mejor_E_local_observado": float(obs_minE),
        "bandas": bands,
        "n_elegibles": int(cand["elegible"].sum()),
        "top6": top_records,
        "top6_detalle": details,
        "sexto_razon": sixth,
        "mencion_estatal": mention,
        "control_positivo": pc_summary.to_dict("records"),
        "control_negativo": {"totales_quipus_1880": totals, "ventanas_6_grupos_suma_1880": exact_1880, "top_ingenuo": naive_top},
        "decodificadores": comparison.to_dict("records"),
        "gemelos": twins.assign(
            A=twins["KHIPU_A"].map(labels.set_index("KHIPU_ID")["OKR_NUM"]),
            B=twins["KHIPU_B"].map(labels.set_index("KHIPU_ID")["OKR_NUM"]),
        ).to_dict("records"),
        "procedencia": {
            "huanuco": labels.loc[labels["is_huanuco"], "OKR_NUM"].tolist(),
            "sierra": labels.loc[labels["is_sierra"], ["OKR_NUM", "PROVENANCE", "REGION"]].to_dict("records"),
        },
        "cuerdas_valor_exacto_modelo": exact.groupby(["value", "tipo"]).size().reset_index(name="n").to_dict("records"),
        "segundos": round(time.time() - t0, 1),
    }
    (RESULTS / "summary.json").write_text(json.dumps(_jsonable(summary), ensure_ascii=False, indent=2), encoding="utf-8")
    _log("listo: results/summary.json", t0)
    return summary


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--global-reps", type=int, default=200)
    ap.add_argument("--top-perms", type=int, default=1000)
    ap.add_argument("--top-k", type=int, default=12)
    ap.add_argument("--seed", type=int, default=N.SEED)
    a = ap.parse_args()
    run(a.global_reps, a.top_perms, a.top_k, a.seed)


if __name__ == "__main__":
    main()
