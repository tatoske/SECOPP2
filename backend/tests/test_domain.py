from datetime import date, timedelta
from app.domain.entities import DocumentStatus, compute_document_status
from app.infrastructure.ai.gemini_classifier import GeminiDocumentClassifier
from app.infrastructure.ai.pliego_analyzer import PliegoAnalyzer


def test_compute_document_status():
    today = date(2026, 12, 16)
    assert compute_document_status(None, today) == DocumentStatus.UNKNOWN
    assert compute_document_status(today - timedelta(days=1), today) == DocumentStatus.EXPIRED
    assert compute_document_status(today + timedelta(days=15), today) == DocumentStatus.EXPIRING_SOON
    assert compute_document_status(today + timedelta(days=60), today) == DocumentStatus.VALID


def test_fallback_classifier_by_filename():
    classifier = GeminiDocumentClassifier(api_key="")
    res = classifier.classify("RUT_empresa_2026.pdf", b"%PDF", "application/pdf")
    assert res.category.value == "RUT"
    assert res.confidence == 0.4


def test_pliego_analyzer_fallback():
    analyzer = PliegoAnalyzer(api_key="")
    res = analyzer.analyze(b"%PDF-1.4")
    assert "RUT" in res.required_categories
    assert len(res.required_categories) >= 5
