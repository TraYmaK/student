from __future__ import annotations

from typing import List, Optional

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.db_types import UTCDateTime
from app.core.time import utcnow
from app.models.enums import (
    GateDirection,
    GateStatus,
    PricingStrategy,
    SpotStatus,
    SpotType,
    enum_type,
)


class ParkingLot(Base):
    __tablename__ = "parking_lots"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(sa.String(255))
    address: Mapped[str] = mapped_column(sa.String(255), index=True)
    description: Mapped[Optional[str]] = mapped_column(sa.Text, nullable=True)
    floors: Mapped[int] = mapped_column(sa.Integer, default=1)
    latitude: Mapped[Optional[float]] = mapped_column(sa.Float, nullable=True)
    longitude: Mapped[Optional[float]] = mapped_column(sa.Float, nullable=True)
    is_active: Mapped[bool] = mapped_column(sa.Boolean, default=True)
    pricing_strategy: Mapped[PricingStrategy] = mapped_column(
        enum_type(PricingStrategy), default=PricingStrategy.BASE
    )
    created_at: Mapped[object] = mapped_column(UTCDateTime, default=utcnow)

    zones: Mapped[List["ParkingZone"]] = relationship(
        back_populates="lot", cascade="all, delete-orphan"
    )
    tariff: Mapped[Optional["Tariff"]] = relationship(
        back_populates="lot", cascade="all, delete-orphan", uselist=False
    )
    gates: Mapped[List["Gate"]] = relationship(
        back_populates="lot", cascade="all, delete-orphan"
    )


class ParkingZone(Base):
    __tablename__ = "parking_zones"

    id: Mapped[int] = mapped_column(primary_key=True)
    lot_id: Mapped[int] = mapped_column(sa.ForeignKey("parking_lots.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(sa.String(128))
    floor: Mapped[int] = mapped_column(sa.Integer, default=1)
    description: Mapped[Optional[str]] = mapped_column(sa.String(255), nullable=True)

    lot: Mapped[ParkingLot] = relationship(back_populates="zones")
    spots: Mapped[List["ParkingSpot"]] = relationship(
        back_populates="zone", cascade="all, delete-orphan"
    )


class ParkingSpot(Base):
    __tablename__ = "parking_spots"
    __table_args__ = (sa.UniqueConstraint("zone_id", "code", name="uq_spot_zone_code"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    zone_id: Mapped[int] = mapped_column(
        sa.ForeignKey("parking_zones.id", ondelete="CASCADE"), index=True
    )
    code: Mapped[str] = mapped_column(sa.String(32))
    spot_type: Mapped[SpotType] = mapped_column(enum_type(SpotType), default=SpotType.STANDARD)
    physical_status: Mapped[SpotStatus] = mapped_column(
        enum_type(SpotStatus), default=SpotStatus.FREE, index=True
    )
    price_multiplier: Mapped[float] = mapped_column(sa.Float, default=1.0)
    has_charger: Mapped[bool] = mapped_column(sa.Boolean, default=False)
    charger_power_kw: Mapped[Optional[float]] = mapped_column(sa.Float, nullable=True)
    sensor_online: Mapped[bool] = mapped_column(sa.Boolean, default=True)
    row: Mapped[int] = mapped_column(sa.Integer, default=0)
    col: Mapped[int] = mapped_column(sa.Integer, default=0)

    zone: Mapped[ParkingZone] = relationship(back_populates="spots")


class Gate(Base):
    __tablename__ = "gates"

    id: Mapped[int] = mapped_column(primary_key=True)
    lot_id: Mapped[int] = mapped_column(sa.ForeignKey("parking_lots.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(sa.String(128))
    direction: Mapped[GateDirection] = mapped_column(enum_type(GateDirection))
    status: Mapped[GateStatus] = mapped_column(enum_type(GateStatus), default=GateStatus.CLOSED)
    is_online: Mapped[bool] = mapped_column(sa.Boolean, default=True)
    last_plate: Mapped[Optional[str]] = mapped_column(sa.String(16), nullable=True)
    last_action_at: Mapped[Optional[object]] = mapped_column(UTCDateTime, nullable=True)

    lot: Mapped[ParkingLot] = relationship(back_populates="gates")


class Tariff(Base):
    __tablename__ = "tariffs"

    id: Mapped[int] = mapped_column(primary_key=True)
    lot_id: Mapped[int] = mapped_column(
        sa.ForeignKey("parking_lots.id", ondelete="CASCADE"), unique=True, index=True
    )
    name: Mapped[str] = mapped_column(sa.String(128), default="Базовый тариф")
    base_hourly_rate: Mapped[float] = mapped_column(sa.Float, default=3.0)
    overtime_hourly_rate: Mapped[float] = mapped_column(sa.Float, default=6.0)
    min_billing_minutes: Mapped[int] = mapped_column(sa.Integer, default=30)
    max_daily_rate: Mapped[Optional[float]] = mapped_column(sa.Float, nullable=True)
    ev_kwh_rate: Mapped[float] = mapped_column(sa.Float, default=0.45)
    currency: Mapped[str] = mapped_column(sa.String(8), default="BYN")
    dynamic_occupancy_threshold: Mapped[float] = mapped_column(sa.Float, default=0.8)
    dynamic_occupancy_multiplier: Mapped[float] = mapped_column(sa.Float, default=1.5)
    dynamic_peak_multiplier: Mapped[float] = mapped_column(sa.Float, default=1.2)
    dynamic_weather_multiplier: Mapped[float] = mapped_column(sa.Float, default=1.1)

    lot: Mapped[ParkingLot] = relationship(back_populates="tariff")
