from __future__ import annotations
from pydantic import BaseModel, Field
from typing import Literal, Dict
import yaml
from pathlib import Path

Mode = Literal["synthetic", "public_http"]

class ClientConfig(BaseModel):
    display_name: str
    mode: Mode
    source_schema: str
    public_url: str | None = None

class AppConfig(BaseModel):
    clients: Dict[str, ClientConfig] = Field(default_factory=dict)

def load_config(path: str = "configs/clients.yaml") -> AppConfig:
    p = Path(path)
    data = yaml.safe_load(p.read_text(encoding="utf-8"))
    clients = data.get("clients", {})
    return AppConfig(clients={k: ClientConfig(**v) for k, v in clients.items()})
