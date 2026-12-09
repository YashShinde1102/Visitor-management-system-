import enum
from datetime import datetime, timezone

from sqlalchemy import Boolean, Column, DateTime, Enum, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from .database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class UserRole(str, enum.Enum):
    GUARD = "guard"
    HOST = "host"
    ADMIN = "admin"


class VisitStatus(str, enum.Enum):
    PENDING = "PENDING"
    WAITING_APPROVAL = "WAITING_APPROVAL"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    CHECKED_IN = "CHECKED_IN"
    CHECKED_OUT = "CHECKED_OUT"
    OVERSTAYED = "OVERSTAYED"


class SpotRequestStatus(str, enum.Enum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(120), unique=True, nullable=False, index=True)
    hashed_password = Column(String(255), nullable=False)
    role = Column(Enum(UserRole), nullable=False)
    created_at = Column(DateTime, default=utcnow, nullable=False)


class Visitor(Base):
    __tablename__ = "visitors"

    id = Column(Integer, primary_key=True, index=True)
    full_name = Column(String(120), nullable=False)
    mobile = Column(String(15), nullable=False, index=True)
    email = Column(String(120))
    host_employee_id = Column(Integer, nullable=False)
    host_name = Column(String(120), nullable=False)
    status = Column(Enum(VisitStatus), default=VisitStatus.PENDING, nullable=False, index=True)
    is_blacklisted = Column(Boolean, default=False, nullable=False)
    checked_in_at = Column(DateTime)
    checked_out_at = Column(DateTime)
    created_at = Column(DateTime, default=utcnow, nullable=False)

    spot_requests = relationship("SpotRequest", back_populates="visitor")
    badges = relationship("Badge", back_populates="visitor")
    alerts = relationship("OverstayAlert", back_populates="visitor")


class SpotRequest(Base):
    __tablename__ = "spot_requests"

    id = Column(Integer, primary_key=True, index=True)
    visitor_id = Column(Integer, ForeignKey("visitors.id"), nullable=False)
    host_employee_id = Column(Integer, nullable=False)
    status = Column(Enum(SpotRequestStatus), default=SpotRequestStatus.PENDING, nullable=False)
    remarks = Column(Text)
    created_at = Column(DateTime, default=utcnow, nullable=False)

    visitor = relationship("Visitor", back_populates="spot_requests")


class Badge(Base):
    __tablename__ = "badges"

    id = Column(Integer, primary_key=True, index=True)
    visitor_id = Column(Integer, ForeignKey("visitors.id"), nullable=False)
    token = Column(String(36), unique=True, nullable=False, index=True)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=utcnow, nullable=False)

    visitor = relationship("Visitor", back_populates="badges")


class OverstayAlert(Base):
    __tablename__ = "overstay_alerts"

    id = Column(Integer, primary_key=True, index=True)
    visitor_id = Column(Integer, ForeignKey("visitors.id"), nullable=False)
    triggered_at = Column(DateTime, default=utcnow, nullable=False)
    is_resolved = Column(Boolean, default=False, nullable=False)

    visitor = relationship("Visitor", back_populates="alerts")
