from __future__ import annotations
import io
import pandas as pd
import numpy as np
from .storage import Storage, LakePath
from .utils import get_logger, utc_now_iso

log = get_logger()

def _synthetic_retail(dt: str) -> pd.DataFrame:
    rng = np.random.default_rng(abs(hash(("retail", dt))) % (2**32))
    n = int(rng.integers(200, 450))
    df = pd.DataFrame({
        "order_id": [f"o_{dt}_{i}" for i in range(n)],
        "order_ts": pd.to_datetime(dt) + pd.to_timedelta(rng.integers(0, 86400, size=n), unit="s"),
        "customer_id": rng.integers(1, 300, size=n),
        "sku": rng.choice(["A1","B2","C3","D4","E5"], size=n),
        "qty": rng.integers(1, 5, size=n),
        "unit_price": rng.normal(25, 8, size=n).clip(5, 80).round(2),
        "channel": rng.choice(["web","mobile","store"], size=n, p=[0.55,0.30,0.15]),
    })
    return df

def _synthetic_mobility(dt: str) -> pd.DataFrame:
    rng = np.random.default_rng(abs(hash(("mobility", dt))) % (2**32))
    n = int(rng.integers(250, 600))
    df = pd.DataFrame({
        "trip_uuid": [f"t_{dt}_{i}" for i in range(n)],
        "start_time": pd.to_datetime(dt) + pd.to_timedelta(rng.integers(0, 86400, size=n), unit="s"),
        "end_time": pd.to_datetime(dt) + pd.to_timedelta(rng.integers(0, 86400, size=n), unit="s"),
        "rider": rng.integers(10_000, 11_000, size=n),
        "distance_km": rng.gamma(2.0, 1.2, size=n).round(2),
        "fare_usd": rng.normal(14, 5, size=n).clip(3, 50).round(2),
        "city": rng.choice(["NYC","BOS","CHI"], size=n, p=[0.6,0.2,0.2]),
    })
    df["end_time"] = df[["start_time","end_time"]].max(axis=1) + pd.to_timedelta(rng.integers(60, 2400, size=n), unit="s")
    return df

def _synthetic_subs(dt: str) -> pd.DataFrame:
    rng = np.random.default_rng(abs(hash(("subs", dt))) % (2**32))
    n = int(rng.integers(120, 260))
    df = pd.DataFrame({
        "event_id": [f"e_{dt}_{i}" for i in range(n)],
        "event_time": pd.to_datetime(dt) + pd.to_timedelta(rng.integers(0, 86400, size=n), unit="s"),
        "user_id": rng.integers(5000, 5600, size=n),
        "plan": rng.choice(["basic","pro","team"], size=n, p=[0.65,0.28,0.07]),
        "event_type": rng.choice(["signup","renew","cancel"], size=n, p=[0.25,0.60,0.15]),
        "mrr_usd": rng.choice([15, 29, 99], size=n, p=[0.65,0.28,0.07]).astype(float),
    })
    return df

def ingest_client(storage: Storage, client: str, source_schema: str, mode: str, dt: str) -> str:
    if mode != "synthetic":
        raise ValueError("Only synthetic mode is wired by default. Add public_http if needed.")
    if source_schema == "retail_v1":
        df = _synthetic_retail(dt)
        name = "orders.csv"
    elif source_schema == "mobility_v2":
        df = _synthetic_mobility(dt)
        name = "trips.csv"
    elif source_schema == "subs_v3":
        df = _synthetic_subs(dt)
        name = "events.csv"
    else:
        raise ValueError(f"Unknown schema: {source_schema}")

    meta = {"client": client, "source_schema": source_schema, "dt": dt, "generated_at": utc_now_iso()}
    buf = io.StringIO()
    df.to_csv(buf, index=False)
    payload = (buf.getvalue() + "\n").encode("utf-8")

    key = LakePath("bronze", client, dt, name).as_posix()
    storage.put_bytes(key, payload)
    log.info("ingest_complete", **meta, key=key, rows=len(df))
    return key
