from datetime import datetime
from typing import Optional

from app.models.enums import PricingStrategy


class ITariffStrategy:
    """OCP seam used by BookingController and TariffService."""

    name = "base"

    def multiplier(
        self,
        *,
        occupancy: float,
        start_time: datetime,
        weather: Optional[str] = None,
        tariff=None,
    ) -> float:
        return 1.0

    def calculateCost(self, base_amount: float, **kwargs) -> float:
        return round(base_amount * self.multiplier(**kwargs), 2)

    def describe(self) -> str:
        return "Базовая тарифная ставка"


class StandardTariffStrategy(ITariffStrategy):
    """Class name from the base class diagram."""

    name = "base"


# Existing service modules imported this name before the UML-name alignment.
BaseTariffStrategy = StandardTariffStrategy


class OccupancySensorService:
    """Demo adapter for occupancy and peak-hour inputs in the dynamic strategy."""

    def get_occupancy_percentage(self, occupancy: float) -> float:
        return max(0.0, min(1.0, float(occupancy)))

    def get_peak_hours_ratio(self, start_time: datetime, tariff) -> float:
        is_weekday = start_time.weekday() < 5
        is_peak = is_weekday and (
            8 <= start_time.hour < 10 or 17 <= start_time.hour < 19
        )
        return float(tariff.dynamic_peak_multiplier) if is_peak else 1.0

    # UML spelling retained for traceability.
    def getOccupancyPercentage(self, occupancy: float) -> float:
        return self.get_occupancy_percentage(occupancy)

    def getPeakHoursRatio(self, start_time: datetime, tariff) -> float:
        return self.get_peak_hours_ratio(start_time, tariff)


class WeatherServiceAdapter:
    """Adapter seam for a future external weather service."""

    def get_adverse_weather_condition(self, weather: Optional[str]) -> bool:
        return bool(weather and weather.strip().lower() in {"rain", "snow", "storm"})

    def getAdverseWeatherCondition(self, weather: Optional[str]) -> bool:
        return self.get_adverse_weather_condition(weather)


class DynamicTariffStrategy(ITariffStrategy):
    """Dynamic pricing extension: load, rush-hour and weather coefficients."""

    name = "dynamic"

    def __init__(
        self,
        sensor_service: Optional[OccupancySensorService] = None,
        weather_adapter: Optional[WeatherServiceAdapter] = None,
    ):
        self.sensor_service = sensor_service or OccupancySensorService()
        self.weather_adapter = weather_adapter or WeatherServiceAdapter()

    def multiplier(
        self,
        *,
        occupancy: float,
        start_time: datetime,
        weather: Optional[str] = None,
        tariff=None,
    ) -> float:
        if tariff is None:
            return 1.0

        measured_occupancy = self.sensor_service.get_occupancy_percentage(occupancy)
        multiplier = self.compute_occupancy_multiplier(measured_occupancy, tariff)
        multiplier *= self.sensor_service.get_peak_hours_ratio(start_time, tariff)
        multiplier *= self.compute_weather_coefficient(weather, tariff)
        return round(min(multiplier, 3.0), 4)

    def compute_occupancy_multiplier(self, occupancy: float, tariff) -> float:
        if occupancy >= tariff.dynamic_occupancy_threshold:
            return float(tariff.dynamic_occupancy_multiplier)
        return 1.0

    def compute_weather_coefficient(self, weather: Optional[str], tariff) -> float:
        if self.weather_adapter.get_adverse_weather_condition(weather):
            return float(tariff.dynamic_weather_multiplier)
        return 1.0

    # Operation names shown in the direction-of-development UML diagram.
    def computeOccupancyMultiplier(self, occupancy: float, tariff) -> float:
        return self.compute_occupancy_multiplier(occupancy, tariff)

    def computeWeatherCoefficient(self, weather: Optional[str], tariff) -> float:
        return self.compute_weather_coefficient(weather, tariff)

    def describe(self) -> str:
        return "Динамическое ценообразование (загрузка, час пик, погода)"


class DynamicPricingInjector:
    """Creates the new pricing strategy without changing the base controller."""

    def create_dynamic_tariff_strategy(self) -> ITariffStrategy:
        return DynamicTariffStrategy(
            sensor_service=OccupancySensorService(),
            weather_adapter=WeatherServiceAdapter(),
        )

    def createDynamicTariffStrategy(self) -> ITariffStrategy:
        return self.create_dynamic_tariff_strategy()


def get_strategy(pricing_strategy: PricingStrategy) -> ITariffStrategy:
    if pricing_strategy == PricingStrategy.DYNAMIC:
        return DynamicPricingInjector().create_dynamic_tariff_strategy()
    return StandardTariffStrategy()
