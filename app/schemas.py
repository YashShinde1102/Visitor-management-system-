from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, EmailStr, field_validator

from .models import SpotRequestStatus, UserRole, VisitStatus


def _validate_mobile(value: str) -> str:
    if not value.isdigit() or len(value) != 10:
        raise ValueError("Mobile number must contain exactly 10 digits")
    return value


class UserCreate(BaseModel):
    email: EmailStr
    password: str
    role: UserRole

    @field_validator("password")
    @classmethod
    def password_length(cls, value: str) -> str:
        if len(value) < 8:
            raise ValueError("Password must contain at least 8 characters")
        return value


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: EmailStr
    role: UserRole


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class VisitorCreate(BaseModel):
    full_name: str
    mobile: str
    email: Optional[EmailStr] = None
    host_employee_id: int
    host_name: str

    @field_validator("mobile")
    @classmethod
    def mobile_format(cls, value: str) -> str:
        return _validate_mobile(value)


class VisitorOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    mobile: str
    email: Optional[str] = None
    host_employee_id: int
    host_name: str
    status: VisitStatus
    is_blacklisted: bool
    checked_in_at: Optional[datetime] = None
    checked_out_at: Optional[datetime] = None
    created_at: datetime


class SpotRequestCreate(VisitorCreate):
    pass


class SpotRequestAction(BaseModel):
    action: SpotRequestStatus
    remarks: Optional[str] = None

    @field_validator("action")
    @classmethod
    def decision_only(cls, value: SpotRequestStatus) -> SpotRequestStatus:
        if value == SpotRequestStatus.PENDING:
            raise ValueError("Action must be APPROVED or REJECTED")
        return value


class SpotRequestOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    visitor_id: int
    host_employee_id: int
    status: SpotRequestStatus
    remarks: Optional[str] = None
    created_at: datetime


class CheckInRequest(BaseModel):
    mobile: str

    @field_validator("mobile")
    @classmethod
    def mobile_format(cls, value: str) -> str:
        return _validate_mobile(value)


class CheckOutRequest(BaseModel):
    badge_token: str


class BadgeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    visitor_id: int
    token: str
    is_active: bool
    created_at: datetime


class CheckInResponse(BaseModel):
    visitor: VisitorOut
    badge_token: str
    qr_image_url: str


class BadgeVerification(BaseModel):
    visitor_name: str
    host_name: str
    status: VisitStatus
    checked_in_at: Optional[datetime] = None


class AlertOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    visitor_id: int
    triggered_at: datetime
    is_resolved: bool
