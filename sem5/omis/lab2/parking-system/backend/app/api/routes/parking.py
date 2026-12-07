from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.injector import AppInjector
from app.core.database import get_db
from app.schemas.operator import GateOut
from app.schemas.parking import LotMapOut, LotOut, SpotQuoteOut

router = APIRouter(prefix="/parking", tags=["parking"])


@router.get("/lots", response_model=List[LotOut])
def list_lots(
    address: Optional[str] = None,
    start_time: Optional[datetime] = None,
    end_time: Optional[datetime] = None,
    latitude: Optional[float] = None,
    longitude: Optional[float] = None,
    vehicle_type: Optional[str] = None,
    db: Session = Depends(get_db),
):
    return AppInjector(db).configure().get_spot_service().list_lots(
        address=address,
        start_time=start_time,
        end_time=end_time,
        latitude=latitude,
        longitude=longitude,
        vehicle_type=vehicle_type,
    )


@router.get("/lots/{lot_id}/map", response_model=LotMapOut)
def lot_map(
    lot_id: int,
    start_time: Optional[datetime] = None,
    end_time: Optional[datetime] = None,
    db: Session = Depends(get_db),
):
    return AppInjector(db).configure().get_spot_service().get_lot_map(lot_id, start_time=start_time, end_time=end_time)


@router.get("/lots/{lot_id}/gates", response_model=List[GateOut])
def lot_gates(lot_id: int, db: Session = Depends(get_db)):
    return AppInjector(db).configure().get_spot_service().list_gates(lot_id)


@router.get("/spots/{spot_id}/quote", response_model=SpotQuoteOut)
def spot_quote(
    spot_id: int,
    start_time: datetime,
    end_time: datetime,
    weather: Optional[str] = None,
    db: Session = Depends(get_db),
):
    return AppInjector(db).configure().get_spot_service().quote(
        spot_id, start_time=start_time, end_time=end_time, weather=weather
    )
