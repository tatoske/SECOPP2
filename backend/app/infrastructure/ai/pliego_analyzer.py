import json
from dataclasses import dataclass
from typing import Optional
from google import genai
from google.genai import types
from app.core.config import settings
from app.domain.entities import DocumentCategory


@dataclass
class PliegoAnalysisResult:
    required_categories: list[str]
    min_experience_smmlv: Optional[float]
    closing_date: Optional[str]
    notes: str


class PliegoAnalyzer:
    """Extrae requisitos habilitantes de un pliego de condiciones SECOP II en PDF."""

    def __init__(self, api_key: str | None = None):
        self.api_key = api_key or settings.gemini_api_key
        self.client = genai.Client(api_key=self.api_key) if self.api_key else None

    def analyze(self, content: bytes, mime_type: str = "application/pdf") -> PliegoAnalysisResult:
        valid_categories = [c.value for c in DocumentCategory]
        if not self.client:
            return PliegoAnalysisResult(
                required_categories=[
                    DocumentCategory.RUT.value,
                    DocumentCategory.CAMARA_COMERCIO.value,
                    DocumentCategory.CEDULA.value,
                    DocumentCategory.ANTECEDENTES.value,
                    DocumentCategory.SEGURIDAD_SOCIAL.value,
                ],
                min_experience_smmlv=None,
                closing_date=None,
                notes="Análisis estándar (sin GEMINI_API_KEY configurada).",
            )

        prompt = (
            "Analiza este Pliego de Condiciones o Invitación Pública de SECOP II (Colombia). "
            f"Mapea los documentos habilitantes exigidos a estas categorías exactas: {valid_categories}. "
            "Responde en JSON estricto: "
            '{"required_categories": [string], "min_experience_smmlv": float o null, '
            '"closing_date": "YYYY-MM-DD" o null, "notes": string resumen de requisitos clave}.'
        )
        try:
            response = self.client.models.generate_content(
                model="gemini-2.5-flash",
                contents=[types.Part.from_bytes(data=content, mime_type=mime_type), prompt],
                config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0.1),
            )
            data = json.loads(response.text)
            cats = [c for c in data.get("required_categories", []) if c in valid_categories]
            return PliegoAnalysisResult(
                required_categories=cats or valid_categories[:5],
                min_experience_smmlv=data.get("min_experience_smmlv"),
                closing_date=data.get("closing_date"),
                notes=data.get("notes", "Pliego analizado con Gemini."),
            )
        except Exception:
            return PliegoAnalysisResult(
                required_categories=valid_categories[:5],
                min_experience_smmlv=None,
                closing_date=None,
                notes="Fallback por error al analizar el pliego.",
            )
