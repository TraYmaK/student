import re
import uuid
from datetime import timedelta
from typing import List, Optional

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.time import utcnow
from app.models import Booking, Payment, User
from app.models.enums import (
    BookingStatus,
    PaymentType,
    Role,
)
from app.repositories.booking_repository import BookingRepository
from app.repositories.parking_repository import ParkingRepository
from app.repositories.user_repository import UserRepository
from app.schemas.booking import BookingCreate, BookingOut, ExtendIn, PaymentIn
from app.services.errors import ServiceError
from app.services.serializers import serialize_booking
from app.services.payment_service import PaymentService
from app.services.tariff_service import TariffService


class BookingController:
    def __init__(self, db: Session):
        self.db = db
        self.bookings = BookingRepository(db)
        self.parking = ParkingRepository(db)
        self.users = UserRepository(db)
        self.payments = PaymentService(db)
        self.tariffs = TariffService()

    # ---------------------------------------------------------------- helpers
    def _generate_code(self) -> str:
        return "PK-{}-{}".format(utcnow().strftime("%y%m%d"), uuid.uuid4().hex[:6].upper())

    def _validate_card(self, card: PaymentIn) -> None:
        digits = re.sub(r"\D", "", card.card_number)
        if not 12 <= len(digits) <= 19:
            raise ServiceError("Некорректный номер карты", 422, "invalid_card")
        if not re.match(r"^\d{2}\s*/\s*\d{2}$", card.expiry.strip()):
            raise ServiceError("Срок действия карты должен быть в формате ММ/ГГ", 422, "invalid_expiry")
        if not card.cvv.isdigit():
            raise ServiceError("Некорректный CVV", 422, "invalid_cvv")

    def _charge(
        self,
        *,
        user_id: Optional[int],
        amount: float,
        payment_type: PaymentType,
        booking_id: Optional[int] = None,
        session_id: Optional[int] = None,
        description: str = "",
    ) -> Payment:
        return self.payments.process_transaction(
            user_id=user_id,
            booking_id=booking_id,
            session_id=session_id,
            amount=amount,
            payment_type=payment_type,
            description=description,
        )

    def _get_owned(self, booking_id: int, user: User) -> Booking:
        booking = self.bookings.get(booking_id)
        if not booking:
            raise ServiceError("Бронирование не найдено", 404, "booking_not_found")
        if booking.user_id != user.id and user.role not in (Role.ADMIN, Role.OPERATOR):
            raise ServiceError("Нет доступа к этому бронированию", 403, "forbidden")
        return booking

    # ----------------------------------------------------------------- create
    def create(self, user: User, payload: BookingCreate) -> BookingOut:
        now = utcnow()
        start, end = payload.start_time, payload.end_time
        if start.tzinfo is None:
            start = start.replace(tzinfo=now.tzinfo)
        if end.tzinfo is None:
            end = end.replace(tzinfo=now.tzinfo)
        if end <= start:
            raise ServiceError("Время выезда должно быть позже времени въезда", 422)
        if end - start > timedelta(days=30):
            raise ServiceError("Максимальный срок бронирования — 30 дней", 422)
        if start < now - timedelta(minutes=5):
            raise ServiceError("Нельзя забронировать место в прошлом", 422)

        vehicle = self.users.get_vehicle(payload.vehicle_id)
        if not vehicle or vehicle.user_id != user.id:
            raise ServiceError("Автомобиль не найден в вашем профиле", 404, "vehicle_not_found")

        spot = self.parking.get_spot(payload.spot_id)
        if not spot:
            raise ServiceError("Парковочное место не найдено", 404, "spot_not_found")
        lot = spot.zone.lot
        if not lot.tariff:
            raise ServiceError("Для парковки не настроен тариф", 409, "tariff_missing")

        if not self.parking_is_available(spot.id, start, end, now):
            raise ServiceError("Место уже занято на выбранный интервал", 409, "spot_busy")

        occupancy = self.parking.occupancy_for_interval(lot.id, start, end, now)
        price = self.tariffs.quote(
            tariff=lot.tariff,
            spot=spot,
            start_time=start,
            end_time=end,
            pricing_strategy=lot.pricing_strategy,
            occupancy=occupancy,
        )

        booking = Booking(
            code=self._generate_code(),
            user_id=user.id,
            vehicle_id=vehicle.id,
            spot_id=spot.id,
            start_time=start,
            end_time=end,
            status=BookingStatus.PENDING_PAYMENT,
            hold_expires_at=now + timedelta(minutes=settings.hold_minutes),
            base_amount=price.base_amount,
            total_amount=price.total_amount,
            paid_amount=0.0,
        )
        self.bookings.save(booking)
        return serialize_booking(self.bookings.get(booking.id))

    def parking_is_available(self, spot_id: int, start, end, now) -> bool:
        spot = self.parking.get_spot(spot_id)
        if not spot:
            return False
        from app.models.enums import SpotStatus

        if spot.physical_status == SpotStatus.MAINTENANCE or not spot.sensor_online:
            return False
        if start <= now <= end and self.parking.open_session_for_spot(spot.id):
            return False
        return self.parking.overlapping_booking(spot.id, start, end, now) is None

    # -------------------------------------------------------------------- pay
    def pay(self, user: User, booking_id: int, card: PaymentIn) -> BookingOut:
        self._validate_card(card)
        booking = self._get_owned(booking_id, user)
        now = utcnow()
        if booking.status == BookingStatus.EXPIRED or (
            booking.status == BookingStatus.PENDING_PAYMENT
            and booking.hold_expires_at
            and booking.hold_expires_at < now
        ):
            booking.status = BookingStatus.EXPIRED
            self.bookings.save(booking)
            raise ServiceError("Время удержания места истекло. Выберите место заново.", 409, "hold_expired")
        if booking.status != BookingStatus.PENDING_PAYMENT:
            raise ServiceError("Бронирование уже оплачено или отменено", 409, "invalid_state")

        self._charge(
            user_id=user.id,
            booking_id=booking.id,
            amount=booking.total_amount,
            payment_type=PaymentType.CHARGE,
            description=f"Оплата брони {booking.code}",
        )
        booking.status = BookingStatus.CONFIRMED
        booking.paid_amount = booking.total_amount
        booking.qr_token = uuid.uuid4().hex
        self.bookings.save(booking)
        return serialize_booking(self.bookings.get(booking.id))

    # ----------------------------------------------------------------- cancel
    def cancel(self, user: User, booking_id: int) -> BookingOut:
        booking = self._get_owned(booking_id, user)
        if booking.status not in (BookingStatus.PENDING_PAYMENT, BookingStatus.CONFIRMED):
            raise ServiceError("Отменить можно только неактивную бронь", 409, "invalid_state")
        if booking.status == BookingStatus.CONFIRMED and booking.paid_amount > 0:
            self._charge(
                user_id=booking.user_id,
                booking_id=booking.id,
                amount=-booking.paid_amount,
                payment_type=PaymentType.REFUND,
                description=f"Возврат по брони {booking.code}",
            )
        booking.status = BookingStatus.CANCELLED
        self.bookings.save(booking)
        return serialize_booking(self.bookings.get(booking.id))

    # ---------------------------------------------------------------- extend
    def extend(self, user: User, booking_id: int, payload: ExtendIn) -> BookingOut:
        booking = self._get_owned(booking_id, user)
        if booking.status not in (BookingStatus.CONFIRMED, BookingStatus.ACTIVE):
            raise ServiceError("Продлить можно только подтверждённую или активную бронь", 409, "invalid_state")
        now = utcnow()
        new_end = payload.new_end_time
        if new_end.tzinfo is None:
            new_end = new_end.replace(tzinfo=now.tzinfo)
        if new_end <= booking.end_time:
            raise ServiceError("Новое время окончания должно быть позже текущего", 422)
        if new_end - booking.start_time > timedelta(days=30):
            raise ServiceError("Максимальный срок бронирования — 30 дней", 422)

        if not self.parking_is_available(booking.spot_id, booking.end_time, new_end, now):
            raise ServiceError("Место занято на запрошенный период продления", 409, "spot_busy")

        spot = self.parking.get_spot(booking.spot_id)
        lot = spot.zone.lot
        occupancy = self.parking.occupancy_for_interval(lot.id, booking.start_time, new_end, now)
        price = self.tariffs.quote(
            tariff=lot.tariff,
            spot=spot,
            start_time=booking.start_time,
            end_time=new_end,
            pricing_strategy=lot.pricing_strategy,
            occupancy=occupancy,
        )
        extra = round(max(0.0, price.total_amount - booking.total_amount), 2)
        if extra > 0:
            self._charge(
                user_id=booking.user_id,
                booking_id=booking.id,
                amount=extra,
                payment_type=PaymentType.CHARGE,
                description=f"Продление брони {booking.code}",
            )
            booking.paid_amount = round(booking.paid_amount + extra, 2)
        booking.end_time = new_end
        booking.total_amount = price.total_amount
        self.bookings.save(booking)
        return serialize_booking(self.bookings.get(booking.id))

    # ------------------------------------------------------------------ read
    def list_for_user(self, user: User) -> List[BookingOut]:
        return [serialize_booking(booking) for booking in self.bookings.list_for_user(user.id)]

    def get(self, user: User, booking_id: int) -> BookingOut:
        return serialize_booking(self._get_owned(booking_id, user))

    # ------------------------------------------------------------ background
    def expire_holds(self, now=None) -> int:
        now = now or utcnow()
        expired = self.bookings.expired_pending(now)
        for booking in expired:
            booking.status = BookingStatus.EXPIRED
        if expired:
            self.db.commit()
        return len(expired)

    def close_no_shows(self, now=None) -> int:
        now = now or utcnow()
        no_shows = self.bookings.no_show_confirmed(now)
        for booking in no_shows:
            booking.status = BookingStatus.COMPLETED
            booking.notes = "Неявка: бронь оплачена, въезд не зафиксирован"
        if no_shows:
            self.db.commit()
        return len(no_shows)

    # UML operation names, delegating to the tested application methods.
    def findSpots(self, dates):
        start = getattr(dates, "start_time", None)
        end = getattr(dates, "end_time", None)
        return self.parking.list_lots(start_time=start, end_time=end)

    def reserveSpot(self, user: User, payload: BookingCreate) -> BookingOut:
        return self.create(user, payload)

    def confirmAndPay(self, user: User, booking_id: int, cardData: PaymentIn) -> BookingOut:
        return self.pay(user, booking_id, cardData)


# Backwards-compatible service name used by the existing API and worker.
BookingService = BookingController
