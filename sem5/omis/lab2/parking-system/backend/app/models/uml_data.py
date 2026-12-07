"""Names and value objects used to trace persistence entities to the PDF UML."""

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class UserData:
    userId: int
    fullName: str
    phone: str
    email: str
    role: str


@dataclass(frozen=True)
class ParkingSpotData:
    spotId: int
    spotNumber: str
    zoneType: str
    isOccupied: bool


@dataclass(frozen=True)
class ElectricParkingSpotData(ParkingSpotData):
    chargerPowerKW: float


@dataclass(frozen=True)
class BookingData:
    bookingId: int
    vehiclePlate: str
    startTime: datetime
    endTime: datetime
    cost: float
    status: str


@dataclass(frozen=True)
class TariffData:
    tariffId: int
    name: str
    baseHourlyRate: float
    penaltyRate: float


@dataclass(frozen=True)
class CorporateContractData:
    contractId: int
    companyName: str
    inn: str
    quotaCount: int
    startDate: datetime
    endDate: datetime


@dataclass(frozen=True)
class SubscriptionPassData:
    """A plate-level pass derived from an active corporate contract."""

    pass_id: str
    contract_id: int
    pass_number: str
    valid_until: datetime
    is_active: bool
