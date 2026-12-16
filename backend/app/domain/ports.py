from abc import ABC, abstractmethod
from typing import Optional
from app.domain.entities import ClassificationResult, SecopProcessDTO


class StoragePort(ABC):
    @abstractmethod
    def save(self, company_id: int, filename: str, content: bytes) -> str:
        """Guarda un archivo aislado por empresa y retorna su clave/ruta."""

    @abstractmethod
    def read(self, storage_key: str) -> bytes:
        """Lee los bytes de un archivo almacenado."""

    @abstractmethod
    def delete(self, storage_key: str) -> None:
        """Elimina un archivo almacenado."""


class DocumentClassifierPort(ABC):
    @abstractmethod
    def classify(self, filename: str, content: bytes, mime_type: str) -> ClassificationResult:
        """Clasifica un documento y extrae fechas clave usando IA."""


class SecopClientPort(ABC):
    @abstractmethod
    async def search_processes(
        self,
        keywords: list[str],
        unspsc_codes: list[str],
        min_value: Optional[float] = None,
        max_value: Optional[float] = None,
        limit: int = 25,
    ) -> list[SecopProcessDTO]:
        """Consulta procesos disponibles en SECOP II (Datos Abiertos)."""


class NotificationPort(ABC):
    @abstractmethod
    def send_alert(self, recipient: str, subject: str, body: str) -> None:
        """Envía una alerta al usuario (email/webhook)."""
