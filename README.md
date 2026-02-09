Goal: Recreate a multi-client, NDA-safe analytics pipeline end-to-end (bronze → silver → gold), with daily automation and a dashboard.

Data: Deterministic synthetic data simulating 3 clients with distinct schemas and business logic. This keeps the project reproducible, CI-friendly, and NDA-safe while demonstrating real-world pipeline patterns (schema standardization, conformed facts, KPIs, forecasting).

Pluggable ingestion: The ingestion layer is designed so real sources (CSV/Parquet/APIs) can be swapped in with minimal changes.

Description:

Architected a production-grade ML pipeline covering dataset ingestion, feature processing, model training, evaluation, and versioned deployment.
Integrated MLflow for experiment tracking, model registry, and reproducible version control across training and deployment stages.
Implemented CI/CD pipelines using GitHub Actions and Docker to automate training workflows and deployment validation.
Designed model rollout strategies (canary vs full deployment) with rollback mechanisms to safely promote or revert models in production.
Instrumented data drift and prediction drift monitoring, enabling early detection of model degradation and performance decay.
