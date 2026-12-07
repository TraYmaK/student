"""Pricing strategy unit tests (dynamic pricing direction)."""

from datetime import datetime, timezone
from types import SimpleNamespace

from app.models.enums import PricingStrategy
from app.services.tariff_service import TariffService


def _tariff():
    return SimpleNamespace(
        base_hourly_rate=3.0,
        overtime_hourly_rate=6.0,
        min_billing_minutes=30,
        max_daily_rate=None,
        currency="BYN",
        ev_kwh_rate=0.45,
        dynamic_occupancy_threshold=0.8,
        dynamic_occupancy_multiplier=1.5,
        dynamic_peak_multiplier=1.3,
        dynamic_weather_multiplier=1.2,
    )


def _spot():
    return SimpleNamespace(price_multiplier=1.0)


def test_base_strategy_ignores_occupancy():
    service = TariffService()
    start = datetime(2026, 12, 2, 10, 0, tzinfo=timezone.utc)  # Wednesday, off-peak
    end = start.replace(hour=12)

    quote = service.quote(
        tariff=_tariff(),
        spot=_spot(),
        start_time=start,
        end_time=end,
        pricing_strategy=PricingStrategy.BASE,
        occupancy=0.99,
    )

    assert quote.multiplier == 1.0
    assert quote.base_amount == 6.0
    assert quote.total_amount == 6.0


def test_dynamic_strategy_applies_occupancy_and_peak_multipliers():
    service = TariffService()
    start = datetime(2026, 12, 2, 18, 0, tzinfo=timezone.utc)  # Wednesday rush hour
    end = start.replace(hour=20)

    quote = service.quote(
        tariff=_tariff(),
        spot=_spot(),
        start_time=start,
        end_time=end,
        pricing_strategy=PricingStrategy.DYNAMIC,
        occupancy=0.9,
    )

    assert quote.multiplier == 1.95  # 1.5 occupancy * 1.3 peak
    assert quote.total_amount > quote.base_amount


def test_dynamic_strategy_includes_weather():
    service = TariffService()
    start = datetime(2026, 12, 2, 12, 0, tzinfo=timezone.utc)
    end = start.replace(hour=14)

    quote = service.quote(
        tariff=_tariff(),
        spot=_spot(),
        start_time=start,
        end_time=end,
        pricing_strategy=PricingStrategy.DYNAMIC,
        occupancy=0.0,
        weather="snow",
    )

    assert quote.multiplier == 1.2


def test_spot_multiplier_is_applied_to_base_amount():
    service = TariffService()
    start = datetime(2026, 12, 2, 12, 0, tzinfo=timezone.utc)
    end = start.replace(hour=14)

    quote = service.quote(
        tariff=_tariff(),
        spot=SimpleNamespace(price_multiplier=1.5),
        start_time=start,
        end_time=end,
        pricing_strategy=PricingStrategy.BASE,
    )

    assert quote.base_amount == 9.0
    assert quote.total_amount == 9.0
