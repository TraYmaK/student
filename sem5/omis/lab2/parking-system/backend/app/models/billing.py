from __future__ import annotations

from typing import Optional

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.db_types import UTCDateTime
from app.core.time import utcnow
from app.models.enums import (
    ContractStatus,
    PaymentStatus,
    PaymentType,
    ViolationStatus,
    enum_type,
)


class Payment(Base):
    __tablename__ = "payments"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[Optional[int]] = mapped_column(sa.ForeignKey("users.id"), nullable=True, index=True)
    booking_id: Mapped[Optional[int]] = mapped_column(sa.ForeignKey("bookings.id"), nullable=True, index=True)
    session_id: Mapped[Optional[int]] = mapped_column(
        sa.ForeignKey("parking_sessions.id"), nullable=True, index=True
    )
    amount: Mapped[float] = mapped_column(sa.Float)
    payment_type: Mapped[PaymentType] = mapped_column(enum_type(PaymentType))
    status: Mapped[PaymentStatus] = mapped_column(
        enum_type(PaymentStatus), default=PaymentStatus.SUCCEEDED
    )
    provider_ref: Mapped[Optional[str]] = mapped_column(sa.String(64), nullable=True)
    description: Mapped[Optional[str]] = mapped_column(sa.String(255), nullable=True)
    created_at: Mapped[object] = mapped_column(UTCDateTime, default=utcnow, index=True)

    booking: Mapped[Optional["Booking"]] = relationship(back_populates="payments")
    session: Mapped[Optional["ParkingSession"]] = relationship(back_populates="payments")


class Violation(Base):
    __tablename__ = "violations"

    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[Optional[int]] = mapped_column(
        sa.ForeignKey("parking_sessions.id"), nullable=True
    )
    spot_id: Mapped[Optional[int]] = mapped_column(sa.ForeignKey("parking_spots.id"), nullable=True)
    plate: Mapped[Optional[str]] = mapped_column(sa.String(16), nullable=True)
    violation_type: Mapped[str] = mapped_column(sa.String(64))
    description: Mapped[Optional[str]] = mapped_column(sa.Text, nullable=True)
    fine_amount: Mapped[float] = mapped_column(sa.Float, default=0.0)
    status: Mapped[ViolationStatus] = mapped_column(
        enum_type(ViolationStatus), default=ViolationStatus.OPEN
    )
    created_by: Mapped[Optional[int]] = mapped_column(sa.ForeignKey("users.id"), nullable=True)
    created_at: Mapped[object] = mapped_column(UTCDateTime, default=utcnow)

    spot: Mapped[Optional["ParkingSpot"]] = relationship()


class CorporateContract(Base):
    __tablename__ = "corporate_contracts"

    id: Mapped[int] = mapped_column(primary_key=True)
    organization: Mapped[str] = mapped_column(sa.String(255), index=True)
    contact_email: Mapped[Optional[str]] = mapped_column(sa.String(255), nullable=True)
    quota: Mapped[int] = mapped_column(sa.Integer, default=10)
    allowed_plates: Mapped[str] = mapped_column(sa.Text, default="[]")
    valid_from: Mapped[object] = mapped_column(UTCDateTime, default=utcnow)
    valid_to: Mapped[object] = mapped_column(UTCDateTime)
    monthly_fee: Mapped[float] = mapped_column(sa.Float, default=0.0)
    status: Mapped[ContractStatus] = mapped_column(
        enum_type(ContractStatus), default=ContractStatus.ACTIVE
    )
    created_at: Mapped[object] = mapped_column(UTCDateTime, default=utcnow)


class ChargingSession(Base):
    __tablename__ = "charging_sessions"

    id: Mapped[int] = mapped_column(primary_key=True)
    parking_session_id: Mapped[int] = mapped_column(
        sa.ForeignKey("parking_sessions.id", ondelete="CASCADE"), index=True
    )
    spot_id: Mapped[int] = mapped_column(sa.ForeignKey("parking_spots.id"), index=True)
    started_at: Mapped[object] = mapped_column(UTCDateTime, default=utcnow)
    ended_at: Mapped[Optional[object]] = mapped_column(UTCDateTime, nullable=True)
    kwh: Mapped[float] = mapped_column(sa.Float, default=0.0)
    amount: Mapped[float] = mapped_column(sa.Float, default=0.0)
    status: Mapped[str] = mapped_column(sa.String(16), default="active")

    parking_session: Mapped[ParkingSession] = relationship(back_populates="charging_sessions")
    spot: Mapped["ParkingSpot"] = relationship()
