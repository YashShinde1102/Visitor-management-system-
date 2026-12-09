from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ..auth import get_current_user, require_role
from ..database import get_db
from ..models import SpotRequest, SpotRequestStatus, User, UserRole, VisitStatus, Visitor
from ..schemas import SpotRequestAction, SpotRequestCreate, SpotRequestOut
from .visitors import ensure_not_blacklisted

router = APIRouter(prefix="/spot-requests", tags=["Spot Requests"])


@router.post("/initiate", response_model=SpotRequestOut, status_code=status.HTTP_201_CREATED)
def initiate_spot_request(
    payload: SpotRequestCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_role(UserRole.GUARD, UserRole.ADMIN)),
):
    ensure_not_blacklisted(db, payload.mobile)

    visitor = Visitor(**payload.model_dump(), status=VisitStatus.WAITING_APPROVAL)
    db.add(visitor)
    db.flush()

    spot_request = SpotRequest(
        visitor_id=visitor.id,
        host_employee_id=payload.host_employee_id,
        status=SpotRequestStatus.PENDING,
    )
    db.add(spot_request)
    db.commit()
    db.refresh(spot_request)
    return spot_request


@router.post("/{request_id}/action", response_model=SpotRequestOut)
def decide_spot_request(
    request_id: int,
    payload: SpotRequestAction,
    db: Session = Depends(get_db),
    _: User = Depends(require_role(UserRole.HOST, UserRole.ADMIN)),
):
    spot_request = db.get(SpotRequest, request_id)
    if spot_request is None:
        raise HTTPException(status_code=404, detail="Spot request not found")
    if spot_request.status != SpotRequestStatus.PENDING:
        raise HTTPException(status_code=400, detail="Spot request has already been decided")

    spot_request.status = payload.action
    spot_request.remarks = payload.remarks
    spot_request.visitor.status = (
        VisitStatus.APPROVED
        if payload.action == SpotRequestStatus.APPROVED
        else VisitStatus.REJECTED
    )
    db.commit()
    db.refresh(spot_request)
    return spot_request


@router.get("/pending", response_model=List[SpotRequestOut])
def pending_spot_requests(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    return (
        db.query(SpotRequest)
        .filter(SpotRequest.status == SpotRequestStatus.PENDING)
        .order_by(SpotRequest.created_at)
        .all()
    )


@router.get("/{request_id}", response_model=SpotRequestOut)
def get_spot_request(
    request_id: int, db: Session = Depends(get_db), _: User = Depends(get_current_user)
):
    spot_request = db.get(SpotRequest, request_id)
    if spot_request is None:
        raise HTTPException(status_code=404, detail="Spot request not found")
    return spot_request
