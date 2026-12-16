import uuid
from pathlib import Path
from app.domain.ports import StoragePort


class LocalStorageAdapter(StoragePort):
    """Almacenamiento local aislado por empresa, listo para ser reemplazado por S3/R2."""

    def __init__(self, base_path: str):
        self.base_path = Path(base_path)
        self.base_path.mkdir(parents=True, exist_ok=True)

    def save(self, company_id: int, filename: str, content: bytes) -> str:
        safe_name = Path(filename).name
        key = f"company_{company_id}/{uuid.uuid4().hex}_{safe_name}"
        target = self.base_path / key
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
        return key

    def read(self, storage_key: str) -> bytes:
        target = self.base_path / storage_key
        if not target.exists():
            raise FileNotFoundError(f"Archivo no encontrado: {storage_key}")
        return target.read_bytes()

    def delete(self, storage_key: str) -> None:
        target = self.base_path / storage_key
        if target.exists():
            target.unlink()
