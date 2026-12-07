import json
import random
import uuid
from datetime import timedelta

from sqlalchemy import func, select

from app.core.database import SessionLocal
from app.core.security import hash_password
from app.core.time import utcnow
from app.models import (
    Booking,
    CorporateContract,
    Gate,
    ParkingLot,
    ParkingSession,
    ParkingSpot,
    ParkingZone,
    Payment,
    Tariff,
    User,
    Vehicle,
)
from app.models.enums import (
    BookingStatus,
    ContractStatus,
    GateDirection,
    GateStatus,
    PaymentStatus,
    PaymentType,
    PricingStrategy,
    SessionStatus,
    SpotStatus,
    SpotType,
    VehicleType,
    Role,
)

random.seed(42)


def _add_zone(db, lot, name, floor, rows, cols, spot_type=SpotType.STANDARD, charger=False):
    zone = ParkingZone(lot_id=lot.id, name=name, floor=floor)
    db.add(zone)
    db.flush()
    for row in range(rows):
        for col in range(cols):
            number = row * cols + col + 1
            code = f"{name.split()[-1][:1]}-{number:02d}"
            is_disabled = spot_type == SpotType.STANDARD and number % 13 == 0
            db.add(
                ParkingSpot(
                    zone_id=zone.id,
                    code=code,
                    spot_type=SpotType.DISABLED if is_disabled else spot_type,
                    physical_status=SpotStatus.FREE,
                    price_multiplier=1.2 if charger else (1.1 if is_disabled else 1.0),
                    has_charger=charger,
                    charger_power_kw=22.0 if charger else None,
                    row=row,
                    col=col,
                )
            )
    db.flush()
    return zone


def seed() -> None:
    db = SessionLocal()
    try:
        if db.scalar(select(func.count(User.id))):
            return

        admin = User(
            email="admin@parkflow.by",
            full_name="Администратор ПаркФлоу",
            phone="+375 (29) 100-00-01",
            password_hash=hash_password("admin123"),
            role=Role.ADMIN,
        )
        operator = User(
            email="operator@parkflow.by",
            full_name="Оператор КПП «Галерея»",
            phone="+375 (29) 100-00-02",
            password_hash=hash_password("operator123"),
            role=Role.OPERATOR,
        )
        driver = User(
            email="driver@parkflow.by",
            full_name="Николай Сечейко",
            phone="+375 (29) 100-00-03",
            password_hash=hash_password("driver123"),
            role=Role.DRIVER,
        )
        db.add_all([admin, operator, driver])
        db.flush()

        db.add_all(
            [
                Vehicle(
                    user_id=driver.id,
                    plate="A123BC-7",
                    brand="BMW",
                    model="320i",
                    vehicle_type=VehicleType.CAR,
                    is_default=True,
                ),
                Vehicle(
                    user_id=driver.id,
                    plate="E777EE-7",
                    brand="Tesla",
                    model="Model 3",
                    vehicle_type=VehicleType.EV,
                ),
            ]
        )

        lots_data = [
            {
                "name": "Парковка «Галерея Минск»",
                "address": "пр-т Победителей, 9",
                "description": "Подземный паркинг в центре города: 3 уровня, зарядные станции, места для маломобильных граждан.",
                "floors": 3,
                "latitude": 53.9084,
                "longitude": 27.5497,
                "pricing_strategy": PricingStrategy.DYNAMIC,
                "base": 3.5,
                "overtime": 7.0,
                "zones": [
                    ("Зона A", 1, 4, 6, SpotType.STANDARD, False),
                    ("Зона EV", 1, 2, 3, SpotType.EV, True),
                    ("Зона B", 2, 3, 5, SpotType.STANDARD, False),
                ],
            },
            {
                "name": "Парковка «Минск-Арена»",
                "address": "пр-т Победителей, 111",
                "description": "Наземная парковка у спортивного комплекса, удобный въезд с проспекта.",
                "floors": 1,
                "latitude": 53.9362,
                "longitude": 27.4821,
                "pricing_strategy": PricingStrategy.BASE,
                "base": 2.5,
                "overtime": 5.0,
                "zones": [
                    ("Зона A", 1, 4, 5, SpotType.STANDARD, False),
                    ("Зона B", 1, 2, 5, SpotType.STANDARD, False),
                ],
            },
            {
                "name": "Парковка «ТЦ Замок»",
                "address": "пр-т Партизанский, 150",
                "description": "Парковка торгового центра с бесплатным первым часом по будням.",
                "floors": 1,
                "latitude": 53.8754,
                "longitude": 27.6152,
                "pricing_strategy": PricingStrategy.BASE,
                "base": 2.0,
                "overtime": 4.0,
                "zones": [
                    ("Зона A", 1, 3, 6, SpotType.STANDARD, False),
                ],
            },
        ]

        created_lots = []
        for data in lots_data:
            lot = ParkingLot(
                name=data["name"],
                address=data["address"],
                description=data["description"],
                floors=data["floors"],
                latitude=data["latitude"],
                longitude=data["longitude"],
                pricing_strategy=data["pricing_strategy"],
            )
            db.add(lot)
            db.flush()
            db.add(
                Tariff(
                    lot_id=lot.id,
                    base_hourly_rate=data["base"],
                    overtime_hourly_rate=data["overtime"],
                    min_billing_minutes=30,
                    max_daily_rate=data["base"] * 10,
                )
            )
            for zone_data in data["zones"]:
                _add_zone(db, lot, *zone_data)
            db.add_all(
                [
                    Gate(
                        lot_id=lot.id,
                        name="Въездной шлагбаум",
                        direction=GateDirection.ENTRY,
                        status=GateStatus.CLOSED,
                        is_online=True,
                    ),
                    Gate(
                        lot_id=lot.id,
                        name="Выездной шлагбаум",
                        direction=GateDirection.EXIT,
                        status=GateStatus.CLOSED,
                        is_online=True,
                    ),
                ]
            )
            created_lots.append(lot)
        db.flush()

        db.add(
            CorporateContract(
                organization="ООО «ТехноСофт»",
                contact_email="fleet@technosoft.by",
                quota=5,
                allowed_plates=json.dumps(["7777AI-7", "1234TT-7"]),
                valid_from=utcnow() - timedelta(days=30),
                valid_to=utcnow() + timedelta(days=335),
                monthly_fee=450.0,
                status=ContractStatus.ACTIVE,
            )
        )
        db.flush()
        contract = db.scalar(select(CorporateContract).order_by(CorporateContract.id))

        # Historical completed bookings/payments to make analytics meaningful.
        now = utcnow()
        lot = created_lots[0]
        spots = list(
            db.scalars(
                select(ParkingSpot)
                .join(ParkingZone)
                .where(ParkingZone.lot_id == lot.id)
                .order_by(ParkingSpot.id)
            )
        )
        vehicle = db.scalar(select(Vehicle).where(Vehicle.plate == "A123BC-7"))
        tariff = db.scalar(select(Tariff).where(Tariff.lot_id == lot.id))
        for day in range(1, 8):
            for index in range(2):
                spot = spots[(day * 2 + index) % max(1, len(spots) - 1)]
                start = (now - timedelta(days=day)).replace(hour=9 + index * 5, minute=0, second=0, microsecond=0)
                end = start + timedelta(hours=2)
                amount = round(tariff.base_hourly_rate * 2, 2)
                booking = Booking(
                    code=f"PK-HIST-{day}{index}",
                    user_id=driver.id,
                    vehicle_id=vehicle.id,
                    spot_id=spot.id,
                    start_time=start,
                    end_time=end,
                    status=BookingStatus.COMPLETED,
                    hold_expires_at=None,
                    base_amount=amount,
                    total_amount=amount,
                    paid_amount=amount,
                    qr_token=uuid.uuid4().hex,
                    created_at=start - timedelta(days=1),
                )
                db.add(booking)
                db.flush()
                session = ParkingSession(
                    booking_id=booking.id,
                    user_id=driver.id,
                    vehicle_id=vehicle.id,
                    spot_id=spot.id,
                    entry_time=start,
                    exit_time=end,
                    status=SessionStatus.CLOSED,
                    amount=amount,
                    payment_status=PaymentStatus.SUCCEEDED,
                    plate_snapshot=vehicle.plate,
                )
                db.add(session)
                db.add(
                    Payment(
                        user_id=driver.id,
                        booking_id=booking.id,
                        session_id=session.id,
                        amount=amount,
                        payment_type=PaymentType.CHARGE,
                        status=PaymentStatus.SUCCEEDED,
                        provider_ref="ACQ-SEED-" + uuid.uuid4().hex[:8].upper(),
                        description=f"Оплата брони {booking.code}",
                        created_at=end,
                    )
                )

        # One active corporate session for the operator dashboard.
        corporate_spot = spots[-1]
        corporate_spot.physical_status = SpotStatus.OCCUPIED
        db.add(
            ParkingSession(
                booking_id=None,
                user_id=None,
                vehicle_id=None,
                spot_id=corporate_spot.id,
                entry_time=now - timedelta(hours=1, minutes=20),
                status=SessionStatus.OPEN,
                amount=0.0,
                payment_status=PaymentStatus.SUCCEEDED,
                corporate_contract_id=contract.id,
                plate_snapshot="7777AI-7",
            )
        )

        db.commit()
    finally:
        db.close()
