from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
import os

@dataclass(frozen=True)
class LakePath:
    layer: str
    client: str
    dt: str
    name: str

    def as_posix(self) -> str:
        return f"{self.layer}/client={self.client}/dt={self.dt}/{self.name}"

class Storage:
    def put_bytes(self, key: str, data: bytes) -> None: ...
    def get_bytes(self, key: str) -> bytes: ...
    def exists(self, key: str) -> bool: ...

class LocalStorage(Storage):
    def __init__(self, root: str = "data_lake"):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    def _path(self, key: str) -> Path:
        p = self.root / key
        p.parent.mkdir(parents=True, exist_ok=True)
        return p

    def put_bytes(self, key: str, data: bytes) -> None:
        self._path(key).write_bytes(data)

    def get_bytes(self, key: str) -> bytes:
        return self._path(key).read_bytes()

    def exists(self, key: str) -> bool:
        return (self.root / key).exists()

class AzureBlobStorage(Storage):
    def __init__(self, conn_str: str, container: str):
        from azure.storage.blob import BlobServiceClient
        self.svc = BlobServiceClient.from_connection_string(conn_str)
        self.container = self.svc.get_container_client(container)
        try:
            self.container.create_container()
        except Exception:
            pass

    def put_bytes(self, key: str, data: bytes) -> None:
        blob = self.container.get_blob_client(key)
        blob.upload_blob(data, overwrite=True)

    def get_bytes(self, key: str) -> bytes:
        blob = self.container.get_blob_client(key)
        return blob.download_blob().readall()

    def exists(self, key: str) -> bool:
        blob = self.container.get_blob_client(key)
        return blob.exists()

def get_storage() -> Storage:
    conn = os.getenv("AZURE_STORAGE_CONNECTION_STRING")
    container = os.getenv("AZURE_BLOB_CONTAINER", "capstone-lake")
    if conn:
        return AzureBlobStorage(conn, container)
    return LocalStorage()
