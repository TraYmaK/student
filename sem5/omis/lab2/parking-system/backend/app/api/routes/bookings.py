from typing import List

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.ws import manager
from app.core.database import get_db
from app.core.injector import AppInjector
from app.models import User
from app.schemas.booking import (
    BookingCreate,
    BookingOut,
    ExtendIn,
    PaymentIn,
)

router = APIRouter(prefix="/bookings", tags=["bookings"])


@router.post("", response_model=BookingOut, status_code=status.HTTP_201_CREATED)
async def create_booking(
    payload: BookingCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    booking = AppInjector(db).configure().get_booking_controller().create(user, payload)
    await manager.broadcast(
        booking.lot_id,
        {"type": "booking_created", "spot_id": booking.spot_id, "status": booking.status.value},
    )
    return booking


@router.get("/my", response_model=List[BookingOut])
def my_bookings(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return AppInjector(db).configure().get_booking_controller().list_for_user(user)


@router.get("/{booking_id}", response_model=BookingOut)
def get_booking(
    booking_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return AppInjector(db).configure().get_booking_controller().get(user, booking_id)


@router.post("/{booking_id}/pay", response_model=BookingOut)
async def pay_booking(
    booking_id: int,
    payload: PaymentIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    booking = AppInjector(db).configure().get_booking_controller().pay(user, booking_id, payload)
    await manager.broadcast(
        booking.lot_id,
        {"type": "booking_paid", "spot_id": booking.spot_id, "status": booking.status.value},
    )
    return booking


@router.post("/{booking_id}/cancel", response_model=BookingOut)
async def cancel_booking(
    booking_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    booking = AppInjector(db).configure().get_booking_controller().cancel(user, booking_id)
    await manager.broadcast(
        booking.lot_id,
        {"type": "booking_cancelled", "spot_id": booking.spot_id, "status": booking.status.value},
    )
    return booking


@router.post("/{booking_id}/extend", response_model=BookingOut)
async def extend_booking(
    booking_id: int,
    payload: ExtendIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    booking = AppInjector(db).configure().get_booking_controller().extend(user, booking_id, payload)
    await manager.broadcast(
        booking.lot_id,
        {"type": "booking_extended", "spot_id": booking.spot_id, "status": booking.status.value},
    )
    return booking
