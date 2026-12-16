import asyncio
import logging
from datetime import datetime
from apscheduler.schedulers.background import BackgroundScheduler
from app.domain.entities import DocumentStatus, compute_document_status
from app.infrastructure.database.models import Alert, Document, TrackedProcess, WatchProfile
from app.infrastructure.database.session import SessionLocal
from app.infrastructure.notifications.notifier import SmtpNotificationAdapter
from app.infrastructure.secop.socrata_client import SocrataSecopClient

logger = logging.getLogger(__name__)
scheduler = BackgroundScheduler()
notifier = SmtpNotificationAdapter()
secop_client = SocrataSecopClient()


def check_document_expirations():
    db = SessionLocal()
    try:
        docs = db.query(Document).all()
        for doc in docs:
            st = compute_document_status(doc.expiration_date)
            if st in (DocumentStatus.EXPIRED, DocumentStatus.EXPIRING_SOON):
                title = f"Documento {st.value}: {doc.category}"
                exists = (
                    db.query(Alert)
                    .filter(Alert.company_id == doc.company_id, Alert.title == title, Alert.is_read == False)
                    .first()
                )
                if not exists:
                    db.add(
                        Alert(
                            company_id=doc.company_id,
                            title=title,
                            message=f"El archivo '{doc.original_filename}' está {st.value} (vence: {doc.expiration_date}).",
                            alert_type="document_expiry",
                        )
                    )
        db.commit()
    finally:
        db.close()


def check_secop_opportunities():
    db = SessionLocal()
    try:
        profiles = db.query(WatchProfile).filter(WatchProfile.is_active == True).all()
        for p in profiles:
            kws = [k for k in p.keywords.split(",") if k.strip()]
            codes = [c for c in p.unspsc_codes.split(",") if c.strip()]
            try:
                processes = asyncio.run(
                    secop_client.search_processes(kws, codes, p.min_value, p.max_value, limit=5)
                )
            except Exception as exc:
                logger.warning("Error consultando SECOP II para perfil %s: %s", p.id, exc)
                continue

            if processes:
                title = f"Nuevos procesos SECOP II ({p.name})"
                msg = f"Se encontraron {len(processes)} procesos recientes. Ej: {processes[0].entity_name} - {processes[0].object_description[:120]}"
                db.add(
                    Alert(
                        company_id=p.company_id,
                        title=title,
                        message=msg,
                        alert_type="secop_match",
                    )
                )
                if p.notify_email:
                    notifier.send_alert(p.notify_email, title, msg)
        db.commit()
    finally:
        db.close()


def check_tracked_processes():
    db = SessionLocal()
    try:
        tracked = db.query(TrackedProcess).all()
        for tp in tracked:
            try:
                latest = asyncio.run(secop_client.get_process_by_id(tp.process_id))
            except Exception as exc:
                logger.warning("Error verificando proceso %s: %s", tp.process_id, exc)
                continue
            if not latest:
                continue

            changes = []
            if tp.last_secop_status and latest.status != tp.last_secop_status:
                changes.append(f"Estado cambió de '{tp.last_secop_status}' a '{latest.status}'")
            if tp.last_closing_date and latest.closing_date and latest.closing_date != tp.last_closing_date:
                changes.append(f"Fecha de cierre cambió a {latest.closing_date}")

            if changes:
                title = f"Cambio en licitación ({tp.tracking_status}): {tp.process_id}"
                msg = f"{tp.entity_name}: " + " | ".join(changes)
                db.add(
                    Alert(
                        company_id=tp.company_id,
                        title=title,
                        message=msg,
                        alert_type="process_change",
                    )
                )

            tp.last_secop_status = latest.status
            tp.last_closing_date = latest.closing_date
            tp.last_checked_at = datetime.utcnow()
        db.commit()
    finally:
        db.close()


def start_scheduler():
    if not scheduler.running:
        scheduler.add_job(check_document_expirations, "interval", hours=12, id="doc_expiry_job", replace_existing=True)
        scheduler.add_job(check_secop_opportunities, "interval", hours=6, id="secop_watch_job", replace_existing=True)
        scheduler.add_job(check_tracked_processes, "interval", hours=2, id="secop_track_job", replace_existing=True)
        scheduler.start()
