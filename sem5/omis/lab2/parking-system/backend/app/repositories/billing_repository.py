from datetime import datetime
from typing import List, Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import CorporateContract, Payment, Violation
from app.models.enums import ContractStatus, PaymentStatus, ViolationStatus


class BillingRepository:
    def __init__(self, db: Session):
        self.db = db

    def add_payment(self, payment: Payment) -> Payment:
        self.db.add(payment)
        self.db.commit()
        self.db.refresh(payment)
        return payment

    def payments_between(self, start: datetime, end: datetime) -> List[Payment]:
        return list(
            self.db.scalars(
                select(Payment)
                .where(Payment.created_at >= start, Payment.created_at <= end)
                .order_by(Payment.created_at.desc())
            )
        )

    def recent_payments(self, limit: int = 100) -> List[Payment]:
        return list(
            self.db.scalars(select(Payment).order_by(Payment.created_at.desc()).limit(limit))
        )

    def revenue_between(self, start: datetime, end: datetime) -> float:
        value = self.db.scalar(
            select(func.coalesce(func.sum(Payment.amount), 0.0)).where(
                Payment.created_at >= start,
                Payment.created_at <= end,
                Payment.status == PaymentStatus.SUCCEEDED,
                Payment.amount > 0,
            )
        )
        return round(float(value or 0.0), 2)

    # ---------------------------------------------------------- violations
    def add_violation(self, violation: Violation) -> Violation:
        self.db.add(violation)
        self.db.commit()
        self.db.refresh(violation)
        return violation

    def list_violations(self, limit: int = 50) -> List[Violation]:
        return list(
            self.db.scalars(
                select(Violation).order_by(Violation.created_at.desc()).limit(limit)
            )
        )

    def resolve_violation(self, violation: Violation) -> Violation:
        violation.status = ViolationStatus.RESOLVED
        self.db.add(violation)
        self.db.commit()
        self.db.refresh(violation)
        return violation

    # ------------------------------------------------------------ contracts
    def add_contract(self, contract: CorporateContract) -> CorporateContract:
        self.db.add(contract)
        self.db.commit()
        self.db.refresh(contract)
        return contract

    def list_contracts(self) -> List[CorporateContract]:
        return list(
            self.db.scalars(
                select(CorporateContract).order_by(CorporateContract.created_at.desc())
            )
        )

    def active_contracts(self, now: datetime) -> List[CorporateContract]:
        return list(
            self.db.scalars(
                select(CorporateContract).where(
                    CorporateContract.status == ContractStatus.ACTIVE,
                    CorporateContract.valid_from <= now,
                    CorporateContract.valid_to >= now,
                )
            )
        )

    def get_contract(self, contract_id: int) -> Optional[CorporateContract]:
        return self.db.get(CorporateContract, contract_id)
