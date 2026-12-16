from datetime import date
from typing import Optional
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy.orm import Session
from app.core.config import settings
from app.core.security import get_current_user
from app.domain.entities import compute_document_status
from app.infrastructure.ai.gemini_classifier import GeminiDocumentClassifier
from app.infrastructure.database.models import Document, User
from app.infrastructure.database.session import get_db
from app.infrastructure.storage.local_storage import LocalStorageAdapter

router = APIRouter(prefix="/api/documents", tags=["documents"])

storage = LocalStorageAdapter(settings.storage_path)
classifier = GeminiDocumentClassifier()


class DocumentOut(BaseModel):
    id: int
    original_filename: str
    category: str
    document_number: Optional[str]
    issue_date: Optional[date]
    expiration_date: Optional[date]
    status: str
    ai_summary: Optional[str]
    ai_confidence: float


class DocumentUpdate(BaseModel):
    category: Optional[str] = None
    document_number: Optional[str] = None
    issue_date: Optional[date] = None
    expiration_date: Optional[date] = None


def _to_out(doc: Document) -> DocumentOut:
    return DocumentOut(
        id=doc.id,
        original_filename=doc.original_filename,
        category=doc.category,
        document_number=doc.document_number,
        issue_date=doc.issue_date,
        expiration_date=doc.expiration_date,
        status=compute_document_status(doc.expiration_date).value,
        ai_summary=doc.ai_summary,
        ai_confidence=doc.ai_confidence,
    )


@router.post("/upload", response_model=list[DocumentOut])
async def upload_documents(
    files: list[UploadFile] = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    saved: list[DocumentOut] = []
    for f in files:
        content = await f.read()
        mime = f.content_type or "application/pdf"
        key = storage.save(user.company_id, f.filename or "documento.pdf", content)
        company_classifier = (
            GeminiDocumentClassifier(api_key=user.company.ai_api_key)
            if user.company.ai_api_key and user.company.ai_provider == "gemini"
            else classifier
        )
        result = company_classifier.classify(f.filename or "documento.pdf", content, mime)

        doc = Document(
            company_id=user.company_id,
            original_filename=f.filename or "documento.pdf",
            storage_key=key,
            mime_type=mime,
            category=result.category.value,
            document_number=result.document_number,
            issue_date=result.issue_date,
            expiration_date=result.expiration_date,
            ai_summary=result.summary,
            ai_confidence=result.confidence,
        )
        db.add(doc)
        db.flush()
        saved.append(_to_out(doc))

    db.commit()
    return saved


@router.get("", response_model=list[DocumentOut])
def list_documents(
    status_filter: Optional[str] = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    docs = (
        db.query(Document)
        .filter(Document.company_id == user.company_id)
        .order_by(Document.uploaded_at.desc())
        .all()
    )
    out = [_to_out(d) for d in docs]
    if status_filter:
        out = [d for d in out if d.status == status_filter]
    return out


@router.patch("/{doc_id}", response_model=DocumentOut)
def update_document(
    doc_id: int,
    payload: DocumentUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = db.query(Document).filter(Document.id == doc_id, Document.company_id == user.company_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Documento no encontrado")

    for field, val in payload.model_dump(exclude_unset=True).items():
        setattr(doc, field, val)
    db.commit()
    db.refresh(doc)
    return _to_out(doc)


@router.get("/{doc_id}/download")
def download_document(
    doc_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = db.query(Document).filter(Document.id == doc_id, Document.company_id == user.company_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Documento no encontrado")
    content = storage.read(doc.storage_key)
    return Response(
        content=content,
        media_type=doc.mime_type,
        headers={"Content-Disposition": f'attachment; filename="{doc.original_filename}"'},
    )
