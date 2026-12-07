from dataclasses import dataclass
from datetime import datetime
from math import ceil
from typing import Optional

from app.models.enums import PricingStrategy
from app.models.parking import ParkingLot, ParkingSpot, Tariff
from app.strategies.tariff import get_strategy


@dataclass
class PriceBreakdown:
    duration_minutes: int
    billed_minutes: int
    base_amount: float
    total_amount: float
    multiplier: float
    currency: str


class TariffService:
    def quote(
        self,
        *,
        tariff: Tariff,
        spot: ParkingSpot,
        start_time: datetime,
        end_time: datetime,
        pricing_strategy: PricingStrategy,
        occupancy: float = 0.0,
        weather: Optional[str] = None,
    ) -> PriceBreakdown:
        duration_minutes = max(1, int(ceil((end_time - start_time).total_seconds() / 60)))
        billed_minutes = max(tariff.min_billing_minutes, duration_minutes)
        base_amount = (
            tariff.base_hourly_rate * (billed_minutes / 60.0) * (spot.price_multiplier or 1.0)
        )
        multiplier = get_strategy(pricing_strategy).multiplier(
            occupancy=occupancy,
            start_time=start_time,
            weather=weather,
            tariff=tariff,
        )
        total_amount = round(base_amount * multiplier, 2)
        if tariff.max_daily_rate is not None:
            total_amount = min(total_amount, round(tariff.max_daily_rate, 2))

        return PriceBreakdown(
            duration_minutes=duration_minutes,
            billed_minutes=billed_minutes,
            base_amount=round(base_amount, 2),
            total_amount=round(total_amount, 2),
            multiplier=multiplier,
            currency=tariff.currency,
        )

    def overtime_amount(self, *, tariff: Tariff, minutes: int) -> float:
        if minutes <= 0:
            return 0.0
        return round(tariff.overtime_hourly_rate * (minutes / 60.0), 2)

    def charging_amount(self, *, tariff: Tariff, kwh: float) -> float:
        return round(tariff.ev_kwh_rate * kwh, 2)
