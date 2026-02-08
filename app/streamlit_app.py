from __future__ import annotations
import streamlit as st
import pandas as pd
import plotly.express as px
from pipeline.config import load_config
from pipeline.warehouse import get_duckdb

st.set_page_config(page_title="Multi-Client Analytics + Forecasting", layout="wide")

cfg = load_config()
clients = list(cfg.clients.keys())

st.title("Multi-Client Analytics + Forecasting")

client = st.sidebar.selectbox("Client", clients, index=0)
metric = st.sidebar.selectbox("Metric", ["revenue_usd", "events", "unique_entities"], index=0)

con = get_duckdb()

kpis = con.execute("""
    SELECT event_date, revenue_usd, events, unique_entities
    FROM daily_kpis
    WHERE client = ?
    ORDER BY event_date
""", [client]).df()

kpis["event_date"] = pd.to_datetime(kpis["event_date"])
st.subheader("Daily KPIs")
st.dataframe(kpis.tail(30), use_container_width=True)

fig = px.line(kpis, x="event_date", y=metric, title=f"{client} — {metric}")
st.plotly_chart(fig, use_container_width=True)

fc = con.execute("""
    SELECT event_date, revenue_usd_pred
    FROM revenue_forecast
    WHERE client = ?
    ORDER BY event_date
""", [client]).df()

if len(fc) > 0:
    fc["event_date"] = pd.to_datetime(fc["event_date"])
    st.subheader("Revenue Forecast (Next 7 days)")
    fig2 = px.line(fc, x="event_date", y="revenue_usd_pred", title=f"{client} — forecast")
    st.plotly_chart(fig2, use_container_width=True)
else:
    st.info("Forecast not available yet (need ~20 days of history). Run pipeline for more backfill days.")
