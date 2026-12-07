from datetime import datetime
from typing import Optional

from pydantic import Field

from app.models.enums import BookingStatus, PaymentStatus, SessionStatus
from app.schemas.common import ORMModel


class BookingCreate(ORMModel):
    spot_id: int
    vehicle_id: int
    start_time: datetime
    end_time: datetime


class ExtendIn(ORMModel):
    new_end_time: datetime


class PaymentIn(ORMModel):
    """Card data is accepted only to emulate acquiring and is never persisted."""

    card_number: str = Field(min_length=12, max_length=19)
    card_holder: str = Field(min_length=3, max_length=64)
    expiry: str = Field(min_length=4, max_length=7)
    cvv: str = Field(min_length=3, max_length=4)


class BookingOut(ORMModel):
    id: int
    code: str
    status: BookingStatus
    spot_id: int
    spot_code: str
    zone_name: str
    lot_id: int
    lot_name: str
    lot_address: str
    vehicle_id: int
    plate: str
    vehicle_label: str
    start_time: datetime
    end_time: datetime
    hold_expires_at: Optional[datetime] = None
    base_amount: float
    total_amount: float
    paid_amount: float
    qr_token: Optional[str] = None
    currency: str = "BYN"
    session_id: Optional[int] = None
    created_at: datetime


class SessionOut(ORMModel):
    id: int
    booking_id: Optional[int] = None
    booking_code: Optional[str] = None
    spot_id: int
    spot_code: str
    lot_id: int
    lot_name: str
    plate: Optional[str] = None
    entry_time: datetime
    exit_time: Optional[datetime] = None
    status: SessionStatus
    amount: float
    overtime_amount: float
    charging_kwh: float
    charging_amount: float
    payment_status: PaymentStatus
    currency: str = "BYN"


class AccessRequest(ORMModel):
    plate: Optional[str] = None
    qr_token: Optional[str] = None
    gate_id: Optional[int] = None


class AccessResult(ORMModel):
    allowed: bool
    reason: str
    barrier: str = "closed"
    amount_due: float = 0.0
    access_type: Optional[str] = None
    plate: Optional[str] = None
    session: Optional[SessionOut] = None
    booking: Optional[BookingOut] = None
    message: str = ""


class ChargeStartIn(ORMModel):
    pass


class ChargeStopIn(ORMModel):
    kwh: float = Field(gt=0, le=500)
