# ============================================================
# RESUME ENDPOINTS — FULLY COMMENTED
# ============================================================
# These are the 3 bullet points from your resume:
#
#   • Visitor registration, pre-registration, and approval workflows
#   • Real-time check-in / check-out with QR badge generation
#   • Live visitor tracking and status management dashboard
#
# Each section below maps directly to one of those bullets.
# ============================================================

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from datetime import datetime

# --- local imports (from the actual project) ---
# from database import get_db
# from models import Visitor, SpotRequest, Badge, VisitStatus, SpotRequestStatus
# from schemas import VisitorCreate, VisitorOut, SpotRequestCreate, SpotRequestAction
# from utils.badge_generator import generate_badge

# We'll define lightweight stand-ins here so the file runs standalone
# In the real project, you'd just import the above


# ============================================================
# BULLET 1: Visitor Registration, Pre-registration & Approval
# ============================================================

# ─── ROUTER SETUP ───────────────────────────────────────────
# APIRouter is like a "mini FastAPI app" for one module.
# All routes here get a /visitors prefix (set in main.py).
visitor_router = APIRouter(prefix="/visitors", tags=["Visitors"])
spot_router    = APIRouter(prefix="/spot-requests", tags=["Spot Requests"])


# ─── ENDPOINT: Pre-register a visitor ───────────────────────
# This is for planned visits — the host books a visitor in advance.
#
# POST /visitors/pre-register
# Body: { full_name, mobile, email, host_employee_id, host_name, purpose }
# Response: the created visitor row with auto-assigned ID and status=PENDING
#
# @visitor_router.post("/pre-register", response_model=VisitorOut, status_code=201)
# def pre_register_visitor(
#     payload: VisitorCreate,     # Pydantic validates the incoming JSON body
#     db: Session = Depends(get_db)  # SQLAlchemy session injected automatically
# ):
#     # Check: is this visitor blacklisted?
#     existing = db.query(Visitor).filter(Visitor.mobile == payload.mobile).first()
#     if existing and existing.is_blacklisted:
#         raise HTTPException(
#             status_code=403,
#             detail="Visitor is blacklisted and cannot be registered."
#         )
#
#     # Create the ORM object — this is just a Python object, not in DB yet
#     visitor = Visitor(
#         full_name        = payload.full_name,
#         mobile           = payload.mobile,
#         email            = payload.email,
#         host_employee_id = payload.host_employee_id,
#         host_name        = payload.host_name,
#         status           = VisitStatus.PENDING    # starts as PENDING
#     )
#
#     db.add(visitor)      # stage the object (like git add)
#     db.commit()          # save to DB (like git commit)
#     db.refresh(visitor)  # re-read from DB to get auto-generated ID
#
#     return visitor       # FastAPI serializes this to JSON via response_model


# ─── ENDPOINT: Initiate a spot (walk-in) request ────────────
# Walk-in visitor arrives without pre-booking.
# Guard scans their ID, initiates a spot request.
# Host must approve before the visitor can check in.
#
# POST /spot-requests/initiate
# Body: { full_name, mobile, host_employee_id, host_name, purpose }
# Response: visitor + spot_request created in one atomic DB transaction
#
# @spot_router.post("/initiate", status_code=201)
# def initiate_spot_request(
#     payload: SpotRequestCreate,
#     db: Session = Depends(get_db)
# ):
#     # KEY PATTERN: flush() + commit() for two linked rows
#
#     # Step 1: create visitor object with WAITING_APPROVAL status
#     visitor = Visitor(
#         full_name        = payload.full_name,
#         mobile           = payload.mobile,
#         host_employee_id = payload.host_employee_id,
#         host_name        = payload.host_name,
#         status           = VisitStatus.WAITING_APPROVAL
#     )
#     db.add(visitor)
#     db.flush()
#     # flush() sends the INSERT SQL to DB within the current transaction
#     # visitor.id is now available (e.g., 42), but NOT permanently saved yet
#     # Why needed? SpotRequest needs visitor.id as a foreign key
#
#     # Step 2: create spot_request referencing the visitor
#     spot_req = SpotRequest(
#         visitor_id       = visitor.id,   # only possible because we flushed above
#         host_employee_id = payload.host_employee_id,
#         status           = SpotRequestStatus.PENDING
#     )
#     db.add(spot_req)
#
#     db.commit()   # NOW both visitor AND spot_request are permanently saved
#     # If anything fails between flush and commit, BOTH rows are rolled back
#     # This is atomicity — either both saved, or neither saved
#
#     db.refresh(visitor)
#     db.refresh(spot_req)
#
#     return {"visitor": visitor, "spot_request": spot_req}


# ─── ENDPOINT: Approve or Reject a spot request ─────────────
# Host receives notification (SMS/push), then calls this endpoint.
# Action = "APPROVED" → visitor can now check in
# Action = "REJECTED" → visitor is turned away
#
# POST /spot-requests/{request_id}/action
# Body: { action: "APPROVED" | "REJECTED", remarks: "..." }
# Path param: request_id (the spot request to act on)
#
# @spot_router.post("/{request_id}/action")
# def take_action_on_spot_request(
#     request_id: int,                    # from URL path
#     payload: SpotRequestAction,         # from request body
#     db: Session = Depends(get_db)
# ):
#     # Fetch the spot request, 404 if not found
#     spot_req = db.query(SpotRequest).filter(SpotRequest.id == request_id).first()
#     if not spot_req:
#         raise HTTPException(status_code=404, detail="Spot request not found")
#
#     # Only PENDING requests can be acted on
#     if spot_req.status != SpotRequestStatus.PENDING:
#         raise HTTPException(
#             status_code=400,
#             detail=f"Request already {spot_req.status}. Cannot act again."
#         )
#
#     # Update the spot request status
#     spot_req.status  = payload.action    # "APPROVED" or "REJECTED"
#     spot_req.remarks = payload.remarks
#
#     # Update the visitor status to match
#     visitor = db.query(Visitor).filter(Visitor.id == spot_req.visitor_id).first()
#     if payload.action == SpotRequestStatus.APPROVED:
#         visitor.status = VisitStatus.APPROVED
#     else:
#         visitor.status = VisitStatus.REJECTED
#
#     db.commit()
#     return {"message": f"Spot request {payload.action}", "visitor_status": visitor.status}


# ============================================================
# BULLET 2: Real-time Check-in / Check-out with QR Badge
# ============================================================

checkin_router = APIRouter(prefix="/checkin", tags=["Check-in/out"])


# ─── ENDPOINT: Check-in ─────────────────────────────────────
# Security guard scans ID, enters visitor mobile number.
# Only APPROVED or PENDING visitors can check in.
# On check-in: status → CHECKED_IN, badge generated with QR.
#
# POST /checkin/
# Body: { mobile: "8767815241" }
#
# @checkin_router.post("/")
# def check_in_visitor(
#     payload: CheckInRequest,     # just needs mobile number
#     db: Session = Depends(get_db)
# ):
#     # Find the visitor by mobile
#     visitor = db.query(Visitor).filter(Visitor.mobile == payload.mobile).first()
#     if not visitor:
#         raise HTTPException(status_code=404, detail="Visitor not found")
#
#     # Guard: only APPROVED or PENDING visitors allowed in
#     allowed_statuses = [VisitStatus.APPROVED, VisitStatus.PENDING]
#     if visitor.status not in allowed_statuses:
#         raise HTTPException(
#             status_code=400,
#             detail=f"Visitor cannot check in. Current status: {visitor.status}"
#         )
#
#     # Update visitor status and timestamp
#     visitor.status       = VisitStatus.CHECKED_IN
#     visitor.checked_in_at = datetime.utcnow()
#
#     # Generate QR badge for this visit
#     badge = generate_badge(visitor_id=visitor.id, db=db)
#     # generate_badge creates a UUID token, saves Badge row, returns Badge object
#
#     db.commit()
#     db.refresh(visitor)
#
#     return {
#         "message"       : "Checked in successfully",
#         "visitor"       : visitor,
#         "badge_token"   : badge.token,      # unique QR code value
#         "qr_image_url"  : f"/badges/{visitor.id}/qr-image"
#     }


# ─── ENDPOINT: Check-out ────────────────────────────────────
# Visitor leaves. Guard scans QR badge.
# QR token is validated, badge deactivated, status → CHECKED_OUT.
#
# POST /checkin/checkout
# Body: { badge_token: "uuid-string" }
#
# @checkin_router.post("/checkout")
# def check_out_visitor(
#     payload: CheckOutRequest,    # contains badge_token from QR scan
#     db: Session = Depends(get_db)
# ):
#     # Find badge by token
#     badge = db.query(Badge).filter(
#         Badge.token     == payload.badge_token,
#         Badge.is_active == True          # expired/used tokens rejected
#     ).first()
#
#     if not badge:
#         raise HTTPException(status_code=404, detail="Invalid or already used QR token")
#
#     # Get the visitor
#     visitor = db.query(Visitor).filter(Visitor.id == badge.visitor_id).first()
#     if not visitor:
#         raise HTTPException(status_code=404, detail="Visitor not found")
#
#     # Update visitor: checked out
#     visitor.status        = VisitStatus.CHECKED_OUT
#     visitor.checked_out_at = datetime.utcnow()
#
#     # Deactivate the badge so it can't be reused
#     badge.is_active = False
#
#     db.commit()
#     return {
#         "message"        : "Checked out successfully",
#         "visitor_name"   : visitor.full_name,
#         "checked_out_at" : visitor.checked_out_at
#     }


# ============================================================
# BULLET 3: Live Visitor Tracking & Status Management
# ============================================================

# ─── ENDPOINT: Live visitors (currently inside) ─────────────
# Returns all visitors who are currently CHECKED_IN.
# Used by the security dashboard to see who is inside right now.
#
# GET /visitors/live
#
# @visitor_router.get("/live", response_model=list[VisitorOut])
# def get_live_visitors(db: Session = Depends(get_db)):
#     visitors = db.query(Visitor).filter(
#         Visitor.status == VisitStatus.CHECKED_IN
#     ).all()
#     return visitors  # FastAPI serializes list automatically


# ─── ENDPOINT: Approved visitors (ready to enter) ───────────
# Returns APPROVED visitors who haven't checked in yet.
# Guard uses this to verify visitors at the gate.
#
# GET /visitors/approved-list
#
# @visitor_router.get("/approved-list", response_model=list[VisitorOut])
# def get_approved_visitors(db: Session = Depends(get_db)):
#     visitors = db.query(Visitor).filter(
#         Visitor.status == VisitStatus.APPROVED
#     ).all()
#     return visitors


# ─── ENDPOINT: Overstayed visitors ──────────────────────────
# APScheduler runs every 5 min and marks overstayed visitors.
# This endpoint lets the dashboard display those alerts.
#
# GET /visitors/overstayed
#
# @visitor_router.get("/overstayed", response_model=list[VisitorOut])
# def get_overstayed_visitors(db: Session = Depends(get_db)):
#     visitors = db.query(Visitor).filter(
#         Visitor.status == VisitStatus.OVERSTAYED
#     ).all()
#     return visitors


# ─── ENDPOINT: Get a single visitor by ID ───────────────────
# GET /visitors/{visitor_id}
# Path param: visitor_id (integer)
#
# @visitor_router.get("/{visitor_id}", response_model=VisitorOut)
# def get_visitor(
#     visitor_id: int,             # FastAPI extracts this from the URL
#     db: Session = Depends(get_db)
# ):
#     visitor = db.query(Visitor).filter(Visitor.id == visitor_id).first()
#     if not visitor:
#         raise HTTPException(status_code=404, detail="Visitor not found")
#     return visitor


# ============================================================
# HOW THESE ARE REGISTERED IN main.py
# ============================================================
#
# from fastapi import FastAPI
# from routers.visitors      import visitor_router
# from routers.spot_requests import spot_router
# from routers.checkin       import checkin_router
#
# app = FastAPI(title="Visitor Management System")
#
# app.include_router(visitor_router)    # /visitors/*
# app.include_router(spot_router)       # /spot-requests/*
# app.include_router(checkin_router)    # /checkin/*
#
# That's it. FastAPI auto-generates:
#   - /docs  → Swagger UI (click and test every endpoint)
#   - /redoc → ReDoc documentation
