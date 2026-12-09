# Visitor Management System (VMS)

Design notes and annotated code walkthroughs for a backend Visitor Management System built during an internship at bizAmica Software Pvt. Ltd.

The VMS manages the full lifecycle of an office visitor: pre-registration, walk-in approval, check-in with a QR badge, checkout, and automatic overstay detection. Access is controlled with JWT and role-based permissions.

> **About this repository:** the `docs/` folder holds annotated walkthrough files that explain the design and the key code patterns. They are learning and reference material, not the full production source.

## Tech stack

| Layer | Tool | Purpose |
|---|---|---|
| API | FastAPI | REST endpoints, auto docs at `/docs` |
| Server | Uvicorn | ASGI server |
| ORM | SQLAlchemy | Python objects mapped to DB tables |
| Validation | Pydantic v2 | Request and response schemas (HTTP 422 on bad input) |
| Scheduler | APScheduler | Overstay check every 5 minutes |
| QR | qrcode[pil] | QR image from a UUID token |
| Auth | JWT (python-jose) | Login token carrying user id and role |
| Database | SQLite (dev), MySQL (prod) | Switched by changing one connection string |

## Actors

- **Visitor**: person coming to the office
- **Guard**: staff at the gate, checks visitors in and out
- **Host**: employee being visited, approves walk-ins
- **Admin**: manages blacklist and views alerts
- **System**: background scheduler

## Visitor flows

### Path A: Pre-registered visitor
1. Host books the visit: `POST /visitors/pre-register` (status `PENDING`)
2. Visitor arrives, guard finds them by mobile number
3. Guard checks in: `POST /checkin/` (status `CHECKED_IN`, badge with UUID token and QR created)
4. Visitor appears in `GET /visitors/live`
5. On exit the guard scans the QR: `POST /checkin/checkout` (status `CHECKED_OUT`, `badge.is_active = False`)

### Path B: Walk-in visitor
1. Visitor has no booking and no QR. Guard records name, mobile and host.
2. `POST /spot-requests/initiate` creates two rows in one transaction:
   a `Visitor` (`WAITING_APPROVAL`) and a `SpotRequest` (`PENDING`).
3. Host decides: `POST /spot-requests/{id}/action` (`APPROVED` or `REJECTED`).
4. If approved, the guard checks the visitor in. The QR badge is generated at this point, for the first time.
5. Checkout is the same as Path A.

### Path C: Overstay (automatic)
APScheduler runs `check_overstay()` every 5 minutes. Any `CHECKED_IN` visitor with `checked_in_at` older than 8 hours becomes `OVERSTAYED` and an `OverstayAlert` row is created. Guards see them at `GET /visitors/overstayed`.

### Path D: Blacklisted visitor
Registration and check-in look up `is_blacklisted`. If true the API returns HTTP 403 and entry is denied.

### Path E: Badge verification
`POST /badges/verify/{token}` returns the visitor details if the badge is active, otherwise HTTP 404.

## Status state machine

```
PENDING ------------------------------> CHECKED_IN --> CHECKED_OUT
WAITING_APPROVAL --> APPROVED ---------> CHECKED_IN
WAITING_APPROVAL --> REJECTED
CHECKED_IN --> OVERSTAYED --> CHECKED_OUT
```

## Key engineering points

- **Atomic walk-in creation.** `db.flush()` assigns the visitor's ID inside the open transaction, the linked `SpotRequest` uses it, and a single `db.commit()` saves both. A failure leaves nothing half-written.
- **Scheduler opens its own DB session.** `Depends(get_db)` only works inside an HTTP request, so the job calls `SessionLocal()` itself and closes it in `finally`.
- **QR badges are single-use.** The QR holds a UUID token. Checkout sets `is_active = False`, so the same badge cannot be reused.
- **ORM keeps the DB swappable.** Moving from SQLite to MySQL changes only the connection string.
- **Pydantic validation.** Bad input (for example a mobile number that is not 10 digits) returns HTTP 422 automatically. `from_attributes = True` lets response schemas read ORM objects.

## Authentication and authorization (JWT + RBAC)

1. User logs in with email and password. The server verifies the hashed password.
2. The server signs a JWT whose payload holds `sub` (user id), `role` and `exp`.
3. The client sends the token in the `Authorization: Bearer <token>` header.
4. `get_current_user` verifies the signature and expiry. This is **authentication** and failure returns **401**.
5. `require_role("guard", "admin")` compares the role from the token to the allowed roles. This is **authorization** and failure returns **403**.

| Role | Allowed |
|---|---|
| guard | check-in, checkout, initiate spot requests |
| host | approve or reject spot requests |
| admin | everything, plus blacklist and alerts |

The JWT payload is only Base64 encoded, so it must never hold passwords or secrets. A role change takes effect when the old token expires.

## Endpoint summary

| Area | Endpoints |
|---|---|
| Visitors | `POST /visitors/pre-register`, `GET /visitors/live`, `GET /visitors/approved-list`, `GET /visitors/overstayed`, `GET /visitors/{id}` |
| Spot requests | `POST /spot-requests/initiate`, `POST /spot-requests/{id}/action`, `GET /spot-requests/pending`, `GET /spot-requests/{id}` |
| Check-in / out | `POST /checkin/`, `POST /checkin/checkout` |
| Badges | `GET /badges/{visitor_id}`, `GET /badges/{visitor_id}/qr-image`, `POST /badges/verify/{token}` |
| Alerts | `GET /alerts/`, `POST /alerts/run-check`, `GET /alerts/visitor/{id}` |

## Database tables

- **visitors**: id, full_name, mobile, email, host_employee_id, host_name, status, is_blacklisted, checked_in_at, checked_out_at, created_at
- **spot_requests**: id, visitor_id (FK), host_employee_id, status, remarks, created_at
- **badges**: id, visitor_id (FK), token (UUID), is_active, created_at
- **overstay_alerts**: id, visitor_id (FK), triggered_at, is_resolved

## Walkthrough files (`docs/`)

| File | Contents |
|---|---|
| `1_sqlalchemy_explained.py` | Engine, session, models, CRUD, flush vs commit |
| `2_endpoints_with_comments.py` | Core endpoints with line-by-line comments |
| `3_fastapi_concepts.py` | Routing, Pydantic, Depends, HTTPException, APIRouter, ASGI |
| `4_scheduler.py` | APScheduler overstay job |
| `5_complete_workflow.py` | All visitor paths, state machine, endpoints, tables |

## Dependencies used in the project

```bash
pip install fastapi uvicorn sqlalchemy pydantic apscheduler "qrcode[pil]" "python-jose[cryptography]" "passlib[bcrypt]"
```

The walkthrough files are meant to be read alongside this README. This repository has no `main.py`, and some snippets are commented out on purpose.
