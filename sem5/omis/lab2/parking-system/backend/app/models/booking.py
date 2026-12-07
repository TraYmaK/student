from __future__ import annotations

from typing import List, Optional

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.db_types import UTCDateTime
from app.core.time import utcnow
from app.models.enums import (
    BookingStatus,
    PaymentStatus,
    SessionStatus,
    enum_type,
)


class Booking(Base):
    __tablename__ = "bookings"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(sa.String(24), unique=True, index=True)
    user_id: Mapped[int] = mapped_column(sa.ForeignKey("users.id"), index=True)
    vehicle_id: Mapped[int] = mapped_column(sa.ForeignKey("vehicles.id"), index=True)
    spot_id: Mapped[int] = mapped_column(sa.ForeignKey("parking_spots.id"), index=True)
    start_time: Mapped[object] = mapped_column(UTCDateTime, index=True)
    end_time: Mapped[object] = mapped_column(UTCDateTime, index=True)
    status: Mapped[BookingStatus] = mapped_column(
        enum_type(BookingStatus), default=BookingStatus.PENDING_PAYMENT, index=True
    )
    hold_expires_at: Mapped[Optional[object]] = mapped_column(UTCDateTime, nullable=True)
    base_amount: Mapped[float] = mapped_column(sa.Float, default=0.0)
    total_amount: Mapped[float] = mapped_column(sa.Float, default=0.0)
    paid_amount: Mapped[float] = mapped_column(sa.Float, default=0.0)
    qr_token: Mapped[Optional[str]] = mapped_column(sa.String(64), unique=True, nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(sa.String(255), nullable=True)
    created_at: Mapped[object] = mapped_column(UTCDateTime, default=utcnow)
    updated_at: Mapped[object] = mapped_column(UTCDateTime, default=utcnow, onupdate=utcnow)

    user: Mapped["User"] = relationship(back_populates="bookings")
    vehicle: Mapped["Vehicle"] = relationship()
    spot: Mapped["ParkingSpot"] = relationship()
    session: Mapped[Optional["ParkingSession"]] = relationship(
        back_populates="booking", uselist=False
    )
    payments: Mapped[List["Payment"]] = relationship(back_populates="booking")


class ParkingSession(Base):
    __tablename__ = "parking_sessions"

    id: Mapped[int] = mapped_column(primary_key=True)
    booking_id: Mapped[Optional[int]] = mapped_column(
        sa.ForeignKey("bookings.id"), unique=True, nullable=True, index=True
    )
    user_id: Mapped[Optional[int]] = mapped_column(sa.ForeignKey("users.id"), nullable=True, index=True)
    vehicle_id: Mapped[Optional[int]] = mapped_column(sa.ForeignKey("vehicles.id"), nullable=True)
    spot_id: Mapped[int] = mapped_column(sa.ForeignKey("parking_spots.id"), index=True)
    entry_time: Mapped[object] = mapped_column(UTCDateTime, default=utcnow)
    exit_time: Mapped[Optional[object]] = mapped_column(UTCDateTime, nullable=True)
    status: Mapped[SessionStatus] = mapped_column(
        enum_type(SessionStatus), default=SessionStatus.OPEN, index=True
    )
    amount: Mapped[float] = mapped_column(sa.Float, default=0.0)
    overtime_amount: Mapped[float] = mapped_column(sa.Float, default=0.0)
    charging_kwh: Mapped[float] = mapped_column(sa.Float, default=0.0)
    charging_amount: Mapped[float] = mapped_column(sa.Float, default=0.0)
    payment_status: Mapped[PaymentStatus] = mapped_column(
        enum_type(PaymentStatus), default=PaymentStatus.PENDING
    )
    corporate_contract_id: Mapped[Optional[int]] = mapped_column(
        sa.ForeignKey("corporate_contracts.id"), nullable=True, index=True
    )
    plate_snapshot: Mapped[Optional[str]] = mapped_column(sa.String(16), nullable=True)
    entry_gate_id: Mapped[Optional[int]] = mapped_column(sa.ForeignKey("gates.id"), nullable=True)
    exit_gate_id: Mapped[Optional[int]] = mapped_column(sa.ForeignKey("gates.id"), nullable=True)
    created_at: Mapped[object] = mapped_column(UTCDateTime, default=utcnow)

    booking: Mapped[Optional[Booking]] = relationship(back_populates="session")
    spot: Mapped["ParkingSpot"] = relationship()
    vehicle: Mapped[Optional["Vehicle"]] = relationship()
    payments: Mapped[List["Payment"]] = relationship(back_populates="session")
    charging_sessions: Mapped[List["ChargingSession"]] = relationship(
        back_populates="parking_session", cascade="all, delete-orphan"
    )
