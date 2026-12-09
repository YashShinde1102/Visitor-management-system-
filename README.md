# Visitor Management System

A backend service for managing office visitors from registration to checkout. It supports pre-registered and walk-in visits, host approval, QR badges, automatic overstay detection and role-based access control.

## Technology

| Component | Technology |
|---|---|
| API framework | FastAPI, served with Uvicorn |
| Persistence | SQLAlchemy ORM (SQLite for development, MySQL for production) |
| Validation | Pydantic v2 |
| Background jobs | APScheduler |
| Badges | `qrcode` with Pillow |
| Authentication | JWT (`python-jose`), bcrypt password hashing |

## Project structure

```
app/
  main.py            Application setup, router registration, scheduler lifecycle
  database.py        Engine, session factory and the get_db dependency
  models.py          ORM models and status enumerations
  schemas.py         Request and response schemas
  auth.py            Password hashing, JWT creation, role enforcement
  scheduler.py       Overstay detection job
  routers/
    auth_routes.py   Registration and login
    visitors.py      Pre-registration, listings, blacklisting
    spot_requests.py Walk-in requests and host decisions
    checkin.py       Check-in and check-out
    badges.py        Badge lookup, QR image, verification
    alerts.py        Overstay alerts
requirements.txt
```

## Running locally

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Interactive documentation is available at `http://127.0.0.1:8000/docs`.

### Configuration

| Variable | Default | Description |
|---|---|---|
| `DATABASE_URL` | `sqlite:///./vms.db` | SQLAlchemy connection string, for example `mysql+pymysql://user:password@host/vms` |
| `SECRET_KEY` | development value | JWT signing key. Set a strong value outside development. |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `30` | Token lifetime |
| `MAX_VISIT_HOURS` | `8` | Time inside after which a visitor is flagged as overstayed |
| `OVERSTAY_CHECK_INTERVAL_MINUTES` | `5` | Frequency of the overstay job |

## Roles and access

| Role | Permissions |
|---|---|
| `guard` | Check in and check out visitors, initiate walk-in requests |
| `host` | Pre-register visitors, approve or reject walk-in requests |
| `admin` | All operations, user creation, blacklisting, manual overstay check |

The first account created through `POST /auth/register` may take any role, which is how the initial admin is created. After that, only an admin can create users.

Authentication verifies the token and returns `401` on failure. Authorization compares the role in the token with the roles allowed for the endpoint and returns `403` on failure. Tokens carry the user id, role and expiry; a role change takes effect when the previous token expires.

## Visitor lifecycle

### Pre-registered visit
1. A host or admin calls `POST /visitors/pre-register`. The visit starts as `PENDING`.
2. On arrival, the guard calls `POST /checkin/` with the visitor's mobile number. The visit becomes `CHECKED_IN` and a badge with a unique token is created.
3. On exit, the guard submits the badge token to `POST /checkin/checkout`. The visit becomes `CHECKED_OUT` and the badge is deactivated.

### Walk-in visit
1. A guard calls `POST /spot-requests/initiate`. A visitor in `WAITING_APPROVAL` and a linked spot request in `PENDING` are created in a single transaction.
2. The host decides through `POST /spot-requests/{id}/action`. The visitor becomes `APPROVED` or `REJECTED`.
3. An approved visitor is checked in and checked out as above. No badge exists until check-in.

### Overstay detection
`app/scheduler.py` runs every five minutes. Visitors in `CHECKED_IN` whose check-in time exceeds `MAX_VISIT_HOURS` are moved to `OVERSTAYED` and an alert is recorded. The job opens its own database session because it runs outside any request.

### Blacklist
An admin blacklists a visitor with `POST /visitors/{id}/blacklist`. Every record with the same mobile number is marked, and further registration, walk-in requests and check-in for that number return `403`.

### Status transitions

```
PENDING ----------------------------> CHECKED_IN --> CHECKED_OUT
WAITING_APPROVAL --> APPROVED -------> CHECKED_IN
WAITING_APPROVAL --> REJECTED
CHECKED_IN --> OVERSTAYED --> CHECKED_OUT
```

## Endpoints

| Method | Path | Roles | Description |
|---|---|---|---|
| POST | `/auth/register` | first user, then admin | Create a user |
| POST | `/auth/login` | public | Obtain an access token |
| POST | `/visitors/pre-register` | host, admin | Register a planned visit |
| GET | `/visitors/live` | any | Visitors currently inside |
| GET | `/visitors/approved-list` | any | Visitors expected or approved, not yet inside |
| GET | `/visitors/overstayed` | any | Visitors past the allowed duration |
| GET | `/visitors/{id}` | any | Visitor details |
| POST | `/visitors/{id}/blacklist` | admin | Blacklist a visitor |
| POST | `/spot-requests/initiate` | guard, admin | Start a walk-in request |
| POST | `/spot-requests/{id}/action` | host, admin | Approve or reject |
| GET | `/spot-requests/pending` | any | Undecided requests |
| GET | `/spot-requests/{id}` | any | Request details |
| POST | `/checkin/` | guard, admin | Check in by mobile number |
| POST | `/checkin/checkout` | guard, admin | Check out by badge token |
| GET | `/badges/{visitor_id}` | any | Active badge |
| GET | `/badges/{visitor_id}/qr-image` | any | QR code as PNG |
| POST | `/badges/verify/{token}` | any | Validate a badge |
| GET | `/alerts/` | any | All overstay alerts |
| GET | `/alerts/visitor/{id}` | any | Alerts for one visitor |
| POST | `/alerts/run-check` | admin | Run the overstay check immediately |

## Data model

- **users**: id, email, hashed_password, role, created_at
- **visitors**: id, full_name, mobile, email, host_employee_id, host_name, status, is_blacklisted, checked_in_at, checked_out_at, created_at
- **spot_requests**: id, visitor_id, host_employee_id, status, remarks, created_at
- **badges**: id, visitor_id, token, is_active, created_at
- **overstay_alerts**: id, visitor_id, triggered_at, is_resolved
