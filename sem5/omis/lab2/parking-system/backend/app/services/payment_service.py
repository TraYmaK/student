"""PaymentService: UML-facing acquiring and refund service.

The demo implements an in-process acquiring stub. Card data is validated by
BookingController and is deliberately never persisted.
"""

import uuid
from typing import Optional

from sqlalchemy.orm import Session

from app.models import Payment
from app.models.enums import PaymentStatus, PaymentType
from app.repositories.billing_repository import BillingRepository


class PaymentService:
    """Processes demo transactions and records the financial ledger."""

    def __init__(self, db: Session):
        self.db = db
        self.billing = BillingRepository(db)

    def process_transaction(
        self,
        *,
        amount: float,
        payment_type: PaymentType,
        user_id: Optional[int] = None,
        booking_id: Optional[int] = None,
        session_id: Optional[int] = None,
        description: str = "",
        card_data: Optional[str] = None,
    ) -> Payment:
        # card_data is accepted to keep the adapter seam in the same shape as
        # the UML PaymentService; this demo intentionally doesn't store it.
        del card_data
        payment = Payment(
            user_id=user_id,
            booking_id=booking_id,
            session_id=session_id,
            amount=round(amount, 2),
            payment_type=payment_type,
            status=PaymentStatus.SUCCEEDED,
            provider_ref="ACQ-" + uuid.uuid4().hex[:12].upper(),
            description=description,
        )
        return self.billing.add_payment(payment)

    def issue_refund(
        self,
        *,
        booking_id: Optional[int],
        user_id: Optional[int],
        amount: float,
        session_id: Optional[int] = None,
        description: str = "",
    ) -> Payment:
        return self.process_transaction(
            amount=-abs(amount),
            payment_type=PaymentType.REFUND,
            user_id=user_id,
            booking_id=booking_id,
            session_id=session_id,
            description=description or f"Возврат по бронированию #{booking_id}",
        )

    # Operation names from the UML diagram retained for traceability.
    def processTransaction(self, amount: float, cardData: Optional[str] = None) -> bool:
        self.process_transaction(
            amount=amount,
            payment_type=PaymentType.CHARGE,
            description="Платёж через демонстрационный эквайринг",
            card_data=cardData,
        )
        return True

    def issueRefund(self, bookingId: int, amount: float = 0.0) -> bool:
        self.issue_refund(
            booking_id=bookingId,
            user_id=None,
            amount=amount,
        )
        return True
