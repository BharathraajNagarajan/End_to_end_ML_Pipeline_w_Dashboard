from __future__ import annotations
import structlog
from rich.console import Console
from datetime import datetime, timezone

console = Console()

def get_logger():
    structlog.configure(
        processors=[
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            structlog.processors.add_log_level,
            structlog.processors.JSONRenderer()
        ]
    )
    return structlog.get_logger()

def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()

def ensure_dt(dt: str) -> str:
    datetime.strptime(dt, "%Y-%m-%d")
    return dt
