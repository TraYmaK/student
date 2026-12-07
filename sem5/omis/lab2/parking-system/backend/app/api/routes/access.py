from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.ws import manager
from app.core.database import get_db
from app.models.enums import PaymentType
from app.schemas.booking import (
    AccessRequest,
    AccessResult,
    ChargeStopIn,
)
from app.services.access_service import AccessService

router = APIRouter(prefix="/access", tags=["access"])


async def _broadcast_for_session(result: AccessResult):
    if result.session:
        await manager.broadcast(
            result.session.lot_id,
            {
                "type": "access_event",
                "spot_id": result.session.spot_id,
                "status": result.session.status.value,
                "allowed": result.allowed,
            },
        )


@router.post("/entry", response_model=AccessResult)
async def entry(payload: AccessRequest, db: Session = Depends(get_db)):
    result = AccessService(db).entry(payload)
    await _broadcast_for_session(result)
    return result


@router.post("/exit", response_model=AccessResult)
async def exit(payload: AccessRequest, db: Session = Depends(get_db)):
    result = AccessService(db).exit(payload)
    await _broadcast_for_session(result)
    return result


@router.post("/sessions/{session_id}/settle", response_model=AccessResult)
async def settle(session_id: int, db: Session = Depends(get_db)):
    result = AccessService(db).settle(session_id, PaymentType.OVERTIME)
    await _broadcast_for_session(result)
    return result


@router.post("/sessions/{session_id}/charging/start")
async def start_charging(session_id: int, db: Session = Depends(get_db)):
    return AccessService(db).start_charging(session_id)


@router.post("/sessions/{session_id}/charging/stop")
async def stop_charging(
    session_id: int, payload: ChargeStopIn, db: Session = Depends(get_db)
):
    return AccessService(db).stop_charging(session_id, payload)
