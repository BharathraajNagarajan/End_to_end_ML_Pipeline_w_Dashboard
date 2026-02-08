Goal: Recreate a multi-client, NDA-safe analytics pipeline end-to-end (bronze → silver → gold), with daily automation and a dashboard.

Data: Deterministic synthetic data simulating 3 clients with distinct schemas and business logic. This keeps the project reproducible, CI-friendly, and NDA-safe while demonstrating real-world pipeline patterns (schema standardization, conformed facts, KPIs, forecasting).

Pluggable ingestion: The ingestion layer is designed so real sources (CSV/Parquet/APIs) can be swapped in with minimal changes.