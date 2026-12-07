from datetime import datetime
from typing import List, Optional

from sqlalchemy.orm import Session

from app.core.time import utcnow
from app.models import User, Violation
from app.models.enums import GateStatus, SessionStatus, SpotStatus, ViolationStatus
from app.repositories.billing_repository import BillingRepository
from app.repositories.booking_repository import BookingRepository
from app.repositories.parking_repository import ParkingRepository
from app.schemas.operator import (
    GateCommand,
    GateOut,
    OperatorOverview,
    SpotCounts,
    SpotStatusUpdate,
    ViolationCreate,
    ViolationOut,
)
from app.services.errors import ServiceError
from app.services.parking_service import ParkingService
from app.services.serializers import serialize_gate, serialize_session, serialize_violation


class OperatorService:
    def __init__(self, db: Session):
        self.db = db
        self.parking = ParkingRepository(db)
        self.bookings = BookingRepository(db)
        self.billing = BillingRepository(db)
        self.parking_service = ParkingService(db)

    def overview(self, lot_id: int) -> OperatorOverview:
        lot = self.parking.get_lot(lot_id)
        if not lot:
            raise ServiceError("Парковка не найдена", 404, "lot_not_found")
        now = utcnow()
        counts = self.parking.counts_for_lot(lot_id, now)
        active = self.bookings.sessions_for_lot(lot_id, SessionStatus.OPEN)
        violations = [v for v in self.billing.list_violations() if self._violation_in_lot(v, lot_id)]
        total = counts["total"] or 1
        occupancy = round((total - counts["free"]) / total, 4)
        return OperatorOverview(
            lot_id=lot.id,
            lot_name=lot.name,
            gates=[serialize_gate(gate) for gate in self.parking.gates_for_lot(lot.id)],
            spot_counts=SpotCounts(**counts),
            occupancy=occupancy,
            active_sessions=[serialize_session(session) for session in active],
            violations=[serialize_violation(violation) for violation in violations],
        )

    def _violation_in_lot(self, violation: Violation, lot_id: int) -> bool:
        if violation.spot and violation.spot.zone.lot_id == lot_id:
            return True
        if violation.session_id:
            session = self.bookings.get_session(violation.session_id)
            return bool(session and session.spot.zone.lot_id == lot_id)
        # Нарушения, зафиксированные оператором без привязки к месту или
        # сессии, относятся к текущей парковке и должны отображаться в её АРМ.
        return not violation.spot_id and not violation.session_id

    def gate_command(self, gate_id: int, payload: GateCommand) -> GateOut:
        gate = self.parking.get_gate(gate_id)
        if not gate:
            raise ServiceError("Шлагбаум не найден", 404, "gate_not_found")
        gate.status = GateStatus.OPEN if payload.action == "open" else GateStatus.CLOSED
        gate.last_action_at = utcnow()
        self.parking.save(gate)
        return serialize_gate(gate)

    def set_spot_status(self, spot_id: int, payload: SpotStatusUpdate):
        self.parking_service.set_spot_status(spot_id, payload.status)

    def reassign_session(self, session_id: int, new_spot_id: int):
        session = self.bookings.get_session(session_id)
        if not session:
            raise ServiceError("Сессия не найдена", 404, "session_not_found")
        if session.status != SessionStatus.OPEN:
            raise ServiceError("Переназначить можно только активную сессию", 409)
        target = self.parking.get_spot(new_spot_id)
        if not target:
            raise ServiceError("Новое место не найдено", 404, "spot_not_found")
        if target.zone.lot_id != session.spot.zone.lot_id:
            raise ServiceError("Место должно находиться на той же парковке", 422)
        now = utcnow()
        statuses = self.parking.spot_statuses_for_interval(
            target.zone.lot_id, now, now, now
        )
        if statuses.get(target.id) != SpotStatus.FREE:
            raise ServiceError("Целевое место недоступно", 409, "spot_busy")
        old_spot = self.parking.get_spot(session.spot_id)
        old_spot.physical_status = SpotStatus.FREE
        target.physical_status = SpotStatus.OCCUPIED
        session.spot_id = target.id
        if session.booking:
            session.booking.spot_id = target.id
            self.db.add(session.booking)
        self.db.add(old_spot)
        self.db.add(target)
        self.db.add(session)
        self.db.commit()
        return serialize_session(self.bookings.get_session(session.id))

    def create_violation(self, user: User, payload: ViolationCreate) -> ViolationOut:
        if payload.spot_id and not self.parking.get_spot(payload.spot_id):
            raise ServiceError("Парковочное место не найдено", 404, "spot_not_found")
        if payload.session_id and not self.bookings.get_session(payload.session_id):
            raise ServiceError("Сессия не найдена", 404, "session_not_found")
        violation = Violation(
            spot_id=payload.spot_id,
            session_id=payload.session_id,
            plate=payload.plate.upper().replace(" ", "") if payload.plate else None,
            violation_type=payload.violation_type,
            description=payload.description,
            fine_amount=payload.fine_amount,
            created_by=user.id,
            status=ViolationStatus.OPEN,
        )
        self.billing.add_violation(violation)
        return serialize_violation(violation)

    def list_violations(self) -> List[ViolationOut]:
        return [serialize_violation(v) for v in self.billing.list_violations()]

    def resolve_violation(self, violation_id: int) -> ViolationOut:
        violation = self.db.get(Violation, violation_id)
        if not violation:
            raise ServiceError("Нарушение не найдено", 404, "violation_not_found")
        self.billing.resolve_violation(violation)
        return serialize_violation(violation)
