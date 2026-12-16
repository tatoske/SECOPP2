from dataclasses import dataclass
from datetime import date, datetime
from enum import Enum
from typing import Optional


class DocumentStatus(str, Enum):
    VALID = "vigente"
    EXPIRING_SOON = "por_vencer"
    EXPIRED = "vencido"
    UNKNOWN = "sin_fecha"


class DocumentCategory(str, Enum):
    RUT = "RUT"
    RUP = "RUP"
    CAMARA_COMERCIO = "Camara de Comercio"
    CEDULA = "Cedula Representante Legal"
    ANTECEDENTES = "Antecedentes (Procuraduria/Contraloria/Policia)"
    SEGURIDAD_SOCIAL = "Seguridad Social / Parafiscales"
    ESTADOS_FINANCIEROS = "Estados Financieros"
    EXPERIENCIA = "Certificaciones de Experiencia"
    OTRO = "Otro"


@dataclass
class ClassificationResult:
    category: DocumentCategory
    issue_date: Optional[date]
    expiration_date: Optional[date]
    document_number: Optional[str]
    summary: str
    confidence: float


@dataclass
class SecopProcessDTO:
    process_id: str
    entity_name: str
    object_description: str
    modality: str
    estimated_value: float
    publication_date: Optional[datetime]
    closing_date: Optional[datetime]
    unspsc_code: Optional[str]
    process_url: str
    status: str


def compute_document_status(expiration_date: Optional[date], today: Optional[date] = None) -> DocumentStatus:
    """Calcula el estado de vigencia de un documento según su fecha de vencimiento."""
    if expiration_date is None:
        return DocumentStatus.UNKNOWN
    ref = today or date.today()
    days_left = (expiration_date - ref).days
    if days_left < 0:
        return DocumentStatus.EXPIRED
    if days_left <= 30:
        return DocumentStatus.EXPIRING_SOON
    return DocumentStatus.VALID
