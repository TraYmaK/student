from datetime import datetime
from typing import List, Optional

from pydantic import Field

from app.models.enums import PricingStrategy, SpotStatus, SpotType
from app.schemas.common import ORMModel


class TariffOut(ORMModel):
    id: int
    name: str
    base_hourly_rate: float
    overtime_hourly_rate: float
    min_billing_minutes: int
    max_daily_rate: Optional[float] = None
    ev_kwh_rate: float
    currency: str
    dynamic_occupancy_threshold: float
    dynamic_occupancy_multiplier: float
    dynamic_peak_multiplier: float
    dynamic_weather_multiplier: float


class TariffUpdate(ORMModel):
    name: Optional[str] = None
    base_hourly_rate: Optional[float] = Field(default=None, ge=0)
    overtime_hourly_rate: Optional[float] = Field(default=None, ge=0)
    min_billing_minutes: Optional[int] = Field(default=None, ge=0, le=1440)
    max_daily_rate: Optional[float] = Field(default=None, ge=0)
    ev_kwh_rate: Optional[float] = Field(default=None, ge=0)
    currency: Optional[str] = None
    dynamic_occupancy_threshold: Optional[float] = Field(default=None, ge=0, le=1)
    dynamic_occupancy_multiplier: Optional[float] = Field(default=None, ge=0)
    dynamic_peak_multiplier: Optional[float] = Field(default=None, ge=0)
    dynamic_weather_multiplier: Optional[float] = Field(default=None, ge=0)


class SpotOut(ORMModel):
    id: int
    code: str
    spot_type: SpotType
    status: SpotStatus
    physical_status: SpotStatus
    price_multiplier: float
    has_charger: bool
    charger_power_kw: Optional[float] = None
    sensor_online: bool
    row: int
    col: int


class ZoneOut(ORMModel):
    id: int
    name: str
    floor: int
    description: Optional[str] = None
    spots: List[SpotOut] = []


class LotOut(ORMModel):
    id: int
    name: str
    address: str
    description: Optional[str] = None
    floors: int
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    pricing_strategy: PricingStrategy
    is_active: bool
    tariff: Optional[TariffOut] = None
    total_spots: int = 0
    free_spots: int = 0
    hourly_rate: Optional[float] = None
    distance_km: Optional[float] = None


class LotMapOut(ORMModel):
    lot: LotOut
    zones: List[ZoneOut]
    from_time: datetime
    to_time: datetime
    occupancy: float


class SpotQuoteOut(ORMModel):
    spot_id: int
    spot_code: str
    lot_id: int
    duration_minutes: int
    base_amount: float
    total_amount: float
    multiplier: float
    currency: str
    available: bool


class LotCreate(ORMModel):
    name: str
    address: str
    description: Optional[str] = None
    floors: int = 1
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    pricing_strategy: PricingStrategy = PricingStrategy.BASE
    base_hourly_rate: float = 3.0
    overtime_hourly_rate: float = 6.0


class ZoneCreate(ORMModel):
    name: str
    floor: int = 1
    description: Optional[str] = None


class SpotCreate(ORMModel):
    code: str
    spot_type: SpotType = SpotType.STANDARD
    price_multiplier: float = 1.0
    has_charger: bool = False
    charger_power_kw: Optional[float] = None
    row: int = 0
    col: int = 0
