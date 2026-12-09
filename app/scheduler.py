import logging
import os
from datetime import timedelta

from apscheduler.schedulers.background import BackgroundScheduler

from .database import SessionLocal
from .models import OverstayAlert, VisitStatus, Visitor, utcnow

logger = logging.getLogger(__name__)

MAX_VISIT_HOURS = int(os.getenv("MAX_VISIT_HOURS", "8"))
CHECK_INTERVAL_MINUTES = int(os.getenv("OVERSTAY_CHECK_INTERVAL_MINUTES", "5"))

scheduler = BackgroundScheduler()


def check_overstay() -> int:
    db = SessionLocal()
    try:
        now = utcnow()
        cutoff = now - timedelta(hours=MAX_VISIT_HOURS)
        overstayed = (
            db.query(Visitor)
            .filter(Visitor.status == VisitStatus.CHECKED_IN, Visitor.checked_in_at < cutoff)
            .all()
        )
        for visitor in overstayed:
            visitor.status = VisitStatus.OVERSTAYED
            db.add(OverstayAlert(visitor_id=visitor.id, triggered_at=now))
        db.commit()
        logger.info("Overstay check completed: %d visitor(s) flagged", len(overstayed))
        return len(overstayed)
    finally:
        db.close()


def start_scheduler() -> None:
    if not scheduler.running:
        scheduler.add_job(
            check_overstay,
            trigger="interval",
            minutes=CHECK_INTERVAL_MINUTES,
            id="overstay_check",
            replace_existing=True,
        )
        scheduler.start()


def stop_scheduler() -> None:
    if scheduler.running:
        scheduler.shutdown(wait=False)
