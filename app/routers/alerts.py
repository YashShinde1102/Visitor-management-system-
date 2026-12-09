from typing import List

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..auth import get_current_user, require_role
from ..database import get_db
from ..models import OverstayAlert, User, UserRole
from ..scheduler import check_overstay
from ..schemas import AlertOut

router = APIRouter(prefix="/alerts", tags=["Alerts"])


@router.get("/", response_model=List[AlertOut])
def list_alerts(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    return db.query(OverstayAlert).order_by(OverstayAlert.triggered_at.desc()).all()


@router.post("/run-check")
def run_overstay_check(_: User = Depends(require_role(UserRole.ADMIN))):
    return {"flagged": check_overstay()}


@router.get("/visitor/{visitor_id}", response_model=List[AlertOut])
def visitor_alerts(
    visitor_id: int, db: Session = Depends(get_db), _: User = Depends(get_current_user)
):
    return db.query(OverstayAlert).filter(OverstayAlert.visitor_id == visitor_id).all()
