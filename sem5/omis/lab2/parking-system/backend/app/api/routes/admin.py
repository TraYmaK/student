from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.core.database import get_db
from app.models import Booking, Payment
from app.models.enums import BookingStatus, ContractStatus, PaymentStatus, PaymentType, SpotStatus
from app.schemas.admin import (
    AnalyticsOut,
    CorporateContractIn,
    CorporateContractOut,
    CreateStaffIn,
    PaymentOut,
    UserAdminOut,
)
from app.schemas.auth import UserOut
from app.schemas.operator import GateOut
from app.schemas.parking import (
    LotCreate,
    LotOut,
    SpotCreate,
    SpotOut,
    TariffOut,
    TariffUpdate,
    ZoneCreate,
    ZoneOut,
)
from app.services.analytics_service import AnalyticsService, CorporateService
from app.services.auth_service import AuthService
from app.services.errors import ServiceError
from app.services.parking_service import ParkingService
from app.services.payment_service import PaymentService
from app.services.serializers import serialize_spot

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/analytics", response_model=AnalyticsOut)
def analytics(
    start_time: Optional[datetime] = None,
    end_time: Optional[datetime] = None,
    user=Depends(require_admin),
    db: Session = Depends(get_db),
):
    return AnalyticsService(db).analytics(start_time=start_time, end_time=end_time)


@router.get("/transactions", response_model=List[PaymentOut])
def transactions(
    limit: int = 100, user=Depends(require_admin), db: Session = Depends(get_db)
):
    return AnalyticsService(db).transactions(limit)


@router.post("/transactions/{payment_id}/refund", response_model=PaymentOut)
def refund_disputed_transaction(
    payment_id: int,
    user=Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Resolve a disputed successful charge by recording a linked refund."""
    payment = db.get(Payment, payment_id)
    if not payment:
        raise ServiceError("Транзакция не найдена", 404, "payment_not_found")
    if payment.payment_type != PaymentType.CHARGE or payment.amount <= 0:
        raise ServiceError("Возврат доступен только для успешного списания", 409, "refund_not_allowed")
    if payment.status == PaymentStatus.REFUNDED:
        raise ServiceError("По этой транзакции уже выполнен возврат", 409, "already_refunded")

    refund = PaymentService(db).issue_refund(
        booking_id=payment.booking_id,
        user_id=payment.user_id,
        amount=payment.amount,
        session_id=payment.session_id,
        description=f"Возврат по спорной транзакции #{payment.id}",
    )
    payment.status = PaymentStatus.REFUNDED
    db.add(payment)
    if payment.booking_id:
        booking = db.get(Booking, payment.booking_id)
        if booking and booking.status in (
            BookingStatus.PENDING_PAYMENT,
            BookingStatus.CONFIRMED,
        ):
            booking.status = BookingStatus.CANCELLED
            booking.paid_amount = max(0.0, booking.paid_amount - payment.amount)
            db.add(booking)
    db.commit()
    db.refresh(refund)
    return refund


@router.get("/users", response_model=List[UserAdminOut])
def users(user=Depends(require_admin), db: Session = Depends(get_db)):
    return AuthService(db).list_users()


@router.post("/users", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_staff(
    payload: CreateStaffIn, user=Depends(require_admin), db: Session = Depends(get_db)
):
    created = AuthService(db).create_staff(payload)
    return UserOut.model_validate(created)


@router.patch("/users/{user_id}/active", response_model=UserOut)
def set_user_active(
    user_id: int,
    is_active: bool,
    user=Depends(require_admin),
    db: Session = Depends(get_db),
):
    return UserOut.model_validate(AuthService(db).set_active(user_id, is_active))


@router.post("/lots", response_model=LotOut, status_code=status.HTTP_201_CREATED)
def create_lot(
    payload: LotCreate, user=Depends(require_admin), db: Session = Depends(get_db)
):
    service = ParkingService(db)
    lot = service.create_lot(payload)
    return service.lot_out(lot.id)


@router.post("/lots/{lot_id}/zones", response_model=ZoneOut, status_code=status.HTTP_201_CREATED)
def create_zone(
    lot_id: int,
    payload: ZoneCreate,
    user=Depends(require_admin),
    db: Session = Depends(get_db),
):
    zone = ParkingService(db).create_zone(lot_id, payload)
    return ZoneOut(id=zone.id, name=zone.name, floor=zone.floor, description=zone.description, spots=[])


@router.post("/zones/{zone_id}/spots", response_model=SpotOut, status_code=status.HTTP_201_CREATED)
def create_spot(
    zone_id: int,
    payload: SpotCreate,
    user=Depends(require_admin),
    db: Session = Depends(get_db),
):
    spot = ParkingService(db).create_spot(zone_id, payload)
    return serialize_spot(spot, SpotStatus.FREE)


@router.put("/tariffs/{tariff_id}", response_model=TariffOut)
def update_tariff(
    tariff_id: int,
    payload: TariffUpdate,
    user=Depends(require_admin),
    db: Session = Depends(get_db),
):
    return ParkingService(db).update_tariff(tariff_id, payload)


@router.get("/contracts", response_model=List[CorporateContractOut])
def contracts(user=Depends(require_admin), db: Session = Depends(get_db)):
    return CorporateService(db).list()


@router.post("/contracts", response_model=CorporateContractOut, status_code=status.HTTP_201_CREATED)
def create_contract(
    payload: CorporateContractIn,
    user=Depends(require_admin),
    db: Session = Depends(get_db),
):
    return CorporateService(db).create(payload)


@router.patch("/contracts/{contract_id}/status", response_model=CorporateContractOut)
def set_contract_status(
    contract_id: int,
    status_value: ContractStatus,
    user=Depends(require_admin),
    db: Session = Depends(get_db),
):
    return CorporateService(db).set_status(contract_id, status_value)
