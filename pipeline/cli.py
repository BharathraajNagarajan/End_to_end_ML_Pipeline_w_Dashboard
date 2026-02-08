from __future__ import annotations
import typer
from datetime import date
from .config import load_config
from .storage import get_storage
from .ingest import ingest_client
from .transform import transform_to_canonical
from .metrics import compute_daily_kpis
from .forecast import forecast_revenue
from .utils import ensure_dt, get_logger

app = typer.Typer(no_args_is_help=True)
log = get_logger()

@app.command()
def run(dt: str = typer.Option(date.today().isoformat(), "--dt"), client: str = typer.Option("all", "--client")):
    dt = ensure_dt(dt)
    cfg = load_config()
    storage = get_storage()

    targets = list(cfg.clients.keys()) if client == "all" else [client]
    for c in targets:
        if c not in cfg.clients:
            raise typer.BadParameter(f"Unknown client: {c}")
        cc = cfg.clients[c]
        ingest_client(storage, c, cc.source_schema, cc.mode, dt)
        transform_to_canonical(storage, c, cc.source_schema, dt)
        compute_daily_kpis(storage, c, dt)
        forecast_revenue(storage, c, dt)

    log.info("run_complete", dt=dt, clients=targets)

if __name__ == "__main__":
    app()
