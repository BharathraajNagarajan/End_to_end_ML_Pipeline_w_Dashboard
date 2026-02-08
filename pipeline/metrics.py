from __future__ import annotations
import pandas as pd
import io
from .storage import Storage, LakePath
from .warehouse import get_duckdb
from .utils import get_logger

log = get_logger()

def compute_daily_kpis(storage: Storage, client: str, dt: str) -> None:
    con = get_duckdb()
    df = con.execute("""
        SELECT
            client,
            event_date,
            SUM(value_usd) AS revenue_usd,
            COUNT(*) AS events,
            COUNT(DISTINCT entity_id) AS unique_entities
        FROM fact_activity
        WHERE client = ?
        GROUP BY 1,2
        ORDER BY event_date
    """, [client]).df()

    con.execute("""
        CREATE TABLE IF NOT EXISTS daily_kpis (
            client VARCHAR,
            event_date VARCHAR,
            revenue_usd DOUBLE,
            events BIGINT,
            unique_entities BIGINT
        );
    """)
    con.execute("DELETE FROM daily_kpis WHERE client = ?", [client])
    con.register("kpi_df", df)
    con.execute("INSERT INTO daily_kpis SELECT * FROM kpi_df;")
    con.unregister("kpi_df")

    gold_key = LakePath("gold", client, dt, "daily_kpis.parquet").as_posix()
    buf = io.BytesIO()
    df.to_parquet(buf, index=False)
    storage.put_bytes(gold_key, buf.getvalue())
    log.info("metrics_complete", client=client, dt=dt, gold_key=gold_key, rows=len(df))
