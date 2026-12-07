import enum

import sqlalchemy as sa


class Role(str, enum.Enum):
    DRIVER = "driver"
    OPERATOR = "operator"
    ADMIN = "admin"


class VehicleType(str, enum.Enum):
    CAR = "car"
    MOTO = "moto"
    EV = "ev"
    TRUCK = "truck"


class SpotType(str, enum.Enum):
    STANDARD = "standard"
    DISABLED = "disabled"
    EV = "ev"


class SpotStatus(str, enum.Enum):
    FREE = "free"
    OCCUPIED = "occupied"
    RESERVED = "reserved"
    MAINTENANCE = "maintenance"


class BookingStatus(str, enum.Enum):
    PENDING_PAYMENT = "pending_payment"
    CONFIRMED = "confirmed"
    ACTIVE = "active"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    EXPIRED = "expired"


class SessionStatus(str, enum.Enum):
    OPEN = "open"
    CLOSED = "closed"


class PaymentType(str, enum.Enum):
    HOLD = "hold"
    CHARGE = "charge"
    REFUND = "refund"
    OVERTIME = "overtime"
    CHARGING = "charging"
    SUBSCRIPTION = "subscription"


class PaymentStatus(str, enum.Enum):
    PENDING = "pending"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    REFUNDED = "refunded"


class GateDirection(str, enum.Enum):
    ENTRY = "entry"
    EXIT = "exit"


class GateStatus(str, enum.Enum):
    CLOSED = "closed"
    OPEN = "open"
    ERROR = "error"


class ViolationStatus(str, enum.Enum):
    OPEN = "open"
    RESOLVED = "resolved"


class PricingStrategy(str, enum.Enum):
    BASE = "base"
    DYNAMIC = "dynamic"


class ContractStatus(str, enum.Enum):
    ACTIVE = "active"
    EXPIRED = "expired"
    SUSPENDED = "suspended"


def enum_type(enum_cls):
    """Store enum *values* (not names) in a portable VARCHAR column."""
    return sa.Enum(
        enum_cls,
        native_enum=False,
        values_callable=lambda cls: [member.value for member in cls],
        length=32,
    )
