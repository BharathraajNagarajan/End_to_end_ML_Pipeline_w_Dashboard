from __future__ import annotations
import pandas as pd
import numpy as np
import io
from sklearn.linear_model import Ridge
from .storage import Storage, LakePath
from .warehouse import get_duckdb
from .utils import get_logger

log = get_logger()

def _make_lag_features(series: pd.Series, max_lag: int = 7) -> pd.DataFrame:
    df = pd.DataFrame({"y": series.astype(float)})
    for lag in range(1, max_lag + 1):
        df[f"lag_{lag}"] = df["y"].shift(lag)
    return df.dropna()

"""
Fit Ridge regression on lag features and roll forward 7-day revenue forecast.
Skips if fewer than 20 days of history to avoid cold-start noise.
"""

def forecast_revenue(storage: Storage, client: str, dt: str, horizon_days: int = 7) -> None:
    con = get_duckdb()
    base = con.execute("""
        SELECT event_date, revenue_usd
        FROM daily_kpis
        WHERE client = ?
        ORDER BY event_date
    """, [client]).df()

    if len(base) < 20:
        log.info("forecast_skipped_insufficient_history", client=client, days=len(base))
        return

    base["event_date"] = pd.to_datetime(base["event_date"])
    base = base.set_index("event_date").asfreq("D").fillna(0.0)

    feat = _make_lag_features(base["revenue_usd"], max_lag=7)
    X = feat[[c for c in feat.columns if c.startswith("lag_")]].values
    y = feat["y"].values
    model = Ridge(alpha=1.0)
    model.fit(X, y)

    history = base["revenue_usd"].copy()
    preds = []
    idx = []
    for i in range(horizon_days):
        last = history.iloc[-7:][::-1].values
        if len(last) < 7:
            last = np.pad(last, (0, 7 - len(last)))
        x = last.reshape(1, -1)
        pred = float(model.predict(x)[0])
        pred = max(pred, 0.0)
        next_day = history.index.max() + pd.Timedelta(days=1)
        history.loc[next_day] = pred
        preds.append(pred)
        idx.append(next_day)

    out = pd.DataFrame({
        "client": client,
        "event_date": [d.date().isoformat() for d in idx],
        "revenue_usd_pred": preds
    })

    con.execute("""
        CREATE TABLE IF NOT EXISTS revenue_forecast (
            client VARCHAR,
            event_date VARCHAR,
            revenue_usd_pred DOUBLE
        );
    """)
    con.execute("DELETE FROM revenue_forecast WHERE client = ?", [client])
    con.register("fc_df", out)
    con.execute("INSERT INTO revenue_forecast SELECT * FROM fc_df;")
    con.unregister("fc_df")

    gold_key = LakePath("gold", client, dt, "revenue_forecast.parquet").as_posix()
    buf = io.BytesIO()
    out.to_parquet(buf, index=False)
    storage.put_bytes(gold_key, buf.getvalue())
    log.info("forecast_complete", client=client, dt=dt, gold_key=gold_key, rows=len(out))
