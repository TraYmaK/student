from typing import List

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import require_operator
from app.api.ws import manager
from app.core.database import get_db
from app.models import User
from app.schemas.booking import SessionOut
from app.schemas.operator import (
    GateCommand,
    GateOut,
    OperatorOverview,
    SpotStatusUpdate,
    ViolationCreate,
    ViolationOut,
)
from app.services.operator_service import OperatorService

router = APIRouter(prefix="/operator", tags=["operator"])


@router.get("/overview", response_model=OperatorOverview)
def overview(
    lot_id: int,
    user: User = Depends(require_operator),
    db: Session = Depends(get_db),
):
    return OperatorService(db).overview(lot_id)


@router.post("/gates/{gate_id}/command", response_model=GateOut)
async def gate_command(
    gate_id: int,
    payload: GateCommand,
    user: User = Depends(require_operator),
    db: Session = Depends(get_db),
):
    gate = OperatorService(db).gate_command(gate_id, payload)
    await manager.broadcast(
        gate.lot_id, {"type": "gate_command", "gate_id": gate.id, "status": gate.status.value}
    )
    return gate


@router.post("/spots/{spot_id}/status", status_code=status.HTTP_204_NO_CONTENT)
async def set_spot_status(
    spot_id: int,
    payload: SpotStatusUpdate,
    user: User = Depends(require_operator),
    db: Session = Depends(get_db),
):
    OperatorService(db).set_spot_status(spot_id, payload)


@router.post("/sessions/{session_id}/reassign", response_model=SessionOut)
async def reassign_session(
    session_id: int,
    spot_id: int,
    user: User = Depends(require_operator),
    db: Session = Depends(get_db),
):
    session = OperatorService(db).reassign_session(session_id, spot_id)
    await manager.broadcast(
        session.lot_id, {"type": "spot_reassigned", "spot_id": session.spot_id}
    )
    return session


@router.get("/violations", response_model=List[ViolationOut])
def list_violations(
    user: User = Depends(require_operator), db: Session = Depends(get_db)
):
    return OperatorService(db).list_violations()


@router.post("/violations", response_model=ViolationOut, status_code=status.HTTP_201_CREATED)
def create_violation(
    payload: ViolationCreate,
    user: User = Depends(require_operator),
    db: Session = Depends(get_db),
):
    return OperatorService(db).create_violation(user, payload)


@router.post("/violations/{violation_id}/resolve", response_model=ViolationOut)
def resolve_violation(
    violation_id: int,
    user: User = Depends(require_operator),
    db: Session = Depends(get_db),
):
    return OperatorService(db).resolve_violation(violation_id)
