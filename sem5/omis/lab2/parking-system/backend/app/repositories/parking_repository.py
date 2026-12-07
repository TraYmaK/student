from datetime import datetime
from typing import List, Optional

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.models import (
    Booking,
    Gate,
    ParkingLot,
    ParkingSession,
    ParkingSpot,
    ParkingZone,
    Tariff,
)
from app.models.enums import BookingStatus, SessionStatus, SpotStatus


class ParkingRepository:
    def __init__(self, db: Session):
        self.db = db

    # ---------------------------------------------------------------- lots
    def list_lots(self, address: Optional[str] = None) -> List[ParkingLot]:
        stmt = (
            select(ParkingLot)
            .options(
                selectinload(ParkingLot.tariff),
                selectinload(ParkingLot.zones).selectinload(ParkingZone.spots),
            )
            .where(ParkingLot.is_active.is_(True))
            .order_by(ParkingLot.name)
        )
        if address:
            stmt = stmt.where(ParkingLot.address.ilike(f"%{address.strip()}%"))
        return list(self.db.scalars(stmt))

    def get_lot(self, lot_id: int) -> Optional[ParkingLot]:
        return self.db.scalar(
            select(ParkingLot)
            .options(
                selectinload(ParkingLot.tariff),
                selectinload(ParkingLot.zones).selectinload(ParkingZone.spots),
                selectinload(ParkingLot.gates),
            )
            .where(ParkingLot.id == lot_id)
        )

    def get_spot(self, spot_id: int) -> Optional[ParkingSpot]:
        return self.db.scalar(
            select(ParkingSpot)
            .options(
                selectinload(ParkingSpot.zone).selectinload(ParkingZone.lot).selectinload(ParkingLot.tariff)
            )
            .where(ParkingSpot.id == spot_id)
        )

    def get_zone(self, zone_id: int) -> Optional[ParkingZone]:
        return self.db.scalar(
            select(ParkingZone)
            .options(selectinload(ParkingZone.spots))
            .where(ParkingZone.id == zone_id)
        )

    def get_gate(self, gate_id: int) -> Optional[Gate]:
        return self.db.get(Gate, gate_id)

    def gates_for_lot(self, lot_id: int) -> List[Gate]:
        return list(
            self.db.scalars(select(Gate).where(Gate.lot_id == lot_id).order_by(Gate.id))
        )

    def save(self, entity):
        self.db.add(entity)
        self.db.commit()
        self.db.refresh(entity)
        return entity

    def delete(self, entity) -> None:
        self.db.delete(entity)
        self.db.commit()

    # ------------------------------------------------------------ occupancy
    def overlapping_booking(
        self,
        spot_id: int,
        start_time: datetime,
        end_time: datetime,
        now: datetime,
        exclude_booking_id: Optional[int] = None,
    ) -> Optional[Booking]:
        stmt = select(Booking).where(
            Booking.spot_id == spot_id,
            Booking.status.in_(
                [BookingStatus.PENDING_PAYMENT, BookingStatus.CONFIRMED, BookingStatus.ACTIVE]
            ),
            Booking.start_time < end_time,
            Booking.end_time > start_time,
            or_(
                Booking.status != BookingStatus.PENDING_PAYMENT,
                Booking.hold_expires_at > now,
            ),
        )
        if exclude_booking_id:
            stmt = stmt.where(Booking.id != exclude_booking_id)
        return self.db.scalar(stmt)

    def open_session_for_spot(self, spot_id: int) -> Optional[ParkingSession]:
        return self.db.scalar(
            select(ParkingSession).where(
                ParkingSession.spot_id == spot_id,
                ParkingSession.status == SessionStatus.OPEN,
            )
        )

    def open_session_by_plate(self, plate: str) -> Optional[ParkingSession]:
        normalized = plate.strip().upper().replace(" ", "")
        return self.db.scalar(
            select(ParkingSession)
            .where(
                ParkingSession.status == SessionStatus.OPEN,
                ParkingSession.plate_snapshot == normalized,
            )
            .order_by(ParkingSession.entry_time.desc())
        )

    def spot_statuses(self, lot_id: int, now: datetime) -> dict:
        """Return {spot_id: 'free'|'occupied'|'reserved'|'maintenance'}."""
        return self.spot_statuses_for_interval(lot_id, now, now, now)

    def spot_statuses_for_interval(
        self, lot_id: int, start_time: datetime, end_time: datetime, now: datetime
    ) -> dict:
        spots = list(
            self.db.scalars(
                select(ParkingSpot)
                .join(ParkingZone)
                .where(ParkingZone.lot_id == lot_id)
            )
        )
        occupied = set()
        if start_time <= now <= end_time:
            occupied = set(
                self.db.scalars(
                    select(ParkingSession.spot_id)
                    .join(ParkingSpot, ParkingSession.spot_id == ParkingSpot.id)
                    .join(ParkingZone, ParkingSpot.zone_id == ParkingZone.id)
                    .where(
                        ParkingZone.lot_id == lot_id,
                        ParkingSession.status == SessionStatus.OPEN,
                    )
                )
            )
        reserved = set(
            self.db.scalars(
                select(Booking.spot_id)
                .join(ParkingSpot, Booking.spot_id == ParkingSpot.id)
                .join(ParkingZone, ParkingSpot.zone_id == ParkingZone.id)
                .where(
                    ParkingZone.lot_id == lot_id,
                    Booking.status.in_([BookingStatus.CONFIRMED, BookingStatus.ACTIVE]),
                    Booking.start_time < end_time,
                    Booking.end_time > start_time,
                )
            )
        )
        pending = set(
            self.db.scalars(
                select(Booking.spot_id)
                .join(ParkingSpot, Booking.spot_id == ParkingSpot.id)
                .join(ParkingZone, ParkingSpot.zone_id == ParkingZone.id)
                .where(
                    ParkingZone.lot_id == lot_id,
                    Booking.status == BookingStatus.PENDING_PAYMENT,
                    Booking.hold_expires_at > now,
                    Booking.start_time < end_time,
                    Booking.end_time > start_time,
                )
            )
        )
        result = {}
        for spot in spots:
            if spot.physical_status == SpotStatus.MAINTENANCE or not spot.sensor_online:
                result[spot.id] = SpotStatus.MAINTENANCE
            elif spot.id in occupied or spot.physical_status == SpotStatus.OCCUPIED:
                result[spot.id] = SpotStatus.OCCUPIED
            elif spot.id in reserved or spot.id in pending:
                result[spot.id] = SpotStatus.RESERVED
            else:
                result[spot.id] = SpotStatus.FREE
        return result

    def occupancy_for_interval(
        self, lot_id: int, start_time: datetime, end_time: datetime, now: datetime
    ) -> float:
        statuses = self.spot_statuses_for_interval(lot_id, start_time, end_time, now)
        if not statuses:
            return 0.0
        busy = sum(1 for status in statuses.values() if status != SpotStatus.FREE)
        return round(busy / len(statuses), 4)

    def occupancy(self, lot_id: int, now: datetime) -> float:
        statuses = self.spot_statuses(lot_id, now)
        if not statuses:
            return 0.0
        busy = sum(1 for status in statuses.values() if status != SpotStatus.FREE)
        return round(busy / len(statuses), 4)

    def counts_for_lot(self, lot_id: int, now: datetime) -> dict:
        statuses = self.spot_statuses(lot_id, now)
        counts = {"total": len(statuses), "free": 0, "occupied": 0, "reserved": 0, "maintenance": 0}
        for status in statuses.values():
            counts[status.value] = counts.get(status.value, 0) + 1
        return counts

    def total_spots(self, lot_id: int) -> int:
        return int(
            self.db.scalar(
                select(func.count(ParkingSpot.id))
                .join(ParkingZone)
                .where(ParkingZone.lot_id == lot_id)
            )
            or 0
        )
