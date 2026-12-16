import io
import zipfile
from fastapi import APIRouter, Depends, File, Form, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session
from app.core.config import settings
from app.core.security import get_current_user
from app.domain.entities import DocumentCategory, DocumentStatus, compute_document_status
from app.infrastructure.ai.pliego_analyzer import PliegoAnalyzer
from app.infrastructure.database.models import Document, User
from app.infrastructure.database.session import get_db
from app.infrastructure.storage.local_storage import LocalStorageAdapter

router = APIRouter(prefix="/api/packages", tags=["packages"])
storage = LocalStorageAdapter(settings.storage_path)
pliego_analyzer = PliegoAnalyzer()

# Requisitos base estándar en contratación pública Colombia (SECOP II)
DEFAULT_REQUIRED_CATEGORIES = [
    DocumentCategory.RUT.value,
    DocumentCategory.CAMARA_COMERCIO.value,
    DocumentCategory.CEDULA.value,
    DocumentCategory.ANTECEDENTES.value,
    DocumentCategory.SEGURIDAD_SOCIAL.value,
    DocumentCategory.RUP.value,
    DocumentCategory.ESTADOS_FINANCIEROS.value,
]


class PackageCheckRequest(BaseModel):
    process_id: str
    required_categories: list[str] = DEFAULT_REQUIRED_CATEGORIES


@router.post("/check")
def check_package_readiness(
    payload: PackageCheckRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    docs = db.query(Document).filter(Document.company_id == user.company_id).all()
    by_cat: dict[str, list[Document]] = {}
    for d in docs:
        by_cat.setdefault(d.category, []).append(d)

    checklist = []
    for cat in payload.required_categories:
        candidates = by_cat.get(cat, [])
        if not candidates:
            checklist.append({"category": cat, "status": "faltante", "document_id": None, "filename": None})
            continue
        # Tomar el más reciente
        latest = sorted(candidates, key=lambda x: x.uploaded_at, reverse=True)[0]
        st = compute_document_status(latest.expiration_date)
        checklist.append(
            {
                "category": cat,
                "status": st.value,
                "document_id": latest.id,
                "filename": latest.original_filename,
                "expiration_date": str(latest.expiration_date) if latest.expiration_date else None,
            }
        )

    ready_count = sum(1 for item in checklist if item["status"] in (DocumentStatus.VALID.value, DocumentStatus.UNKNOWN.value))
    return {
        "process_id": payload.process_id,
        "ready_count": ready_count,
        "total_required": len(checklist),
        "checklist": checklist,
    }


@router.post("/download-zip")
def download_package_zip(
    payload: PackageCheckRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    docs = db.query(Document).filter(Document.company_id == user.company_id).all()
    by_cat: dict[str, list[Document]] = {}
    for d in docs:
        by_cat.setdefault(d.category, []).append(d)

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        for idx, cat in enumerate(payload.required_categories, start=1):
            candidates = by_cat.get(cat, [])
            if not candidates:
                continue
            latest = sorted(candidates, key=lambda x: x.uploaded_at, reverse=True)[0]
            if compute_document_status(latest.expiration_date) == DocumentStatus.EXPIRED:
                continue
            content = storage.read(latest.storage_key)
            safe_cat = cat.replace("/", "-").replace(" ", "_")
            zf.writestr(f"{idx:02d}_{safe_cat}/{latest.original_filename}", content)

    buffer.seek(0)
    filename = f"paquete_secop2_{payload.process_id}.zip"
    return StreamingResponse(
        buffer,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/analyze-pliego")
async def analyze_pliego_and_check(
    process_id: str = Form(...),
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    content = await file.read()
    analyzer = (
        PliegoAnalyzer(api_key=user.company.ai_api_key)
        if user.company.ai_api_key and user.company.ai_provider == "gemini"
        else pliego_analyzer
    )
    analysis = analyzer.analyze(content, file.content_type or "application/pdf")
    check_res = check_package_readiness(
        PackageCheckRequest(process_id=process_id, required_categories=analysis.required_categories),
        user=user,
        db=db,
    )
    check_res["min_experience_smmlv"] = analysis.min_experience_smmlv
    check_res["closing_date"] = analysis.closing_date
    check_res["notes"] = analysis.notes
    return check_res
