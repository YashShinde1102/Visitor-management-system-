import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ..auth import require_role
from ..database import get_db
from ..models import Badge, User, UserRole, VisitStatus, Visitor, utcnow
from ..schemas import CheckInRequest, CheckInResponse, CheckOutRequest, VisitorOut
from .visitors import ensure_not_blacklisted

router = APIRouter(prefix="/checkin", tags=["Check-in and Check-out"])

ELIGIBLE_FOR_CHECKIN = (VisitStatus.PENDING, VisitStatus.APPROVED)
ELIGIBLE_FOR_CHECKOUT = (VisitStatus.CHECKED_IN, VisitStatus.OVERSTAYED)


@router.post("/", response_model=CheckInResponse, status_code=status.HTTP_201_CREATED)
def check_in(
    payload: CheckInRequest,
    db: Session = Depends(get_db),
    _: User = Depends(require_role(UserRole.GUARD, UserRole.ADMIN)),
):
    ensure_not_blacklisted(db, payload.mobile)

    visitor = (
        db.query(Visitor)
        .filter(Visitor.mobile == payload.mobile, Visitor.status.in_(ELIGIBLE_FOR_CHECKIN))
        .order_by(Visitor.id.desc())
        .first()
    )
    if visitor is None:
        raise HTTPException(
            status_code=404, detail="No pending or approved visit found for this mobile number"
        )

    visitor.status = VisitStatus.CHECKED_IN
    visitor.checked_in_at = utcnow()

    badge = Badge(visitor_id=visitor.id, token=str(uuid.uuid4()))
    db.add(badge)
    db.commit()
    db.refresh(visitor)

    return CheckInResponse(
        visitor=VisitorOut.model_validate(visitor),
        badge_token=badge.token,
        qr_image_url=f"/badges/{visitor.id}/qr-image",
    )


@router.post("/checkout", response_model=VisitorOut)
def check_out(
    payload: CheckOutRequest,
    db: Session = Depends(get_db),
    _: User = Depends(require_role(UserRole.GUARD, UserRole.ADMIN)),
):
    badge = (
        db.query(Badge)
        .filter(Badge.token == payload.badge_token, Badge.is_active.is_(True))
        .first()
    )
    if badge is None:
        raise HTTPException(status_code=404, detail="Invalid or already used badge token")

    visitor = badge.visitor
    if visitor.status not in ELIGIBLE_FOR_CHECKOUT:
        raise HTTPException(status_code=400, detail="Visitor is not currently checked in")

    visitor.status = VisitStatus.CHECKED_OUT
    visitor.checked_out_at = utcnow()
    badge.is_active = False
    db.commit()
    db.refresh(visitor)
    return visitor
