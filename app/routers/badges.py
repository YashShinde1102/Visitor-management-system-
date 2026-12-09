import io

import qrcode
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy.orm import Session

from ..auth import get_current_user
from ..database import get_db
from ..models import Badge, User
from ..schemas import BadgeOut, BadgeVerification

router = APIRouter(prefix="/badges", tags=["Badges"])


def _active_badge_for_visitor(db: Session, visitor_id: int) -> Badge:
    badge = (
        db.query(Badge)
        .filter(Badge.visitor_id == visitor_id, Badge.is_active.is_(True))
        .order_by(Badge.id.desc())
        .first()
    )
    if badge is None:
        raise HTTPException(status_code=404, detail="No active badge for this visitor")
    return badge


@router.get("/{visitor_id}", response_model=BadgeOut)
def get_badge(
    visitor_id: int, db: Session = Depends(get_db), _: User = Depends(get_current_user)
):
    return _active_badge_for_visitor(db, visitor_id)


@router.get("/{visitor_id}/qr-image")
def get_qr_image(
    visitor_id: int, db: Session = Depends(get_db), _: User = Depends(get_current_user)
):
    badge = _active_badge_for_visitor(db, visitor_id)

    buffer = io.BytesIO()
    qrcode.make(badge.token).save(buffer, format="PNG")
    return Response(content=buffer.getvalue(), media_type="image/png")


@router.post("/verify/{token}", response_model=BadgeVerification)
def verify_badge(token: str, db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    badge = db.query(Badge).filter(Badge.token == token, Badge.is_active.is_(True)).first()
    if badge is None:
        raise HTTPException(status_code=404, detail="Invalid or already used badge token")

    visitor = badge.visitor
    return BadgeVerification(
        visitor_name=visitor.full_name,
        host_name=visitor.host_name,
        status=visitor.status,
        checked_in_at=visitor.checked_in_at,
    )
