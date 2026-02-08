from __future__ import annotations
import io
import pandas as pd
from .storage import Storage, LakePath
from .warehouse import get_duckdb
from .utils import get_logger

log = get_logger()

def _read_csv(storage: Storage, key: str) -> pd.DataFrame:
    b = storage.get_bytes(key)
    return pd.read_csv(io.BytesIO(b))

def transform_to_canonical(storage: Storage, client: str, source_schema: str, dt: str) -> None:
    con = get_duckdb()
    if source_schema == "retail_v1":
        bronze_key = LakePath("bronze", client, dt, "orders.csv").as_posix()
        df = _read_csv(storage, bronze_key)
        out = pd.DataFrame({
            "client": client,
            "event_ts": pd.to_datetime(df["order_ts"]),
            "event_date": pd.to_datetime(df["order_ts"]).dt.date.astype(str),
            "event_type": "order",
            "value_usd": (df["qty"] * df["unit_price"]).astype(float),
            "qty": df["qty"].astype(int),
            "entity_id": df["customer_id"].astype(str),
            "category": df["channel"].astype(str),
        })
    elif source_schema == "mobility_v2":
        bronze_key = LakePath("bronze", client, dt, "trips.csv").as_posix()
        df = _read_csv(storage, bronze_key)
        out = pd.DataFrame({
            "client": client,
            "event_ts": pd.to_datetime(df["start_time"]),
            "event_date": pd.to_datetime(df["start_time"]).dt.date.astype(str),
            "event_type": "trip",
            "value_usd": df["fare_usd"].astype(float),
            "qty": 1,
            "entity_id": df["rider"].astype(str),
            "category": df["city"].astype(str),
        })
    elif source_schema == "subs_v3":
        bronze_key = LakePath("bronze", client, dt, "events.csv").as_posix()
        df = _read_csv(storage, bronze_key)
        multiplier = df["event_type"].map({"signup": 1.0, "renew": 1.0, "cancel": -1.0}).fillna(0.0)
        out = pd.DataFrame({
            "client": client,
            "event_ts": pd.to_datetime(df["event_time"]),
            "event_date": pd.to_datetime(df["event_time"]).dt.date.astype(str),
            "event_type": df["event_type"].astype(str),
            "value_usd": (df["mrr_usd"] * multiplier).astype(float),
            "qty": 1,
            "entity_id": df["user_id"].astype(str),
            "category": df["plan"].astype(str),
        })
    else:
        raise ValueError(f"Unknown schema: {source_schema}")

    con.execute("""
        CREATE TABLE IF NOT EXISTS fact_activity (
            client VARCHAR,
            event_ts TIMESTAMP,
            event_date VARCHAR,
            event_type VARCHAR,
            value_usd DOUBLE,
            qty INTEGER,
            entity_id VARCHAR,
            category VARCHAR
        );
    """)
    event_date = out["event_date"].iloc[0]
    con.execute(
    "DELETE FROM fact_activity WHERE client = ? AND event_date = ?",
    [client, event_date],
)

    con.register("df_out", out)
    con.execute("INSERT INTO fact_activity SELECT * FROM df_out;")
    con.unregister("df_out")


    silver_key = LakePath("silver", client, dt, "fact_activity.parquet").as_posix()
    buf = io.BytesIO()
    out.to_parquet(buf, index=False)
    storage.put_bytes(silver_key, buf.getvalue())
    log.info("transform_complete", client=client, source_schema=source_schema, dt=dt, silver_key=silver_key, rows=len(out))
