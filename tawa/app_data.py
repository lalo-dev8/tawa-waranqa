"""Carga cacheada de results/ para la app (no recalcula nada)."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st

from .render import render_khipu

RESULTS = Path(__file__).resolve().parent.parent / "results"


@st.cache_data(show_spinner=False)
def summary() -> dict:
    return json.loads((RESULTS / "summary.json").read_text(encoding="utf-8"))


@st.cache_data(show_spinner=False)
def table(name: str) -> pd.DataFrame:
    return pd.read_parquet(RESULTS / f"{name}.parquet")


@st.cache_data(show_spinner=False)
def colors() -> dict:
    return json.loads((RESULTS / "colors.json").read_text(encoding="utf-8"))


@st.cache_data(show_spinner=False)
def null_array(name: str) -> np.ndarray:
    return np.load(RESULTS / f"{name}.npy")


def okr(khipu_id: int) -> str:
    k = table("khipus").set_index("KHIPU_ID")
    return str(k.loc[khipu_id, "OKR_NUM"]) if khipu_id in k.index else str(khipu_id)


@st.cache_data(show_spinner=False, max_entries=64)
def _figure_json(khipu_id: int, analysis_json: str, title: str, height: int) -> str:
    analysis = json.loads(analysis_json) if analysis_json else None
    fig = render_khipu(khipu_id, table("pendants"), table("groups"), table("knot_clusters"), colors(), analysis, title, height)
    return fig.to_json()


def draw(khipu_id: int, analysis: dict | None = None, title: str = "", height: int = 520, key: str | None = None):
    import plotly.io as pio

    fig = pio.from_json(_figure_json(int(khipu_id), json.dumps(analysis) if analysis else "", title, height))
    st.plotly_chart(fig, width="stretch", key=key, config={"displaylogo": False, "scrollZoom": True})


def fmt_int(x) -> str:
    if x is None or (isinstance(x, float) and not np.isfinite(x)):
        return "sin dato"
    return f"{int(round(x)):,}"


def fmt_p(p) -> str:
    if p is None or (isinstance(p, float) and not np.isfinite(p)):
        return "sin dato"
    return f"{p:.4f}" if p >= 0.0001 else f"{p:.1e}"
