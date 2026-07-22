# End-to-End ML Pipeline with Dashboard

An educational project implementing production-style ML pipeline patterns on synthetic multi-client data.
Covers the full path from raw ingestion through schema normalization, KPI computation, forecasting, and a Streamlit dashboard —
with daily CI/CD automation via GitHub Actions and Azure Blob Storage as the backing store.

> **Scope note:** This uses deterministic synthetic data representing three clients with distinct schemas.
> The goal is to demonstrate realistic pipeline patterns in a reproducible, NDA-safe environment.
> The ingestion layer is designed so real CSV/Parquet/API sources can replace synthetic generators with minimal changes.

---

## Architecture

```
Synthetic generators (3 clients × 3 schemas)
          │
          ▼
   [Bronze layer]  ── raw CSVs preserved as-is
          │  ingest.py
          ▼
   [Silver layer]  ── schema-normalized fact_activity (conformed fact table)
          │  transform.py
          ▼
   [Gold layer]    ── daily_kpis.parquet + revenue_forecast.parquet
          │  metrics.py + forecast.py
          ▼
   DuckDB warehouse ──► Streamlit dashboard (app/streamlit_app.py)
```

All layers write to a `Storage` abstraction (`pipeline/storage.py`) that works locally or swaps to Azure Blob Storage via `AZURE_STORAGE_CONNECTION_STRING` — no code changes required.

---

## Repository Structure

```
.
├── .github/workflows/
│   └── daily.yml              # Cron CI/CD: runs pipeline daily at 10:10 UTC
├── app/
│   └── streamlit_app.py       # Dashboard: KPI trends + forecast visualization
├── configs/
│   └── clients.yaml           # Client definitions: name, source_schema, mode
├── pipeline/
│   ├── ingest.py              # Bronze: synthetic data generators (retail, mobility, SaaS)
│   ├── transform.py           # Silver: schema normalization → conformed fact_activity table
│   ├── metrics.py             # Gold: daily KPI aggregation (revenue, events, unique entities)
│   ├── forecast.py            # Gold: 7-day revenue forecast via Ridge regression + lag features
│   ├── warehouse.py           # DuckDB in-process warehouse layer
│   ├── storage.py             # Storage abstraction (local ↔ Azure Blob)
│   ├── config.py              # Config loading from clients.yaml
│   ├── cli.py                 # Entry point: python -m pipeline.cli run --dt DATE --client all
│   └── utils.py               # Structured logging + utilities
├── sql/
│   └── canonical.sql          # Reference DDL for conformed schema
├── requirements.txt
└── README.md
```

---

## Pipeline Stages

### 1. Ingestion — `pipeline/ingest.py`
Generates deterministic synthetic data for three clients with distinct schemas:

| Client | Schema | Raw file | Key fields |
|--------|--------|----------|------------|
| `retailco` | `retail_v1` | `orders.csv` | order_id, customer_id, sku, qty, unit_price, channel |
| `mobilityco` | `mobility_v2` | `trips.csv` | trip_uuid, rider, distance_km, fare_usd, city |
| `subsco` | `subs_v3` | `events.csv` | user_id, plan, event_type (signup/renew/cancel), mrr_usd |

Data is seeded by `hash(client, date)` — the same date always produces the same rows, making the pipeline fully reproducible and CI-friendly. Raw files land in `bronze/{client}/{dt}/`.

### 2. Schema Normalization — `pipeline/transform.py`
Reads bronze CSVs and maps all three schemas to a single conformed `fact_activity` table:

```
client | event_ts | event_date | event_type | value_usd | qty | entity_id | category
```

Key decision: `cancel` events in `subs_v3` write negative `value_usd` (MRR churn signal). This lets all downstream KPI queries run against one table regardless of source schema.

Writes are **idempotent**: `DELETE WHERE client = ? AND event_date = ?` before INSERT, so re-runs don't duplicate rows.

Output lands in `silver/{client}/{dt}/fact_activity.parquet` and is registered in DuckDB.

### 3. KPI Computation — `pipeline/metrics.py`
Aggregates `fact_activity` in DuckDB:

```sql
SELECT client, event_date,
    SUM(value_usd)            AS revenue_usd,
    COUNT(*)                  AS events,
    COUNT(DISTINCT entity_id) AS unique_entities
FROM fact_activity
WHERE client = ?
GROUP BY 1, 2
```

Output: `gold/{client}/{dt}/daily_kpis.parquet` + `daily_kpis` DuckDB table.

### 4. Forecasting — `pipeline/forecast.py`
7-day revenue forecast using Ridge regression with lag features:
- Reads `daily_kpis` from DuckDB
- Builds lag matrix: `[lag_1, lag_2, ..., lag_7]` as features, next-day revenue as target
- Fits `Ridge(alpha=1.0)` on historical window
- Rolls predictions forward autoregressively for 7 days
- Skips if fewer than 20 days of history (guard against cold start)

Output: `gold/{client}/{dt}/revenue_forecast.parquet` + `revenue_forecast` DuckDB table.

> **Note:** This uses Ridge regression with lag features, not ARIMA. The lag-feature approach is simpler to implement end-to-end without seasonal decomposition, which fits the educational scope.

### 5. Dashboard — `app/streamlit_app.py`
Streamlit app reading from DuckDB — shows revenue trends, event volume, unique entity counts, and the 7-day forecast overlay per client.

---

## CI/CD — `.github/workflows/daily.yml`

GitHub Actions cron runs daily at **10:10 UTC**:

```yaml
on:
  schedule:
    - cron: "10 10 * * *"
  workflow_dispatch:   # manual trigger also supported
```

Steps:
1. Checkout + Python 3.11 setup
2. `pip install -r requirements.txt`
3. `python -m pipeline.cli run --dt $(date -I) --client all`
4. Uploads `warehouse.duckdb` as a build artifact

Azure Blob Storage credentials (`AZURE_STORAGE_CONNECTION_STRING`, `AZURE_BLOB_CONTAINER`) are injected via GitHub Secrets. Without them, the pipeline falls back to local file storage.

---

## Engineering Decisions

**Deterministic synthetic data** — Seeded by `abs(hash((client, dt))) % 2**32`. Same date always produces same rows. This makes the pipeline reproducible, CI-testable, and NDA-safe while demonstrating real-world schema heterogeneity across clients.

**Conformed fact table** — All three source schemas normalize to a single `fact_activity` table. Downstream KPI queries, forecasting, and dashboard code never need to know which client uses which schema.

**Idempotent writes** — Every stage does DELETE-then-INSERT into DuckDB. Re-running any date is safe.

**Storage abstraction** — `LakePath` builds structured paths (`{layer}/{client}/{dt}/{file}`). `Storage` handles read/write. Swapping local ↔ Azure Blob requires only an env var — no pipeline code changes.

**DuckDB as warehouse** — In-process, no server to spin up, fast columnar aggregation, portable as a single `.duckdb` file. Appropriate for a single-node educational pipeline; a production system would use a distributed warehouse.

---

## Limitations

- Synthetic data does not capture real-world data quality issues (late arrivals, schema drift, nulls, encoding errors)
- DuckDB is single-node; a production pipeline processing 100M+ records would use Spark or a distributed warehouse
- The forecast model (Ridge + lags) does not capture seasonality or trend; a production system would use more robust time-series methods
- No data validation layer (e.g., Great Expectations) between bronze and silver
- Azure Blob credentials must be set as GitHub Secrets for CI/CD to persist data across runs; without them, storage is local only

---

## Running Locally

```bash
pip install -r requirements.txt

# Run full pipeline for today
python -m pipeline.cli run --dt $(date -I) --client all

# Run for a specific date and client
python -m pipeline.cli run --dt 2025-01-15 --client retailco

# Launch dashboard
streamlit run app/streamlit_app.py
```

View MLflow experiments (if configured):
```bash
mlflow ui  # localhost:5000
```
