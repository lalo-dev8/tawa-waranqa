"""Carga de tablas de data/khipu.db a pandas. Todo en memoria: una sola lectura."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from functools import lru_cache

import pandas as pd

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "khipu.db"

TABLES = [
    "khipu_main",
    "cord",
    "cord_cluster",
    "knot_cluster",
    "knot",
    "knot_type_dc",
    "ascher_cord_color",
    "ascher_color_dc",
    "primary_cord",
    "termination_dc",
    "cord_classification_dc",
    "regions_dc",
]


@lru_cache(maxsize=1)
def load_all(db_path: str | Path = DB_PATH) -> dict[str, pd.DataFrame]:
    """Carga todas las tablas usadas por el pipeline, una sola vez por proceso."""
    con = sqlite3.connect(str(db_path))
    try:
        tables = {name: pd.read_sql(f"select * from {name}", con) for name in TABLES}
    finally:
        con.close()
    return tables


def cord_with_khipu(tables: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """cord no trae KHIPU_ID explicito en knot; aqui se arma el join base cord-knot."""
    cord = tables["cord"].rename(columns={"CLUSTER_ID": "CORD_CLUSTER_ID"})
    knot = tables["knot"].rename(columns={"CLUSTER_ID": "KNOT_CLUSTER_ID"})
    merged = knot.merge(
        cord[["KHIPU_ID", "CORD_ID", "CORD_LEVEL", "PENDANT_FROM", "CORD_CLUSTER_ID", "TERMINATION", "CORD_CLASSIFICATION"]],
        on="CORD_ID",
        how="left",
    )
    return merged
