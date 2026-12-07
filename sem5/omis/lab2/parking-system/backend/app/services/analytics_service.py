import json
from datetime import datetime, timedelta
from typing import List, Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.time import utcnow
from app.models import CorporateContract, ParkingSession
from app.models.enums import ContractStatus, PaymentStatus, SessionStatus
from app.models.uml_data import SubscriptionPassData
from app.repositories.billing_repository import BillingRepository
from app.repositories.booking_repository import BookingRepository
from app.repositories.parking_repository import ParkingRepository
from app.schemas.admin import (
    AnalyticsOut,
    CorporateContractIn,
    CorporateContractOut,
    DailyRevenue,
    LotAnalytics,
    PaymentOut,
)
from app.services.errors import ServiceError
from app.services.serializers import serialize_contract, serialize_payment


class AnalyticsService:
    def __init__(self, db: Session):
        self.db = db
        self.parking = ParkingRepository(db)
        self.bookings = BookingRepository(db)
        self.billing = BillingRepository(db)

    def analytics(
        self,
        *,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
    ) -> AnalyticsOut:
        now = utcnow()
        end = end_time or now
        start = start_time or (end - timedelta(days=7))
        if start.tzinfo is None:
            start = start.replace(tzinfo=now.tzinfo)
        if end.tzinfo is None:
            end = end.replace(tzinfo=now.tzinfo)
        if end <= start:
            raise ServiceError("Конец периода должен быть позже начала", 422)

        payments = self.billing.payments_between(start, end)
        total_revenue = round(
            sum(p.amount for p in payments if p.status == PaymentStatus.SUCCEEDED), 2
        )
        bookings = self.bookings.all_between(start, end)

        days = (end.date() - start.date()).days + 1
        daily_map = {
            (start.date() + timedelta(days=offset)).isoformat(): {"revenue": 0.0, "bookings": 0}
            for offset in range(max(1, days))
        }
        for payment in payments:
            if payment.status != PaymentStatus.SUCCEEDED:
                continue
            key = payment.created_at.date().isoformat()
            if key in daily_map:
                daily_map[key]["revenue"] = round(daily_map[key]["revenue"] + payment.amount, 2)
        for booking in bookings:
            key = booking.created_at.date().isoformat()
            if key in daily_map:
                daily_map[key]["bookings"] += 1

        lots = self.parking.list_lots()
        by_lot = []
        occupancies = []
        for lot in lots:
            lot_revenue = 0.0
            for payment in payments:
                if payment.status != PaymentStatus.SUCCEEDED:
                    continue
                payment_lot_id = None
                if payment.booking:
                    payment_lot_id = payment.booking.spot.zone.lot_id
                elif payment.session:
                    payment_lot_id = payment.session.spot.zone.lot_id
                if payment_lot_id == lot.id:
                    lot_revenue = round(lot_revenue + payment.amount, 2)
            lot_bookings = sum(1 for booking in bookings if booking.spot.zone.lot_id == lot.id)
            occupancy = self.parking.occupancy(lot.id, now)
            occupancies.append(occupancy)
            by_lot.append(
                LotAnalytics(
                    lot_id=lot.id,
                    lot_name=lot.name,
                    revenue=lot_revenue,
                    bookings=lot_bookings,
                    occupancy=occupancy,
                )
            )

        active_sessions = int(
            self.db.scalar(
                select(func.count(ParkingSession.id)).where(
                    ParkingSession.status == SessionStatus.OPEN
                )
            )
            or 0
        )

        return AnalyticsOut(
            from_time=start,
            to_time=end,
            total_revenue=total_revenue,
            total_bookings=len(bookings),
            active_sessions=active_sessions,
            average_occupancy=round(sum(occupancies) / len(occupancies), 4) if occupancies else 0.0,
            daily=[
                DailyRevenue(date=key, revenue=value["revenue"], bookings=value["bookings"])
                for key, value in sorted(daily_map.items())
            ],
            by_lot=sorted(by_lot, key=lambda item: -item.revenue),
        )

    def transactions(self, limit: int = 100) -> List[PaymentOut]:
        return [serialize_payment(payment) for payment in self.billing.recent_payments(limit)]


class CorporateSubscriptionService:
    def __init__(self, db: Session):
        self.db = db
        self.billing = BillingRepository(db)

    def create(self, payload: CorporateContractIn) -> CorporateContractOut:
        if payload.valid_to <= utcnow():
            raise ServiceError("Дата окончания контракта должна быть в будущем", 422)
        plates = sorted(
            {
                plate.strip().upper().replace(" ", "")
                for plate in payload.allowed_plates
                if plate.strip()
            }
        )
        contract = CorporateContract(
            organization=payload.organization.strip(),
            contact_email=str(payload.contact_email) if payload.contact_email else None,
            quota=payload.quota,
            allowed_plates=json.dumps(plates, ensure_ascii=False),
            valid_from=utcnow(),
            valid_to=payload.valid_to,
            monthly_fee=payload.monthly_fee,
            status=ContractStatus.ACTIVE,
        )
        self.billing.add_contract(contract)
        return serialize_contract(contract)

    def list(self) -> List[CorporateContractOut]:
        return [serialize_contract(contract) for contract in self.billing.list_contracts()]

    def set_status(self, contract_id: int, status: ContractStatus) -> CorporateContractOut:
        contract = self.billing.get_contract(contract_id)
        if not contract:
            raise ServiceError("Контракт не найден", 404, "contract_not_found")
        contract.status = status
        self.db.add(contract)
        self.db.commit()
        self.db.refresh(contract)
        return serialize_contract(contract)

    def validate_corporate_entry(self, plate: str, now=None) -> Optional[CorporateContract]:
        normalized = plate.strip().upper().replace(" ", "")
        now = now or utcnow()
        for contract in self.billing.active_contracts(now):
            try:
                allowed = json.loads(contract.allowed_plates or "[]")
            except (TypeError, ValueError):
                allowed = []
            if normalized in {str(value).upper().replace(" ", "") for value in allowed}:
                return contract
        return None

    def issue_subscription_pass(self, contract: CorporateContract, plate: str) -> SubscriptionPassData:
        normalized = plate.strip().upper().replace(" ", "")
        return SubscriptionPassData(
            pass_id=f"CORP-{contract.id}-{normalized}",
            contract_id=contract.id,
            pass_number=normalized,
            valid_until=contract.valid_to,
            is_active=contract.status == ContractStatus.ACTIVE and contract.valid_to >= utcnow(),
        )

    def register_corporate_contract(self, payload: CorporateContractIn) -> CorporateContractOut:
        return self.create(payload)

    def issueSubscriptionPass(self, contractId: int, plate: str) -> SubscriptionPassData:
        contract = self.billing.get_contract(contractId)
        if contract is None:
            raise ServiceError("Контракт не найден", 404, "contract_not_found")
        pass_data = self.issue_subscription_pass(contract, plate)
        if not pass_data.is_active:
            raise ServiceError("Корпоративный пропуск не активен", 409, "pass_inactive")
        return pass_data

    def registerCorporateContract(self, payload: CorporateContractIn) -> CorporateContractOut:
        return self.register_corporate_contract(payload)

    def validateCorporateEntry(self, plate: str) -> bool:
        return self.validate_corporate_entry(plate) is not None


CorporateService = CorporateSubscriptionService
