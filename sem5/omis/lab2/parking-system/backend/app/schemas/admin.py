from datetime import datetime
from typing import List, Optional

from pydantic import EmailStr, Field

from app.models.enums import ContractStatus, PaymentStatus, PaymentType, Role
from app.schemas.auth import UserOut
from app.schemas.common import ORMModel


class CreateStaffIn(ORMModel):
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)
    full_name: str
    phone: Optional[str] = None
    role: Role = Role.OPERATOR


class PaymentOut(ORMModel):
    id: int
    user_id: Optional[int] = None
    booking_id: Optional[int] = None
    session_id: Optional[int] = None
    amount: float
    payment_type: PaymentType
    status: PaymentStatus
    provider_ref: Optional[str] = None
    description: Optional[str] = None
    created_at: datetime


class CorporateContractIn(ORMModel):
    organization: str
    contact_email: Optional[EmailStr] = None
    quota: int = Field(default=10, ge=1)
    allowed_plates: List[str] = []
    valid_to: datetime
    monthly_fee: float = 0.0


class CorporateContractOut(ORMModel):
    id: int
    organization: str
    contact_email: Optional[str] = None
    quota: int
    allowed_plates: List[str]
    valid_from: datetime
    valid_to: datetime
    monthly_fee: float
    status: ContractStatus


class DailyRevenue(ORMModel):
    date: str
    revenue: float
    bookings: int


class LotAnalytics(ORMModel):
    lot_id: int
    lot_name: str
    revenue: float
    bookings: int
    occupancy: float


class AnalyticsOut(ORMModel):
    from_time: datetime
    to_time: datetime
    total_revenue: float
    total_bookings: int
    active_sessions: int
    average_occupancy: float
    daily: List[DailyRevenue]
    by_lot: List[LotAnalytics]
    currency: str = "BYN"


class UserAdminOut(UserOut):
    vehicles_count: int = 0
    bookings_count: int = 0
