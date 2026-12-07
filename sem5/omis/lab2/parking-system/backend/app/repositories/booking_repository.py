from datetime import datetime, timedelta
from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models import Booking, ParkingLot, ParkingSession, ParkingSpot, ParkingZone, Vehicle
from app.models.enums import BookingStatus, SessionStatus


def _spot_chain():
    return (
        selectinload(Booking.spot)
        .selectinload(ParkingSpot.zone)
        .selectinload(ParkingZone.lot)
        .selectinload(ParkingLot.tariff)
    )


def _session_spot_chain():
    return (
        selectinload(ParkingSession.spot)
        .selectinload(ParkingSpot.zone)
        .selectinload(ParkingZone.lot)
        .selectinload(ParkingLot.tariff)
    )


class BookingRepository:
    def __init__(self, db: Session):
        self.db = db

    def get(self, booking_id: int) -> Optional[Booking]:
        return self.db.scalar(
            select(Booking)
            .options(
                _spot_chain(),
                selectinload(Booking.vehicle),
                selectinload(Booking.user),
                selectinload(Booking.session),
            )
            .where(Booking.id == booking_id)
        )

    def get_by_code(self, code: str) -> Optional[Booking]:
        return self.db.scalar(
            select(Booking)
            .options(_spot_chain(), selectinload(Booking.vehicle))
            .where(Booking.code == code)
        )

    def get_by_qr(self, qr_token: str) -> Optional[Booking]:
        return self.db.scalar(
            select(Booking)
            .options(_spot_chain(), selectinload(Booking.vehicle))
            .where(Booking.qr_token == qr_token)
        )

    def list_for_user(self, user_id: int) -> List[Booking]:
        return list(
            self.db.scalars(
                select(Booking)
                .options(_spot_chain(), selectinload(Booking.vehicle), selectinload(Booking.session))
                .where(Booking.user_id == user_id)
                .order_by(Booking.start_time.desc())
            )
        )

    def confirmed_for_plate(self, plate: str, now: datetime, grace_minutes: int = 30) -> Optional[Booking]:
        normalized = plate.strip().upper().replace(" ", "")
        grace = timedelta(minutes=grace_minutes)
        return self.db.scalar(
            select(Booking)
            .join(Vehicle, Booking.vehicle_id == Vehicle.id)
            .options(_spot_chain(), selectinload(Booking.vehicle))
            .where(
                Vehicle.plate == normalized,
                Booking.status == BookingStatus.CONFIRMED,
                Booking.start_time <= now + grace,
                Booking.end_time >= now - grace,
            )
            .order_by(Booking.start_time)
        )

    def confirmed_for_qr(self, qr_token: str, now: datetime, grace_minutes: int = 30) -> Optional[Booking]:
        grace = timedelta(minutes=grace_minutes)
        return self.db.scalar(
            select(Booking)
            .options(_spot_chain(), selectinload(Booking.vehicle))
            .where(
                Booking.qr_token == qr_token,
                Booking.status == BookingStatus.CONFIRMED,
                Booking.start_time <= now + grace,
                Booking.end_time >= now - grace,
            )
        )

    def all_between(self, start: datetime, end: datetime) -> List[Booking]:
        return list(
            self.db.scalars(
                select(Booking)
                .options(_spot_chain())
                .where(Booking.created_at >= start, Booking.created_at <= end)
            )
        )

    def expired_pending(self, now: datetime) -> List[Booking]:
        return list(
            self.db.scalars(
                select(Booking).where(
                    Booking.status == BookingStatus.PENDING_PAYMENT,
                    Booking.hold_expires_at < now,
                )
            )
        )

    def no_show_confirmed(self, now: datetime) -> List[Booking]:
        """Paid bookings whose interval ended and no session was opened."""
        return list(
            self.db.scalars(
                select(Booking).where(
                    Booking.status == BookingStatus.CONFIRMED,
                    Booking.end_time < now,
                )
            )
        )

    def sessions_for_lot(self, lot_id: int, status: Optional[SessionStatus] = None) -> List[ParkingSession]:
        from app.models import ParkingSpot, ParkingZone

        stmt = (
            select(ParkingSession)
            .join(ParkingSpot, ParkingSession.spot_id == ParkingSpot.id)
            .join(ParkingZone, ParkingSpot.zone_id == ParkingZone.id)
            .options(_session_spot_chain(), selectinload(ParkingSession.vehicle))
            .where(ParkingZone.lot_id == lot_id)
            .order_by(ParkingSession.entry_time.desc())
        )
        if status:
            stmt = stmt.where(ParkingSession.status == status)
        return list(self.db.scalars(stmt))

    def get_session(self, session_id: int) -> Optional[ParkingSession]:
        return self.db.scalar(
            select(ParkingSession)
            .options(_session_spot_chain(), selectinload(ParkingSession.vehicle))
            .where(ParkingSession.id == session_id)
        )

    def open_session_for_booking(self, booking_id: int) -> Optional[ParkingSession]:
        return self.db.scalar(
            select(ParkingSession).where(ParkingSession.booking_id == booking_id)
        )

    def count_open_corporate_sessions(self, contract_id: int) -> int:
        from sqlalchemy import func

        return int(
            self.db.scalar(
                select(func.count(ParkingSession.id)).where(
                    ParkingSession.corporate_contract_id == contract_id,
                    ParkingSession.status == SessionStatus.OPEN,
                )
            )
            or 0
        )

    def active_charging(self, session_id: int):
        from app.models import ChargingSession

        return self.db.scalar(
            select(ChargingSession).where(
                ChargingSession.parking_session_id == session_id,
                ChargingSession.status == "active",
            )
        )

    def save(self, entity):
        self.db.add(entity)
        self.db.commit()
        self.db.refresh(entity)
        return entity

    def flush(self, entity):
        self.db.add(entity)
        self.db.flush()
        return entity
