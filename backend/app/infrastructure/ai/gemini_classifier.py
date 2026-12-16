import json
from datetime import date
from typing import Optional
from google import genai
from google.genai import types
from app.core.config import settings
from app.domain.entities import ClassificationResult, DocumentCategory
from app.domain.ports import DocumentClassifierPort


class GeminiDocumentClassifier(DocumentClassifierPort):
    """Clasifica documentos legales/financieros colombianos y extrae fechas con Gemini."""

    def __init__(self, api_key: str | None = None):
        self.api_key = api_key or settings.gemini_api_key
        self.client = genai.Client(api_key=self.api_key) if self.api_key else None

    def classify(self, filename: str, content: bytes, mime_type: str) -> ClassificationResult:
        if not self.client:
            return self._fallback_by_filename(filename)

        categories = [c.value for c in DocumentCategory]
        prompt = (
            "Analiza este documento empresarial colombiano para contratación pública (SECOP II). "
            f"Clasifícalo exactamente en una de estas categorías: {categories}. "
            "Extrae en JSON estricto con las claves: "
            '{"category": string, "issue_date": "YYYY-MM-DD" o null, '
            '"expiration_date": "YYYY-MM-DD" o null, "document_number": string o null, '
            '"summary": string corto, "confidence": float entre 0 y 1}. '
            "Si es Cámara de Comercio o Antecedentes y no tiene fecha de vencimiento explícita, "
            "calcula expiration_date a 30 días desde issue_date."
        )

        try:
            response = self.client.models.generate_content(
                model="gemini-2.5-flash",
                contents=[
                    types.Part.from_bytes(data=content, mime_type=mime_type),
                    prompt,
                ],
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    temperature=0.1,
                ),
            )
            data = json.loads(response.text)
            return ClassificationResult(
                category=self._parse_category(data.get("category")),
                issue_date=self._parse_date(data.get("issue_date")),
                expiration_date=self._parse_date(data.get("expiration_date")),
                document_number=data.get("document_number"),
                summary=data.get("summary", "Clasificado por Gemini"),
                confidence=float(data.get("confidence", 0.85)),
            )
        except Exception:
            return self._fallback_by_filename(filename)

    def _parse_category(self, raw: Optional[str]) -> DocumentCategory:
        for cat in DocumentCategory:
            if cat.value.lower() == (raw or "").strip().lower():
                return cat
        return DocumentCategory.OTRO

    def _parse_date(self, raw: Optional[str]) -> Optional[date]:
        if not raw:
            return None
        try:
            return date.fromisoformat(raw[:10])
        except ValueError:
            return None

    def _fallback_by_filename(self, filename: str) -> ClassificationResult:
        lower = filename.lower()
        mapping = {
            "rut": DocumentCategory.RUT,
            "rup": DocumentCategory.RUP,
            "camara": DocumentCategory.CAMARA_COMERCIO,
            "cedula": DocumentCategory.CEDULA,
            "antecedente": DocumentCategory.ANTECEDENTES,
            "parafiscal": DocumentCategory.SEGURIDAD_SOCIAL,
            "seguridad": DocumentCategory.SEGURIDAD_SOCIAL,
            "financiero": DocumentCategory.ESTADOS_FINANCIEROS,
            "experiencia": DocumentCategory.EXPERIENCIA,
        }
        cat = DocumentCategory.OTRO
        for key, val in mapping.items():
            if key in lower:
                cat = val
                break
        return ClassificationResult(
            category=cat,
            issue_date=None,
            expiration_date=None,
            document_number=None,
            summary="Clasificación heurística (sin GEMINI_API_KEY configurada)",
            confidence=0.4,
        )
