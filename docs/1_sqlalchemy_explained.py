# ============================================================
# SQLALCHEMY — COMPLETE EXPLANATION WITH CODE
# ============================================================
# SQLAlchemy is a Python library that lets you talk to a database
# using Python objects instead of writing raw SQL queries.
#
# Without SQLAlchemy:
#   cursor.execute("INSERT INTO visitors (name, mobile) VALUES ('Yash', '8767815241')")
#
# With SQLAlchemy:
#   visitor = Visitor(name="Yash", mobile="8767815241")
#   db.add(visitor)
#   db.commit()
#
# That's it. Python objects → database rows. No raw SQL needed.
# ============================================================

from sqlalchemy import create_engine, Column, Integer, String, Boolean, DateTime, Enum
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session
from datetime import datetime
import enum

# ─────────────────────────────────────────
# STEP 1: Create Engine
# ─────────────────────────────────────────
# The engine is the connection to your database.
# It knows WHERE the database is and HOW to talk to it.
#
# SQLite  → "sqlite:///./mydb.db"        (file on disk, no server needed)
# MySQL   → "mysql+pymysql://user:pass@localhost/dbname"
# Postgres→ "postgresql://user:pass@localhost/dbname"
#
# The beauty: your model code stays EXACTLY the same.
# Only this one line changes when you switch databases.

DATABASE_URL = "sqlite:///./visitor_mgmt.db"

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False}  # SQLite-specific setting
    # For MySQL/Postgres, remove connect_args entirely
)


# ─────────────────────────────────────────
# STEP 2: SessionLocal
# ─────────────────────────────────────────
# A "session" is like a temporary workspace.
# You make changes inside the session.
# Nothing is saved to the database until you call db.commit().
# If something goes wrong, you call db.rollback() to undo everything.
#
# Think of it like a Google Doc:
#   - You type stuff (db.add, changes)
#   - You hit Save (db.commit)
#   - Or you close without saving (db.rollback / db.close)

SessionLocal = sessionmaker(
    bind=engine,
    autocommit=False,   # don't auto-save, we control when to commit
    autoflush=False     # don't auto-flush (we'll explain flush below)
)


# ─────────────────────────────────────────
# STEP 3: Base
# ─────────────────────────────────────────
# All your models (tables) MUST inherit from Base.
# Base keeps track of all models so it can create their tables.

Base = declarative_base()


# ─────────────────────────────────────────
# STEP 4: Define a Model (= a Table)
# ─────────────────────────────────────────
# Each class = one table in the database
# Each Column = one column in that table

class VisitStatus(str, enum.Enum):
    PENDING          = "PENDING"
    WAITING_APPROVAL = "WAITING_APPROVAL"
    APPROVED         = "APPROVED"
    CHECKED_IN       = "CHECKED_IN"
    CHECKED_OUT      = "CHECKED_OUT"
    REJECTED         = "REJECTED"
    OVERSTAYED       = "OVERSTAYED"


class Visitor(Base):
    __tablename__ = "visitors"   # actual table name in the database

    # Column(Type, options)
    id               = Column(Integer, primary_key=True, index=True)
    # primary_key=True → auto-increments (1, 2, 3...)
    # index=True       → speeds up lookups by this column

    full_name        = Column(String, nullable=False)
    # nullable=False   → this field is REQUIRED, cannot be empty

    mobile           = Column(String, nullable=False, index=True)
    # index=True on mobile → because guards search by mobile number a lot

    email            = Column(String, nullable=True)
    # nullable=True    → this field is OPTIONAL

    host_employee_id = Column(Integer, nullable=False)
    host_name        = Column(String, nullable=False)

    status           = Column(Enum(VisitStatus), default=VisitStatus.PENDING)
    # Enum → only allows the specific values defined in VisitStatus
    # default → if not provided, uses PENDING automatically

    is_blacklisted   = Column(Boolean, default=False)
    # Boolean → True or False only

    checked_in_at    = Column(DateTime, nullable=True)
    checked_out_at   = Column(DateTime, nullable=True)
    created_at       = Column(DateTime, default=datetime.utcnow)
    # default=datetime.utcnow → automatically sets to current time when row is created


# ─────────────────────────────────────────
# STEP 5: Create all tables
# ─────────────────────────────────────────
# This reads all classes that inherit from Base
# and creates their tables in the database if they don't exist.
# Safe to call multiple times — won't overwrite existing data.

Base.metadata.create_all(bind=engine)


# ─────────────────────────────────────────
# STEP 6: get_db() — The Dependency Function
# ─────────────────────────────────────────
# This is used with FastAPI's Depends() system.
# It opens a session at the start of a request,
# gives it to your route handler, and closes it when done.
#
# The "yield" keyword makes this a generator function.
# Everything BEFORE yield = setup
# Everything AFTER yield  = teardown (cleanup)

def get_db():
    db = SessionLocal()    # open a new session
    try:
        yield db           # give the session to the route handler
    finally:
        db.close()         # ALWAYS close the session, even if an error occurred


# ─────────────────────────────────────────
# STEP 7: Core Operations
# ─────────────────────────────────────────

def demo_operations():
    db = SessionLocal()

    # CREATE — add a new row
    new_visitor = Visitor(
        full_name="Yash Shinde",
        mobile="8767815241",
        host_employee_id=101,
        host_name="Rahul Kumar"
    )
    db.add(new_visitor)
    db.commit()           # saves to database
    db.refresh(new_visitor)  # re-reads the row (gets auto-generated id, etc.)
    print(new_visitor.id)    # now has an ID like 1, 2, 3...

    # READ — fetch rows
    visitor = db.query(Visitor).filter(Visitor.id == 1).first()
    # .first()  → returns one row or None
    # .all()    → returns a list of all matching rows

    all_visitors = db.query(Visitor).all()

    # Filter with multiple conditions
    approved = db.query(Visitor).filter(
        Visitor.status == VisitStatus.APPROVED,
        Visitor.is_blacklisted == False
    ).all()

    # Search by name (LIKE query)
    search_results = db.query(Visitor).filter(
        Visitor.full_name.ilike("%yash%")  # case-insensitive search
    ).all()

    # UPDATE — change a value
    visitor.status = VisitStatus.CHECKED_IN
    visitor.checked_in_at = datetime.utcnow()
    db.commit()   # saves the changes

    # DELETE — remove a row
    db.delete(visitor)
    db.commit()

    db.close()


# ─────────────────────────────────────────
# STEP 8: flush() vs commit() — IMPORTANT
# ─────────────────────────────────────────
# This is the thing most interviewers ask about.
#
# db.flush()  → sends SQL to the database WITHIN the transaction
#               the row gets an ID, but it's NOT saved permanently
#               can still be rolled back
#
# db.commit() → permanently saves everything to the database
#               cannot be undone
#
# WHY do we need flush()?
# When creating a visitor + spot_request in one go,
# you need visitor.id to link to spot_request.
# But visitor.id only exists after the INSERT runs.
# flush() runs the INSERT (gives you the ID) without committing.

def demo_flush():
    db = SessionLocal()

    visitor = Visitor(full_name="Walk-in Guy", mobile="9999999999",
                      host_employee_id=5, host_name="HR Team")
    db.add(visitor)
    db.flush()                  # visitor.id is now available (e.g., 42)
    print(visitor.id)           # prints 42 — but NOT in DB permanently yet

    # now we can use visitor.id safely
    # spot_req = SpotRequest(visitor_id=visitor.id, ...)
    # db.add(spot_req)

    db.commit()                 # NOW both visitor and spot_req are saved permanently
    db.close()
