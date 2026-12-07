from __future__ import annotations

from typing import List, Optional

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.db_types import UTCDateTime
from app.core.time import utcnow
from app.models.enums import Role, VehicleType, enum_type


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(sa.String(255), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(sa.String(255))
    phone: Mapped[Optional[str]] = mapped_column(sa.String(32), nullable=True)
    password_hash: Mapped[str] = mapped_column(sa.String(255))
    role: Mapped[Role] = mapped_column(enum_type(Role), default=Role.DRIVER, index=True)
    is_active: Mapped[bool] = mapped_column(sa.Boolean, default=True)
    created_at: Mapped[object] = mapped_column(UTCDateTime, default=utcnow)

    vehicles: Mapped[List["Vehicle"]] = relationship(
        back_populates="owner", cascade="all, delete-orphan"
    )
    bookings: Mapped[List["Booking"]] = relationship(back_populates="user")


class Vehicle(Base):
    __tablename__ = "vehicles"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(sa.ForeignKey("users.id", ondelete="CASCADE"), index=True)
    plate: Mapped[str] = mapped_column(sa.String(16), unique=True, index=True)
    brand: Mapped[str] = mapped_column(sa.String(64))
    model: Mapped[Optional[str]] = mapped_column(sa.String(64), nullable=True)
    vehicle_type: Mapped[VehicleType] = mapped_column(
        enum_type(VehicleType), default=VehicleType.CAR
    )
    is_default: Mapped[bool] = mapped_column(sa.Boolean, default=False)
    created_at: Mapped[object] = mapped_column(UTCDateTime, default=utcnow)

    owner: Mapped[User] = relationship(back_populates="vehicles")
