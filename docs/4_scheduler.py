# ============================================================
# APSCHEDULER — OVERSTAY DETECTION (used in VMS)
# ============================================================
# APScheduler runs a function automatically every X minutes,
# completely independent of any HTTP request.
#
# In VMS: every 5 minutes, check if any CHECKED_IN visitor
# has been inside for more than the allowed duration.
# If yes → mark them OVERSTAYED, create an alert.
# ============================================================

from apscheduler.schedulers.background import BackgroundScheduler
from datetime import datetime, timedelta

# from database import SessionLocal
# from models import Visitor, OverstayAlert, VisitStatus

# ─── THE JOB FUNCTION ───────────────────────────────────────
# This runs on a schedule — NOT triggered by any HTTP request.
# KEY: it creates its OWN db session (can't use get_db / Depends here)

def check_overstay():
    # db = SessionLocal()   # own session — scheduler has no request context
    # try:
    #     now = datetime.utcnow()
    #     cutoff = now - timedelta(hours=8)   # allowed max visit = 8 hours
    #
    #     overstayed = db.query(Visitor).filter(
    #         Visitor.status == VisitStatus.CHECKED_IN,
    #         Visitor.checked_in_at < cutoff       # inside for more than 8 hrs
    #     ).all()
    #
    #     for visitor in overstayed:
    #         visitor.status = VisitStatus.OVERSTAYED
    #         alert = OverstayAlert(visitor_id=visitor.id, triggered_at=now)
    #         db.add(alert)
    #
    #     db.commit()
    #     print(f"[Scheduler] Overstay check done. {len(overstayed)} flagged.")
    #
    # finally:
    #     db.close()    # always close — no Depends() to do it for you
    print("[Scheduler] check_overstay() ran at", datetime.utcnow())


# ─── SCHEDULER SETUP ────────────────────────────────────────

scheduler = BackgroundScheduler()

def start_scheduler():
    scheduler.add_job(
        func     = check_overstay,     # function to run
        trigger  = "interval",         # run on a fixed interval
        minutes  = 5                   # every 5 minutes
    )
    scheduler.start()
    print("[Scheduler] Started.")

def stop_scheduler():
    scheduler.shutdown()
    print("[Scheduler] Stopped.")


# ─── WIRED INTO main.py ─────────────────────────────────────
# from scheduler import start_scheduler, stop_scheduler
#
# @app.on_event("startup")
# def on_startup():
#     start_scheduler()   # begins running when the API server starts
#
# @app.on_event("shutdown")
# def on_shutdown():
#     stop_scheduler()    # clean stop when server shuts down
