from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ..auth import get_current_user, require_role
from ..database import get_db
from ..models import User, UserRole, VisitStatus, Visitor
from ..schemas import VisitorCreate, VisitorOut

router = APIRouter(prefix="/visitors", tags=["Visitors"])


def ensure_not_blacklisted(db: Session, mobile: str) -> None:
    blocked = (
        db.query(Visitor)
        .filter(Visitor.mobile == mobile, Visitor.is_blacklisted.is_(True))
        .first()
    )
    if blocked:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Visitor is blacklisted and cannot be registered",
        )


@router.post("/pre-register", response_model=VisitorOut, status_code=status.HTTP_201_CREATED)
def pre_register(
    payload: VisitorCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_role(UserRole.HOST, UserRole.ADMIN)),
):
    ensure_not_blacklisted(db, payload.mobile)

    visitor = Visitor(**payload.model_dump(), status=VisitStatus.PENDING)
    db.add(visitor)
    db.commit()
    db.refresh(visitor)
    return visitor


@router.get("/live", response_model=List[VisitorOut])
def live_visitors(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    return db.query(Visitor).filter(Visitor.status == VisitStatus.CHECKED_IN).all()


@router.get("/approved-list", response_model=List[VisitorOut])
def approved_visitors(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    return (
        db.query(Visitor)
        .filter(Visitor.status.in_([VisitStatus.PENDING, VisitStatus.APPROVED]))
        .order_by(Visitor.created_at)
        .all()
    )


@router.get("/overstayed", response_model=List[VisitorOut])
def overstayed_visitors(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    return db.query(Visitor).filter(Visitor.status == VisitStatus.OVERSTAYED).all()


@router.post("/{visitor_id}/blacklist", response_model=VisitorOut)
def blacklist_visitor(
    visitor_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_role(UserRole.ADMIN)),
):
    visitor = db.get(Visitor, visitor_id)
    if visitor is None:
        raise HTTPException(status_code=404, detail="Visitor not found")

    db.query(Visitor).filter(Visitor.mobile == visitor.mobile).update({"is_blacklisted": True})
    db.commit()
    db.refresh(visitor)
    return visitor


@router.get("/{visitor_id}", response_model=VisitorOut)
def get_visitor(
    visitor_id: int, db: Session = Depends(get_db), _: User = Depends(get_current_user)
):
    visitor = db.get(Visitor, visitor_id)
    if visitor is None:
        raise HTTPException(status_code=404, detail="Visitor not found")
    return visitor
