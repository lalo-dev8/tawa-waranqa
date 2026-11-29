"""Dibujo de un quipu con Plotly: cordon principal horizontal, colgantes con su color real,
nudos en su START_POS, subsidiarias desplazadas, cuerdas superiores arriba, espacios entre grupos
proporcionales al espaciado, y los bloques del parser resaltados con sus sumas."""

from __future__ import annotations

import re

import numpy as np
import pandas as pd
import plotly.graph_objects as go

LOCAL_FILL = "rgba(214, 140, 40, 0.16)"
LOCAL_LINE = "#b8741a"
STATE_FILL = "rgba(40, 110, 180, 0.14)"
STATE_LINE = "#2a6db3"
DEFAULT_CORD = "#a89f91"
GAP_SCALE = 0.6
GAP_CAP = 6.0
MAX_LEN = 60.0


def split_colors(full_color: str) -> list[str]:
    """'AB:W' o 'MB-W' -> ['AB', 'W']. Los operadores de Ascher (:, -, /) indican colores combinados."""
    if not full_color:
        return []
    return [c for c in re.split(r"[:\-/*%]", full_color) if c][:3]


def layout_pendants(pendants: pd.DataFrame, groups: pd.DataFrame) -> pd.DataFrame:
    """Posicion x de cada colgante: secuencial dentro del grupo, con espacio entre grupos proporcional al espaciado."""
    g = groups[groups["n_cords"] > 0].sort_values("ORDINAL").reset_index(drop=True)
    g["seq_idx"] = np.arange(len(g))
    p = pendants[pendants["CORD_LEVEL"] == 1].merge(g[["CLUSTER_ID", "seq_idx", "gap_before", "ORDINAL"]], on="CLUSTER_ID")
    p = p.sort_values(["seq_idx", "CLUSTER_ORDINAL"]).reset_index(drop=True)
    xs = []
    x = 0.0
    last = None
    for r in p.itertuples():
        if r.seq_idx != last:
            if last is not None:
                x += 1.0 + min(GAP_CAP, max(0.0, float(r.gap_before or 0)) * GAP_SCALE)
            last = r.seq_idx
        else:
            x += 1.0
        xs.append(x)
    p["x"] = xs
    return p


def _lines_by_color(segments: list[tuple[float, float, float, float, str]]) -> list[go.Scatter]:
    by: dict[str, tuple[list, list]] = {}
    for x0, y0, x1, y1, col in segments:
        xs, ys = by.setdefault(col, ([], []))
        xs += [x0, x1, None]
        ys += [y0, y1, None]
    return [go.Scatter(x=xs, y=ys, mode="lines", line=dict(color=c, width=2.2), hoverinfo="skip", showlegend=False)
            for c, (xs, ys) in by.items()]


def render_khipu(khipu_id: int, pendants: pd.DataFrame, groups: pd.DataFrame, knots: pd.DataFrame,
                 color_map: dict, analysis: dict | None = None, title: str = "", height: int = 520) -> go.Figure:
    pend_k = pendants[pendants["KHIPU_ID"] == khipu_id]
    groups_k = groups[groups["KHIPU_ID"] == khipu_id]
    knots_k = knots[knots["KHIPU_ID"] == khipu_id]
    p = layout_pendants(pend_k, groups_k)
    fig = go.Figure()
    if p.empty:
        fig.update_layout(title="Sin colgantes registrados", height=200)
        return fig

    segments = []
    xpos = dict(zip(p["CORD_ID"], p["x"]))

    def cord_len(v):
        return float(min(MAX_LEN, v)) if pd.notna(v) and v > 0 else 30.0

    for r in p.itertuples():
        cols = split_colors(r.FULL_COLOR) or [""]
        L = cord_len(r.CORD_LENGTH)
        for j, c in enumerate(cols):
            off = (j - (len(cols) - 1) / 2) * 0.14
            segments.append((r.x + off, 0, r.x + off, -L, color_map.get(c, DEFAULT_CORD)))

    # subsidiarias (desplazadas a la derecha de su colgante) y cuerdas superiores (hacia arriba)
    subs = pend_k[pend_k["CORD_LEVEL"] >= 2]
    parent_x = dict(xpos)
    sub_points = []
    for level in sorted(subs["CORD_LEVEL"].unique()):
        for r in subs[subs["CORD_LEVEL"] == level].itertuples():
            if r.PENDANT_FROM not in parent_x:
                continue
            x0 = parent_x[r.PENDANT_FROM] + 0.35
            parent_x[r.CORD_ID] = x0
            y0 = -float(r.ATTACH_POS) if pd.notna(r.ATTACH_POS) else -3.0
            L = cord_len(r.CORD_LENGTH) * 0.6
            col = color_map.get((split_colors(r.FULL_COLOR) or [""])[0], DEFAULT_CORD)
            segments.append((x0, y0, x0, y0 - L, col))
            sub_points.append((x0, y0 - L, r.value, r.CORD_ID))
    tops = pend_k[pend_k["CORD_LEVEL"] < 0]
    span = p["x"].max() - p["x"].min() + 1
    for i, r in enumerate(tops.itertuples()):
        x0 = p["x"].min() + (i + 0.5) * span / len(tops)
        col = color_map.get((split_colors(r.FULL_COLOR) or [""])[0], DEFAULT_CORD)
        segments.append((x0, 0, x0, cord_len(r.CORD_LENGTH) * 0.5, col))
        sub_points.append((x0, cord_len(r.CORD_LENGTH) * 0.5, r.value, r.CORD_ID))
        parent_x[r.CORD_ID] = x0

    for tr in _lines_by_color(segments):
        fig.add_trace(tr)

    # cordon principal
    fig.add_trace(go.Scatter(x=[p["x"].min() - 1.5, p["x"].max() + 1.5], y=[0, 0], mode="lines",
                             line=dict(color="#6b5b45", width=6), hoverinfo="skip", showlegend=False))

    # nudos
    k = knots_k[knots_k["CORD_ID"].isin(parent_x.keys())].copy()
    if len(k):
        k["x"] = k["CORD_ID"].map(parent_x)
        top_ids = set(tops["CORD_ID"])
        k["sign"] = np.where(k["CORD_ID"].isin(top_ids), 1.0, -1.0)
        k["y"] = k["sign"] * k["CLUSTER_START_POS"].fillna(0).clip(upper=MAX_LEN)
        sx, sy = [], []
        for r in k[k["n_S"] > 0].itertuples():
            for j in range(int(r.n_S)):
                sx.append(r.x)
                sy.append(r.y + r.sign * 0.45 * j)
        fig.add_trace(go.Scatter(x=sx, y=sy, mode="markers", marker=dict(size=4, color="#2b2118"), name="nudo simple (S)", hoverinfo="skip"))
        longs = k[(k["n_L"] + k["n_BL"] + k["n_SP"] + k["n_LL"]) > 0]
        fig.add_trace(go.Scatter(x=longs["x"], y=longs["y"], mode="markers", name="nudo largo (L): vueltas",
                                 marker=dict(symbol="line-ns", size=14, line=dict(width=3, color="#2b2118")),
                                 text=[f"L {int(t)} vueltas" for t in longs["turns_sum"]], hoverinfo="text"))
        eights = k[(k["n_E"] + k["n_TF"]) > 0]
        fig.add_trace(go.Scatter(x=eights["x"], y=eights["y"], mode="markers", name="figura de ocho (E)",
                                 marker=dict(symbol="hourglass", size=9, color="#2b2118"), hoverinfo="skip"))

    # valores de los colgantes (hover)
    fig.add_trace(go.Scatter(
        x=p["x"], y=[-cord_len(v) - 1.5 for v in p["CORD_LENGTH"]], mode="markers", marker=dict(size=7, opacity=0),
        text=[f"cuerda {int(c)}<br>valor: {'sin nudos' if pd.isna(v) else int(v)}{' (rota: cota inferior)' if lb else ''}"
              f"<br>color: {fc or 'sin dato'}" for c, v, lb, fc in zip(p["CORD_ID"], p["value"], p["is_lower_bound"].fillna(False), p["FULL_COLOR"])],
        hoverinfo="text", showlegend=False))

    # sumas por grupo bajo el dibujo
    gx = p.groupby("seq_idx").agg(x0=("x", "min"), x1=("x", "max"), s=("value", lambda s: s.sum() if s.notna().any() else np.nan))
    y_sum = -MAX_LEN - 6
    fig.add_trace(go.Scatter(x=(gx["x0"] + gx["x1"]) / 2, y=[y_sum] * len(gx), mode="text",
                             text=["" if pd.isna(s) else f"{int(s)}" for s in gx["s"]], textfont=dict(size=10, color="#5a4a3a"),
                             hoverinfo="skip", showlegend=False))

    # bloques del parser
    if analysis:
        # un bloque solo se resalta si su ajuste es mayor que cero (error maximo < 25 %)
        show_local = analysis.get("L_local", 1.0) > 0
        show_state = analysis.get("S_estatal", 1.0) > 0
        for blocks, fill, line, label in [(analysis.get("bloques_local") if show_local else [], LOCAL_FILL, LOCAL_LINE, "local"),
                                          (analysis.get("bloques_estatal") if show_state else [], STATE_FILL, STATE_LINE, "estatal")]:
            blocks = blocks or []
            for b in blocks:
                gs = [g for g in b["grupos"] if g in gx.index]
                if not gs:
                    continue
                x0, x1 = gx.loc[gs, "x0"].min() - 0.5, gx.loc[gs, "x1"].max() + 0.5
                fig.add_shape(type="rect", x0=x0, x1=x1, y0=-MAX_LEN - 9, y1=4, fillcolor=fill, line=dict(color=line, width=1.5), layer="below")
                fig.add_annotation(x=(x0 + x1) / 2, y=8, text=f"<b>{int(b['suma'])}</b> / {int(b['objetivo'])}",
                                   showarrow=False, font=dict(color=line, size=12))
        fig.add_trace(go.Scatter(x=[None], y=[None], mode="markers", marker=dict(size=12, color=LOCAL_LINE, symbol="square"),
                                 name="bloque local (800, 580, 500)"))
        fig.add_trace(go.Scatter(x=[None], y=[None], mode="markers", marker=dict(size=12, color=STATE_LINE, symbol="square"),
                                 name="bloque estatal (800, 700, 500)"))

    fig.update_layout(
        title=title, height=height, margin=dict(l=10, r=10, t=50 if title else 20, b=10),
        plot_bgcolor="#fbf8f2", paper_bgcolor="rgba(0,0,0,0)",
        xaxis=dict(visible=False), yaxis=dict(visible=False, range=[-MAX_LEN - 12, 14]),
        legend=dict(orientation="h", y=-0.02, font=dict(size=11)),
        dragmode="pan",
    )
    return fig
