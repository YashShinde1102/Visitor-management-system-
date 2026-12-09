# ============================================================
# MOST-ASKED FASTAPI CONCEPTS — USED IN THIS PROJECT
# ============================================================
# These are the things interviewers ACTUALLY ask about.
# Each concept is explained + shown with VMS-context code.
# ============================================================

from fastapi import FastAPI, APIRouter, Depends, HTTPException, status, Query, Path
from pydantic import BaseModel, EmailStr, field_validator
from sqlalchemy.orm import Session
from typing import Optional
from datetime import datetime


# ============================================================
# CONCEPT 1: What is FastAPI? Why FastAPI over Flask/Django?
# ============================================================
#
# FastAPI is a modern Python web framework for building REST APIs.
#
# Key advantages:
#   1. ASYNC support built-in (high performance, handles more requests)
#   2. Auto-generates /docs (Swagger UI) — no manual documentation
#   3. Pydantic validation — request body validated automatically
#   4. Type hints everywhere — code is self-documenting
#   5. Dependency Injection (Depends) — clean, testable code
#
# vs Flask:
#   Flask has NO built-in validation, NO auto docs, NO type hints
#
# vs Django:
#   Django is a full web framework (templates, admin, ORM included)
#   FastAPI is just for APIs — lightweight, faster, more Pythonic
#
# In VMS: FastAPI handles all HTTP routing, Pydantic validates visitor
# data, and /docs let us test every endpoint without Postman.


# ============================================================
# CONCEPT 2: @app.get / @app.post — Route Decorators
# ============================================================
#
# A route decorator maps a URL + HTTP method to a Python function.
#
# HTTP Method → What it means:
#   GET    → Fetch/read data         (GET /visitors/live)
#   POST   → Create new data         (POST /checkin/)
#   PUT    → Replace an entire record
#   PATCH  → Update specific fields  (PATCH /visitors/{id}/status)
#   DELETE → Remove data
#
# In VMS:
#   POST /visitors/pre-register  → create a new visitor
#   POST /checkin/               → check in a visitor
#   POST /checkin/checkout       → check out a visitor
#   GET  /visitors/live          → read all checked-in visitors
#   GET  /visitors/{id}          → read one visitor

app = FastAPI()

@app.get("/visitors/live")
def get_live_visitors():
    # This function runs when someone hits GET /visitors/live
    return {"message": "returns all checked-in visitors"}

@app.post("/checkin/", status_code=201)
# status_code=201 → HTTP 201 Created (instead of default 200 OK)
# Convention: POST that creates something returns 201
def check_in():
    return {"message": "visitor checked in"}


# ============================================================
# CONCEPT 3: Path Parameters vs Query Parameters
# ============================================================

# PATH PARAMETER — part of the URL itself
# Used to identify a specific resource
# /visitors/42   → get visitor with ID 42
@app.get("/visitors/{visitor_id}")
def get_visitor(visitor_id: int):
    # FastAPI extracts 42 from URL and passes it as visitor_id=42
    # If someone sends /visitors/abc → FastAPI returns HTTP 422 (int expected)
    return {"visitor_id": visitor_id}


# QUERY PARAMETER — after the ? in the URL
# Used for filtering, sorting, pagination
# /visitors?status=CHECKED_IN&limit=10
@app.get("/visitors")
def list_visitors(
    status: Optional[str] = None,    # /visitors → status=None
    limit: int = 10,                 # /visitors?limit=20 → limit=20
    offset: int = 0                  # /visitors?offset=10 → pagination
):
    return {"status": status, "limit": limit, "offset": offset}

# In VMS — real usage:
# GET /visitors/live          → path-based (the word "live" is the resource)
# GET /visitors/42            → path param (42 identifies the visitor)
# GET /visitors?mobile=87678  → query param (filtering by mobile)


# ============================================================
# CONCEPT 4: Pydantic — Request/Response Validation
# ============================================================
#
# Pydantic checks that the request body has correct fields + types.
# If validation fails → FastAPI automatically returns HTTP 422
# You NEVER write if/else validation manually.
#
# Two uses:
#   1. Input schema (request body) — defines what client sends
#   2. Output schema (response_model) — defines what server returns

# Input schema — for POST /visitors/pre-register
class VisitorCreate(BaseModel):
    full_name        : str
    mobile           : str
    email            : Optional[str] = None    # optional field
    host_employee_id : int
    host_name        : str

    # Custom validator — runs automatically when someone sends this body
    @field_validator("mobile")
    @classmethod
    def mobile_must_be_10_digits(cls, v):
        if not v.isdigit() or len(v) != 10:
            raise ValueError("Mobile must be exactly 10 digits")
        return v
    # If mobile = "abc" → FastAPI returns:
    # HTTP 422 Unprocessable Entity
    # { "detail": [{ "msg": "Mobile must be exactly 10 digits" }] }


# Output schema — for GET /visitors/live
class VisitorOut(BaseModel):
    id           : int
    full_name    : str
    mobile       : str
    status       : str
    checked_in_at: Optional[datetime] = None

    class Config:
        from_attributes = True   # allows Pydantic to read SQLAlchemy ORM objects
        # Without this, Pydantic can't read visitor.full_name from an ORM object


# Using response_model — controls what the API returns
@app.get("/visitors/{visitor_id}", response_model=VisitorOut)
def get_visitor_with_schema(visitor_id: int):
    # Even if the ORM object has password, internal_notes, etc.,
    # response_model ensures ONLY the fields in VisitorOut are returned.
    # Security + clean contract with the frontend.
    pass


# ============================================================
# CONCEPT 5: Depends() — Dependency Injection
# ============================================================
#
# Depends() is FastAPI's system for injecting reusable logic into routes.
# Most common use: injecting a database session.
#
# WHY NOT just call SessionLocal() inside every function?
# Because Depends() handles cleanup (finally: db.close()) AUTOMATICALLY
# AND it makes testing easy — you can swap the real DB for a test DB.
#
# How it works:
#   1. FastAPI calls get_db() before your route runs
#   2. get_db() yields the session
#   3. Your route runs with that session
#   4. After your route, FastAPI calls the finally: block to close session

def get_db():
    # from database import SessionLocal
    # db = SessionLocal()
    # try:
    #     yield db       # ← route runs here, receiving `db`
    # finally:
    #     db.close()     # ← always runs, even if route throws an exception
    pass

@app.get("/visitors/{visitor_id}")
def get_visitor_depends(
    visitor_id: int,
    db: Session = Depends(get_db)   # ← FastAPI injects the session
):
    # db is a live SQLAlchemy session, ready to use
    # visitor = db.query(Visitor).filter(Visitor.id == visitor_id).first()
    pass

# You can chain dependencies:
# def get_current_user(db: Session = Depends(get_db), token: str = ...): ...
# @app.get("/me", dependencies=[Depends(get_current_user)])


# ============================================================
# CONCEPT 6: HTTPException — Returning Errors
# ============================================================
#
# HTTPException is how you tell FastAPI to return an error response.
# Never use raw "return" for errors — always raise HTTPException.

@app.get("/visitors/{visitor_id}/safe")
def get_visitor_safe(visitor_id: int, db: Session = Depends(get_db)):
    # visitor = db.query(Visitor).filter(Visitor.id == visitor_id).first()
    visitor = None  # pretend it wasn't found

    if not visitor:
        raise HTTPException(
            status_code=404,            # HTTP status code
            detail="Visitor not found"  # message in response body
        )
        # Response:
        # HTTP 404 Not Found
        # { "detail": "Visitor not found" }

    # Other common status codes:
    # 400 Bad Request   → invalid input that passed Pydantic (business logic error)
    # 401 Unauthorized  → not logged in
    # 403 Forbidden     → logged in but no permission
    # 404 Not Found     → resource doesn't exist
    # 409 Conflict      → duplicate entry
    # 422 Unprocessable → Pydantic validation failed (auto by FastAPI)
    # 500 Server Error  → something crashed (you don't raise this manually)


# ============================================================
# CONCEPT 7: APIRouter — Splitting Routes Into Files
# ============================================================
#
# Instead of putting ALL routes in main.py, split by feature.
# Each module gets its own APIRouter.
#
# visitors.py:
visitor_router = APIRouter(
    prefix="/visitors",    # all routes here get /visitors/ prefix
    tags=["Visitors"]      # groups them under "Visitors" in /docs
)

@visitor_router.get("/live")        # actual URL: GET /visitors/live
def live(): pass

@visitor_router.post("/pre-register")  # actual URL: POST /visitors/pre-register
def register(): pass

# main.py:
# app.include_router(visitor_router)  ← registers all visitor routes at once


# ============================================================
# CONCEPT 8: ASGI vs WSGI — What is Uvicorn?
# ============================================================
#
# WSGI (old): Flask, Django — synchronous, handles one request at a time
# ASGI (new): FastAPI — asynchronous, can handle thousands of concurrent requests
#
# Uvicorn = the ASGI server that runs FastAPI
# Think of it like: Uvicorn is the engine, FastAPI is the car.
#
# How you run it:
#   uvicorn main:app --reload
#   ↑      ↑    ↑    ↑
#   tool   file var  auto-restart on code change
#
# For production:
#   uvicorn main:app --host 0.0.0.0 --port 8000 --workers 4
#   (--workers uses multiple CPU cores)


# ============================================================
# CONCEPT 9: async def vs def in FastAPI
# ============================================================
#
# FastAPI supports both. The difference:
#
# def check_in():           ← normal function, runs in a thread pool
#     db.query(...)         ← blocking IO (fine for SQLAlchemy sync ORM)
#
# async def check_in():     ← async function, runs on the event loop
#     await db.query(...)   ← non-blocking IO (for async libraries)
#
# In VMS we use def (not async) because:
# SQLAlchemy's standard ORM is synchronous.
# For async SQLAlchemy you'd need AsyncSession — more complex.
#
# Rule of thumb:
# Using a sync library (requests, SQLAlchemy standard) → use def
# Using an async library (httpx, asyncpg)              → use async def


# ============================================================
# CONCEPT 10: Background Tasks vs APScheduler
# ============================================================
#
# FastAPI has built-in BackgroundTasks for running something AFTER
# the response is sent (e.g., send email after registration).
#
# from fastapi import BackgroundTasks
# @app.post("/visitors/pre-register")
# def register(payload: VisitorCreate, background_tasks: BackgroundTasks):
#     visitor = create_visitor(...)
#     background_tasks.add_task(send_sms, visitor.mobile)  # runs after response
#     return visitor
#
# BUT for SCHEDULED tasks (run every 5 min regardless of requests),
# you need APScheduler — that's what VMS uses for overstay detection.
#
# APScheduler in VMS:
#   - Runs check_and_fire_overstay_alerts() every 5 minutes
#   - Completely independent of HTTP requests
#   - Started in main.py on app startup, stopped on shutdown


# ============================================================
# QUICK REFERENCE — Status Codes to Remember
# ============================================================
#
# 200 OK           → successful GET, PUT, PATCH
# 201 Created      → successful POST (created a new resource)
# 204 No Content   → successful DELETE (nothing to return)
# 400 Bad Request  → client sent invalid data (business logic)
# 401 Unauthorized → authentication required
# 403 Forbidden    → authenticated but no permission
# 404 Not Found    → resource doesn't exist
# 409 Conflict     → duplicate / state conflict
# 422 Unprocessable→ Pydantic validation failed (auto)
# 500 Server Error → something crashed on server side
