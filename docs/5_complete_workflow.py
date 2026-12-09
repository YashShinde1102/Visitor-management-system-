# ============================================================
# VMS — COMPLETE WORKFLOW FROM START TO END
# ============================================================
# Every possible path a visitor can take through the system.
# Read this like a story — top to bottom.
# ============================================================


# ============================================================
# WHO ARE THE ACTORS?
# ============================================================
#
#  1. VISITOR       — person coming to the office
#  2. GUARD         — security at the gate (uses guard interface)
#  3. HOST          — employee the visitor is coming to meet
#  4. SYSTEM        — automated background jobs (APScheduler)
#  5. ADMIN         — office manager (can blacklist, view reports)


# ============================================================
# PATH A: PRE-REGISTERED VISITOR (planned visit)
# ============================================================
#
# Scenario: Rahul (host) books a visitor Yash in advance.
#
#  1. HOST books the visit
#     → POST /visitors/pre-register
#     → Body: { full_name, mobile, email, host_employee_id, host_name }
#     → visitor created with status = PENDING
#     → Yash gets an SMS: "Your visit is confirmed for tomorrow 10am"
#
#  2. Yash arrives at gate next day
#     → Guard asks for name/mobile
#     → Guard checks GET /visitors/approved-list
#        (or searches by mobile)
#     → Yash is on the list with status = PENDING or APPROVED
#
#  3. Guard checks him in
#     → POST /checkin/
#     → Body: { mobile: "8767815241" }
#     → System checks: status must be PENDING or APPROVED
#     → visitor.status = CHECKED_IN
#     → visitor.checked_in_at = now
#     → Badge created with UUID token, QR image generated
#     → Response: { badge_token, qr_image_url }
#     → Guard prints QR badge and hands it to Yash
#
#  4. Yash is inside — guard can see him on dashboard
#     → GET /visitors/live  → returns all CHECKED_IN visitors
#     → Yash appears here
#
#  5. Yash leaves
#     → Guard scans Yash's QR badge
#     → POST /checkin/checkout
#     → Body: { badge_token: "uuid-from-qr" }
#     → System validates token (Badge.is_active must be True)
#     → visitor.status = CHECKED_OUT
#     → visitor.checked_out_at = now
#     → badge.is_active = False  (can't reuse the QR)
#     → Yash disappears from /visitors/live
#
#  FLOW DIAGRAM:
#
#  HOST pre-registers
#       ↓
#  visitor.status = PENDING
#       ↓
#  Guard checks in (POST /checkin/)
#       ↓
#  visitor.status = CHECKED_IN  +  Badge(QR) created
#       ↓
#  Guard scans QR on exit (POST /checkin/checkout)
#       ↓
#  visitor.status = CHECKED_OUT  +  badge.is_active = False


# ============================================================
# PATH B: WALK-IN VISITOR (no pre-booking)
# ============================================================
#
# Scenario: Amit shows up without any prior booking.
#           He wants to meet Neha (employee).
#
#  1. Amit arrives at gate
#     → No QR, not in system, not on any list
#     → Guard takes his name + mobile + who he wants to meet
#
#  2. Guard initiates a spot request
#     → POST /spot-requests/initiate
#     → Body: { full_name, mobile, host_employee_id, host_name }
#     → TWO things created atomically (flush + commit pattern):
#         a. Visitor row  → status = WAITING_APPROVAL
#         b. SpotRequest  → status = PENDING
#     → Neha gets notified: "Amit wants to meet you. Approve?"
#
#  3. Neha approves (or rejects) from her phone/app
#     → POST /spot-requests/{id}/action
#     → Body: { action: "APPROVED", remarks: "Let him in" }
#
#     If APPROVED:
#       → spot_request.status = APPROVED
#       → visitor.status = APPROVED
#       → Guard gets notified: "Approved — let Amit in"
#
#     If REJECTED:
#       → spot_request.status = REJECTED
#       → visitor.status = REJECTED
#       → Guard turns Amit away
#
#  4. Guard checks Amit in (same as Path A from here)
#     → POST /checkin/
#     → visitor.status = CHECKED_IN
#     → Badge + QR generated NOW (first time)
#
#  5. Amit leaves → same checkout as Path A
#
#  FLOW DIAGRAM:
#
#  Amit arrives (no booking)
#       ↓
#  Guard → POST /spot-requests/initiate
#       ↓
#  visitor.status = WAITING_APPROVAL
#  spot_request.status = PENDING
#       ↓
#  Host notified
#       ↓
#       ├── APPROVED → visitor.status = APPROVED
#       │       ↓
#       │   Guard checks in → CHECKED_IN + QR created
#       │       ↓
#       │   Exit → CHECKED_OUT + badge deactivated
#       │
#       └── REJECTED → visitor.status = REJECTED → turned away


# ============================================================
# PATH C: OVERSTAYED VISITOR (automatic detection)
# ============================================================
#
# Scenario: Visitor checked in at 9am, still inside at 6pm (9 hours).
#           Max allowed = 8 hours.
#
#  APScheduler runs check_overstay() every 5 minutes:
#
#  1. SYSTEM queries:
#     → All visitors with status = CHECKED_IN
#        AND checked_in_at < (now - 8 hours)
#
#  2. For each overstayed visitor:
#     → visitor.status = OVERSTAYED
#     → OverstayAlert row created with triggered_at = now
#     → (SMS/push alert sent to guard and admin)
#
#  3. Guard/Admin can view alerts:
#     → GET /visitors/overstayed  → list of all OVERSTAYED visitors
#     → GET /alerts/              → list of all OverstayAlert records
#
#  4. Guard physically locates the visitor and checks them out:
#     → POST /checkin/checkout (scan QR)
#     → visitor.status = CHECKED_OUT
#
#  FLOW DIAGRAM:
#
#  Visitor CHECKED_IN at 9:00am
#       ↓
#  6:00pm — Scheduler fires check_overstay()
#       ↓
#  checked_in_at < now - 8hrs  →  TRUE
#       ↓
#  visitor.status = OVERSTAYED
#  OverstayAlert created
#       ↓
#  Guard sees alert on dashboard (GET /alerts/)
#       ↓
#  Guard locates visitor → scans QR → POST /checkin/checkout
#       ↓
#  visitor.status = CHECKED_OUT


# ============================================================
# PATH D: BLACKLISTED VISITOR (blocked entry)
# ============================================================
#
# Scenario: Ravi was marked blacklisted by admin last month.
#           He shows up today trying to enter.
#
#  1. Guard enters Ravi's mobile for pre-registration or check-in
#
#  2. System checks:
#     → db.query(Visitor).filter(Visitor.mobile == mobile).first()
#     → existing.is_blacklisted == True
#
#  3. System returns:
#     → HTTP 403 Forbidden
#     → { "detail": "Visitor is blacklisted and cannot be registered." }
#
#  4. Guard denies entry. Ravi cannot proceed.
#
#  FLOW DIAGRAM:
#
#  Ravi arrives
#       ↓
#  Guard enters mobile
#       ↓
#  System: is_blacklisted == True?
#       ↓
#  YES → HTTP 403 → Entry denied
#  NO  → proceed with Path A or B


# ============================================================
# PATH E: BADGE QR VERIFICATION (during visit)
# ============================================================
#
# Scenario: Internal checkpoint — guard at floor 2 wants to
#           verify that the visitor badge is valid and active.
#
#  1. Guard scans QR on Yash's badge
#     → QR contains a UUID token string
#
#  2. Guard's app calls:
#     → POST /badges/verify/{token}
#     → System looks up: Badge where token = UUID and is_active = True
#
#  3. Response:
#     If valid:
#       → { visitor_name, checked_in_at, host_name, status: "CHECKED_IN" }
#     If invalid/expired:
#       → HTTP 404: "Invalid or already used QR token"
#
#  4. Guard also retrieves QR image if needed:
#     → GET /badges/{visitor_id}/qr-image
#     → Returns PNG image of the QR code


# ============================================================
# COMPLETE STATUS STATE MACHINE
# ============================================================
#
#  PENDING  ──────────────────────────────────────► CHECKED_IN
#  (pre-registered, waiting to arrive)               (guard checked in)
#                                                         │
#  WAITING_APPROVAL ──► APPROVED ──────────────────► CHECKED_IN
#  (walk-in, host                                         │
#   not responded yet)                                    │
#                                                         ▼
#  WAITING_APPROVAL ──► REJECTED              ► CHECKED_OUT
#  (host said no)                               (left building)
#
#                                              CHECKED_IN ──► OVERSTAYED
#                                              (inside too long, auto-flagged)
#
#  is_blacklisted = True  →  entry blocked at registration step


# ============================================================
# ALL ENDPOINTS — ONE-LINE SUMMARY
# ============================================================
#
#  VISITOR REGISTRATION & APPROVAL
#  ─────────────────────────────────────────────────────
#  POST /visitors/pre-register          Create a planned visitor (PENDING)
#  GET  /visitors/approved-list         List APPROVED visitors at gate
#  GET  /visitors/live                  List currently CHECKED_IN visitors
#  GET  /visitors/overstayed            List OVERSTAYED visitors
#  GET  /visitors/{id}                  Get one visitor's details
#
#  SPOT REQUESTS (walk-ins)
#  ─────────────────────────────────────────────────────
#  POST /spot-requests/initiate         Guard: new walk-in request
#  POST /spot-requests/{id}/action      Host: approve or reject
#  GET  /spot-requests/pending          List unanswered spot requests
#  GET  /spot-requests/{id}             Get one spot request
#
#  CHECK-IN / CHECK-OUT
#  ─────────────────────────────────────────────────────
#  POST /checkin/                       Guard: check in by mobile number
#  POST /checkin/checkout               Guard: check out by QR token
#
#  BADGES
#  ─────────────────────────────────────────────────────
#  GET  /badges/{visitor_id}            Get badge details
#  GET  /badges/{visitor_id}/qr-image   Get QR PNG image
#  POST /badges/verify/{token}          Verify QR token at checkpoint
#
#  ALERTS (overstay)
#  ─────────────────────────────────────────────────────
#  GET  /alerts/                        List all overstay alerts
#  POST /alerts/run-check               Manually trigger overstay check
#  GET  /alerts/visitor/{id}            Get alerts for one visitor


# ============================================================
# DATABASE TABLES AND WHAT THEY STORE
# ============================================================
#
#  visitors
#  ────────────────────────────────────────────────
#  id, full_name, mobile, email
#  host_employee_id, host_name
#  status (PENDING/WAITING_APPROVAL/APPROVED/
#          CHECKED_IN/CHECKED_OUT/REJECTED/OVERSTAYED)
#  is_blacklisted
#  checked_in_at, checked_out_at, created_at
#
#  spot_requests
#  ────────────────────────────────────────────────
#  id, visitor_id (FK → visitors)
#  host_employee_id, status (PENDING/APPROVED/REJECTED)
#  remarks, created_at
#
#  badges
#  ────────────────────────────────────────────────
#  id, visitor_id (FK → visitors)
#  token (UUID — unique per visit)
#  is_active (True until checkout)
#  created_at
#
#  overstay_alerts
#  ────────────────────────────────────────────────
#  id, visitor_id (FK → visitors)
#  triggered_at, is_resolved


# ============================================================
# TECH STACK SUMMARY (say this in interview)
# ============================================================
#
#  FastAPI      →  REST API framework, auto Swagger at /docs
#  SQLAlchemy   →  ORM — Python objects talk to SQLite/MySQL/Postgres
#  Pydantic     →  Request validation, response serialization
#  APScheduler  →  Background job — overstay detection every 5 min
#  qrcode[pil]  →  Generates QR PNG from UUID token
#  Uvicorn      →  ASGI server that runs the FastAPI app
#  SQLite       →  Database for dev (swap to MySQL in production)
