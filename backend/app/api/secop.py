from datetime import datetime
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session
from app.core.security import get_current_user
from app.infrastructure.database.models import Alert, TrackedProcess, User, WatchProfile
from app.infrastructure.database.session import get_db
from app.infrastructure.secop.socrata_client import SocrataSecopClient

router = APIRouter(prefix="/api/secop", tags=["secop"])
secop_client = SocrataSecopClient()


class WatchProfileIn(BaseModel):
    name: str
    keywords: str = ""
    unspsc_codes: str = ""
    min_value: Optional[float] = None
    max_value: Optional[float] = None
    notify_email: Optional[str] = None


class WatchProfileOut(WatchProfileIn):
    id: int
    is_active: bool


@router.get("/search")
async def search_secop(
    keywords: str = "",
    unspsc: str = "",
    min_value: Optional[float] = None,
    max_value: Optional[float] = None,
    user: User = Depends(get_current_user),
):
    kw_list = [k for k in keywords.split(",") if k.strip()]
    code_list = [c for c in unspsc.split(",") if c.strip()]
    processes = await secop_client.search_processes(kw_list, code_list, min_value, max_value)
    return [p.__dict__ for p in processes]


@router.post("/profiles", response_model=WatchProfileOut)
def create_watch_profile(
    payload: WatchProfileIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = WatchProfile(company_id=user.company_id, **payload.model_dump())
    db.add(profile)
    db.commit()
    db.refresh(profile)
    return WatchProfileOut(
        id=profile.id,
        name=profile.name,
        keywords=profile.keywords,
        unspsc_codes=profile.unspsc_codes,
        min_value=profile.min_value,
        max_value=profile.max_value,
        notify_email=profile.notify_email,
        is_active=profile.is_active,
    )


@router.get("/profiles", response_model=list[WatchProfileOut])
def list_watch_profiles(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    profiles = db.query(WatchProfile).filter(WatchProfile.company_id == user.company_id).all()
    return [
        WatchProfileOut(
            id=p.id,
            name=p.name,
            keywords=p.keywords,
            unspsc_codes=p.unspsc_codes,
            min_value=p.min_value,
            max_value=p.max_value,
            notify_email=p.notify_email,
            is_active=p.is_active,
        )
        for p in profiles
    ]


@router.get("/alerts")
def list_alerts(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    alerts = (
        db.query(Alert)
        .filter(Alert.company_id == user.company_id)
        .order_by(Alert.created_at.desc())
        .limit(50)
        .all()
    )
    return [
        {
            "id": a.id,
            "title": a.title,
            "message": a.message,
            "alert_type": a.alert_type,
            "is_read": a.is_read,
            "created_at": a.created_at,
        }
        for a in alerts
    ]


class TrackProcessIn(BaseModel):
    process_id: str
    entity_name: str
    object_description: str = ""
    process_url: str = ""
    tracking_status: str = "interesado"  # interesado | postulado
    last_secop_status: str = ""
    last_closing_date: Optional[datetime] = None


@router.post("/track")
def track_process(
    payload: TrackProcessIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    existing = (
        db.query(TrackedProcess)
        .filter(TrackedProcess.company_id == user.company_id, TrackedProcess.process_id == payload.process_id)
        .first()
    )
    if existing:
        existing.tracking_status = payload.tracking_status
        existing.last_secop_status = payload.last_secop_status or existing.last_secop_status
        db.commit()
        return {"status": "updated", "process_id": existing.process_id, "tracking_status": existing.tracking_status}

    tp = TrackedProcess(company_id=user.company_id, **payload.model_dump())
    db.add(tp)
    db.commit()
    return {"status": "created", "process_id": tp.process_id, "tracking_status": tp.tracking_status}


@router.get("/tracked")
def list_tracked_processes(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = (
        db.query(TrackedProcess)
        .filter(TrackedProcess.company_id == user.company_id)
        .order_by(TrackedProcess.created_at.desc())
        .all()
    )
    return [
        {
            "id": r.id,
            "process_id": r.process_id,
            "entity_name": r.entity_name,
            "object_description": r.object_description,
            "process_url": r.process_url,
            "tracking_status": r.tracking_status,
            "last_secop_status": r.last_secop_status,
            "last_closing_date": r.last_closing_date,
            "last_checked_at": r.last_checked_at,
        }
        for r in rows
    ]


@router.delete("/tracked/{process_id}")
def untrack_process(process_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = (
        db.query(TrackedProcess)
        .filter(TrackedProcess.company_id == user.company_id, TrackedProcess.process_id == process_id)
        .first()
    )
    if not row:
        raise HTTPException(status_code=404, detail="Proceso no encontrado en seguimiento")
    db.delete(row)
    db.commit()
    return {"status": "deleted"}
