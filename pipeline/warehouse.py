from __future__ import annotations
from pathlib import Path
import duckdb

def get_duckdb(path: str = "warehouse.duckdb") -> duckdb.DuckDBPyConnection:
    p = Path(path)
    con = duckdb.connect(str(p))
    con.execute("PRAGMA threads=4;")
    return con
