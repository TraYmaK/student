from datetime import timedelta
from math import ceil
from typing import Optional

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.time import utcnow
from app.models import ChargingSession, CorporateContract, ParkingSession, ParkingSpot
from app.models.enums import (
    BookingStatus,
    GateDirection,
    GateStatus,
    PaymentStatus,
    PaymentType,
    SessionStatus,
    SpotStatus,
)
from app.repositories.booking_repository import BookingRepository
from app.repositories.parking_repository import ParkingRepository
from app.schemas.booking import AccessRequest, AccessResult, ChargeStopIn
from app.services.errors import ServiceError
from app.services.analytics_service import CorporateSubscriptionService
from app.services.payment_service import PaymentService
from app.services.serializers import serialize_booking, serialize_session
from app.services.tariff_service import TariffService


def _normalize(plate: Optional[str]) -> Optional[str]:
    if not plate:
        return None
    return plate.strip().upper().replace(" ", "")


class AccessService:
    def __init__(self, db: Session):
        self.db = db
        self.bookings = BookingRepository(db)
        self.parking = ParkingRepository(db)
        self.payments = PaymentService(db)
        self.tariffs = TariffService()
        self.corporate = CorporateSubscriptionService(db)

    # ------------------------------------------------------------------ gates
    def _resolve_gate(self, lot_id: int, direction: GateDirection, gate_id: Optional[int]):
        if gate_id:
            gate = self.parking.get_gate(gate_id)
            if gate:
                return gate
        gates = self.parking.gates_for_lot(lot_id)
        for gate in gates:
            if gate.direction == direction:
                return gate
        return gates[0] if gates else None

    def _open_gate(self, gate, plate: Optional[str], now) -> None:
        if not gate:
            return
        gate.status = GateStatus.OPEN
        gate.last_plate = plate
        gate.last_action_at = now
        self.parking.save(gate)

    def _close_gate(self, gate, now) -> None:
        if not gate:
            return
        gate.status = GateStatus.CLOSED
        gate.last_action_at = now
        self.parking.save(gate)

    # ------------------------------------------------------------------ entry
    def entry(self, payload: AccessRequest) -> AccessResult:
        now = utcnow()
        plate = _normalize(payload.plate)
        booking = None

        if payload.qr_token:
            booking = self.bookings.confirmed_for_qr(
                payload.qr_token, now, settings.entry_grace_minutes
            )
            if not booking:
                known = self.bookings.get_by_qr(payload.qr_token)
                if known:
                    return AccessResult(
                        allowed=False,
                        reason="booking_not_active",
                        message=f"Бронь {known.code} не активна для въезда (статус: {known.status.value}).",
                        plate=plate,
                    )
        elif plate:
            booking = self.bookings.confirmed_for_plate(
                plate, now, settings.entry_grace_minutes
            )

        if booking:
            if booking.status == BookingStatus.ACTIVE:
                return AccessResult(
                    allowed=False,
                    reason="already_inside",
                    message="По этой брони уже открыта активная парковочная сессия.",
                    booking=serialize_booking(booking),
                )
            lot_id = booking.spot.zone.lot_id
            gate = self._resolve_gate(lot_id, GateDirection.ENTRY, payload.gate_id)
            session = ParkingSession(
                booking_id=booking.id,
                user_id=booking.user_id,
                vehicle_id=booking.vehicle_id,
                spot_id=booking.spot_id,
                entry_time=now,
                status=SessionStatus.OPEN,
                amount=booking.total_amount,
                payment_status=PaymentStatus.SUCCEEDED,
                plate_snapshot=plate or booking.vehicle.plate,
                entry_gate_id=gate.id if gate else None,
            )
            self.db.add(session)
            booking.status = BookingStatus.ACTIVE
            spot = self.parking.get_spot(booking.spot_id)
            spot.physical_status = SpotStatus.OCCUPIED
            self.db.commit()
            self._open_gate(gate, session.plate_snapshot, now)
            session = self.bookings.get_session(session.id)
            return AccessResult(
                allowed=True,
                reason="booking_confirmed",
                barrier="open",
                access_type="booking",
                plate=session.plate_snapshot,
                session=serialize_session(session),
                booking=serialize_booking(self.bookings.get(booking.id)),
                message="Бронь подтверждена. Шлагбаум открыт, сессия активна.",
            )

        # Corporate subscriptions: entry without a pre-booked slot.
        if plate:
            already_inside = self.parking.open_session_by_plate(plate)
            if already_inside:
                return AccessResult(
                    allowed=False,
                    reason="already_inside",
                    message="Автомобиль с этим номером уже находится на парковке.",
                    plate=plate,
                    session=serialize_session(self.bookings.get_session(already_inside.id)),
                )
            contract = self._contract_for_plate(plate, now)
            if contract:
                corporate_pass = self.corporate.issue_subscription_pass(contract, plate)
                if not corporate_pass.is_active:
                    return AccessResult(
                        allowed=False,
                        reason="corporate_pass_inactive",
                        message="Корпоративный пропуск не активен.",
                        plate=plate,
                    )
                used = self.bookings.count_open_corporate_sessions(contract.id)
                if used >= contract.quota:
                    return AccessResult(
                        allowed=False,
                        reason="corporate_quota_exceeded",
                        message=f"Квота корпоративного контракта «{contract.organization}» исчерпана.",
                        plate=plate,
                    )
                gate = None
                if payload.gate_id:
                    gate = self.parking.get_gate(payload.gate_id)
                spot, lot = self._pick_free_spot(now, gate.lot_id if gate else None)
                if not spot:
                    return AccessResult(
                        allowed=False,
                        reason="no_free_spots",
                        message="Нет свободных мест для въезда по корпоративному контракту.",
                        plate=plate,
                    )
                if not gate:
                    gate = self._resolve_gate(lot.id, GateDirection.ENTRY, None)
                vehicle = self._vehicle_by_plate(plate)
                session = ParkingSession(
                    booking_id=None,
                    user_id=vehicle.user_id if vehicle else None,
                    vehicle_id=vehicle.id if vehicle else None,
                    spot_id=spot.id,
                    entry_time=now,
                    status=SessionStatus.OPEN,
                    amount=0.0,
                    payment_status=PaymentStatus.SUCCEEDED,
                    corporate_contract_id=contract.id,
                    plate_snapshot=plate,
                    entry_gate_id=gate.id if gate else None,
                )
                self.db.add(session)
                spot.physical_status = SpotStatus.OCCUPIED
                self.db.commit()
                self._open_gate(gate, plate, now)
                session = self.bookings.get_session(session.id)
                return AccessResult(
                    allowed=True,
                    reason="corporate_contract",
                    barrier="open",
                    access_type="corporate",
                    plate=plate,
                    session=serialize_session(session),
                    message=(
                        f"Въезд по корпоративному контракту «{contract.organization}» "
                        f"(пропуск {corporate_pass.pass_number}). Шлагбаум открыт."
                    ),
                )

        return AccessResult(
            allowed=False,
            reason="no_booking",
            message="Активная бронь или корпоративный пропуск не найдены. Оформите бронирование.",
            plate=plate,
        )

    # ------------------------------------------------------------------- exit
    def exit(self, payload: AccessRequest) -> AccessResult:
        now = utcnow()
        plate = _normalize(payload.plate)
        session = None

        if payload.qr_token:
            booking = self.bookings.get_by_qr(payload.qr_token)
            if booking:
                session = self.bookings.open_session_for_booking(booking.id)
        elif plate:
            session = self.parking.open_session_by_plate(plate)

        if not session:
            return AccessResult(
                allowed=False,
                reason="no_active_session",
                message="Активная парковочная сессия не найдена.",
                plate=plate,
            )

        session = self.bookings.get_session(session.id)
        booking = session.booking
        gate = self._resolve_gate(
            session.spot.zone.lot_id, GateDirection.EXIT, payload.gate_id
        )

        overtime_amount = 0.0
        if booking and now > booking.end_time:
            minutes = int(ceil((now - booking.end_time).total_seconds() / 60))
            tariff = session.spot.zone.lot.tariff
            overtime_amount = self.tariffs.overtime_amount(tariff=tariff, minutes=minutes)
            session.overtime_amount = overtime_amount
            session.payment_status = PaymentStatus.PENDING
            self.bookings.save(session)

        amount_due = round((session.overtime_amount or 0.0) + (session.charging_amount or 0.0), 2)
        if amount_due > 0:
            return AccessResult(
                allowed=False,
                reason="payment_required",
                barrier="closed",
                amount_due=amount_due,
                access_type="booking" if booking else "corporate",
                plate=session.plate_snapshot,
                session=serialize_session(session),
                message=(
                    "Обнаружено превышение оплаченного времени или задолженность за зарядку. "
                    "Оплатите сумму и повторите выезд."
                ),
            )

        self._close_session(session, gate, now)
        return AccessResult(
            allowed=True,
            reason="session_closed",
            barrier="open",
            access_type="booking" if booking else "corporate",
            plate=session.plate_snapshot,
            session=serialize_session(self.bookings.get_session(session.id)),
            message="Задолженности нет. Сессия закрыта, шлагбаум открыт.",
        )

    def settle(self, session_id: int, payment_type: PaymentType = PaymentType.OVERTIME) -> AccessResult:
        session = self.bookings.get_session(session_id)
        if not session:
            raise ServiceError("Парковочная сессия не найдена", 404, "session_not_found")
        if session.status != SessionStatus.OPEN:
            raise ServiceError("Сессия уже закрыта", 409, "session_closed")

        now = utcnow()
        amount_due = round((session.overtime_amount or 0.0) + (session.charging_amount or 0.0), 2)
        if amount_due <= 0:
            raise ServiceError("Задолженность отсутствует", 409, "no_debt")

        self.payments.process_transaction(
            user_id=session.user_id,
            session_id=session.id,
            amount=amount_due,
            payment_type=payment_type,
            description=f"Погашение задолженности по сессии #{session.id}",
        )
        session.payment_status = PaymentStatus.SUCCEEDED
        self.bookings.save(session)

        gate = self._resolve_gate(
            session.spot.zone.lot_id, GateDirection.EXIT, None
        )
        self._close_session(session, gate, now)
        return AccessResult(
            allowed=True,
            reason="debt_paid",
            barrier="open",
            amount_due=0.0,
            plate=session.plate_snapshot,
            session=serialize_session(self.bookings.get_session(session.id)),
            message=f"Задолженность {amount_due:.2f} оплачена. Сессия закрыта, шлагбаум открыт.",
        )

    def _close_session(self, session: ParkingSession, gate, now) -> None:
        active = self.bookings.active_charging(session.id)
        if active:
            active.status = "finished"
            active.ended_at = now
            self.db.add(active)

        session.exit_time = now
        session.status = SessionStatus.CLOSED
        if session.payment_status != PaymentStatus.SUCCEEDED:
            session.payment_status = PaymentStatus.SUCCEEDED
        if session.booking:
            session.amount = session.booking.total_amount
            session.booking.status = BookingStatus.COMPLETED
            self.db.add(session.booking)
        spot = self.parking.get_spot(session.spot_id)
        if spot:
            spot.physical_status = SpotStatus.FREE
            self.db.add(spot)
        session.exit_gate_id = gate.id if gate else None
        self.db.add(session)
        self.db.commit()
        self._open_gate(gate, session.plate_snapshot, now)

    # -------------------------------------------------------------- corporate
    def _contract_for_plate(self, plate: str, now) -> Optional[CorporateContract]:
        return self.corporate.validate_corporate_entry(plate, now)

    def _vehicle_by_plate(self, plate: str):
        from app.repositories.user_repository import UserRepository

        return UserRepository(self.db).find_vehicle_by_plate(plate)

    def _pick_free_spot(self, now, lot_id: Optional[int] = None):
        lots = [self.parking.get_lot(lot_id)] if lot_id else self.parking.list_lots()
        for lot in lots:
            if not lot:
                continue
            statuses = self.parking.spot_statuses_for_interval(
                lot.id, now, now + timedelta(hours=1), now
            )
            for zone in lot.zones:
                for spot in sorted(zone.spots, key=lambda item: (item.row, item.col, item.code)):
                    if statuses.get(spot.id) == SpotStatus.FREE:
                        return spot, lot
        return None, None

    # --------------------------------------------------------------- charging
    def start_charging(self, session_id: int):
        session = self.bookings.get_session(session_id)
        if not session:
            raise ServiceError("Парковочная сессия не найдена", 404, "session_not_found")
        if session.status != SessionStatus.OPEN:
            raise ServiceError("Зарядка доступна только для активной сессии", 409)
        spot = self.parking.get_spot(session.spot_id)
        if not spot.has_charger and spot.spot_type.value != "ev":
            raise ServiceError("Место не оборудовано зарядной станцией", 409, "no_charger")
        if self.bookings.active_charging(session.id):
            raise ServiceError("Зарядная сессия уже запущена", 409, "charging_active")
        charging = ChargingSession(
            parking_session_id=session.id,
            spot_id=spot.id,
            started_at=utcnow(),
            status="active",
        )
        self.db.add(charging)
        self.db.commit()
        self.db.refresh(charging)
        return {
            "id": charging.id,
            "status": charging.status,
            "started_at": charging.started_at,
            "power_kw": spot.charger_power_kw,
        }

    def stop_charging(self, session_id: int, payload: ChargeStopIn):
        session = self.bookings.get_session(session_id)
        if not session:
            raise ServiceError("Парковочная сессия не найдена", 404, "session_not_found")
        charging = self.bookings.active_charging(session.id)
        if not charging:
            raise ServiceError("Активная зарядная сессия не найдена", 409, "no_charging")
        spot = self.parking.get_spot(session.spot_id)
        tariff = spot.zone.lot.tariff
        amount = self.tariffs.charging_amount(tariff=tariff, kwh=payload.kwh)
        now = utcnow()
        charging.ended_at = now
        charging.kwh = round(payload.kwh, 3)
        charging.amount = amount
        charging.status = "finished"
        session.charging_kwh = round((session.charging_kwh or 0.0) + payload.kwh, 3)
        session.charging_amount = round((session.charging_amount or 0.0) + amount, 2)
        self.db.add(charging)
        self.db.add(session)
        self.db.commit()
        return {
            "id": charging.id,
            "status": charging.status,
            "kwh": charging.kwh,
            "amount": amount,
            "session_charging_amount": session.charging_amount,
            "currency": tariff.currency,
        }
