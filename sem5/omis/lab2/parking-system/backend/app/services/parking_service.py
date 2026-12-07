from datetime import datetime, timedelta
from math import asin, cos, radians, sin, sqrt
from typing import List, Optional

from sqlalchemy.orm import Session

from app.core.time import utcnow
from app.models import ParkingLot, ParkingSpot, ParkingZone, Tariff
from app.models.enums import SpotStatus
from app.repositories.booking_repository import BookingRepository
from app.repositories.parking_repository import ParkingRepository
from app.schemas.parking import (
    LotCreate,
    LotMapOut,
    LotOut,
    SpotCreate,
    SpotQuoteOut,
    TariffUpdate,
    ZoneCreate,
    ZoneOut,
)
from app.services.errors import ServiceError
from app.services.serializers import serialize_gate, serialize_lot, serialize_spot
from app.services.tariff_service import TariffService


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    radius = 6371.0
    dlat = radians(lat2 - lat1)
    dlon = radians(lon2 - lon1)
    a = sin(dlat / 2) ** 2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlon / 2) ** 2
    return round(2 * radius * asin(sqrt(a)), 2)


class SpotService:
    def __init__(self, db: Session):
        self.db = db
        self.parking = ParkingRepository(db)
        self.bookings = BookingRepository(db)
        self.tariffs = TariffService()

    def _interval(
        self, start_time: Optional[datetime], end_time: Optional[datetime]
    ) -> tuple:
        now = utcnow()
        start = start_time or now
        end = end_time or start + timedelta(hours=2)
        if start.tzinfo is None:
            start = start.replace(tzinfo=now.tzinfo)
        if end.tzinfo is None:
            end = end.replace(tzinfo=now.tzinfo)
        if end <= start:
            raise ServiceError("Время выезда должно быть позже времени въезда", 422)
        if end - start > timedelta(days=30):
            raise ServiceError("Максимальный срок бронирования — 30 дней", 422)
        return start, end

    def list_lots(
        self,
        *,
        address: Optional[str] = None,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        latitude: Optional[float] = None,
        longitude: Optional[float] = None,
        vehicle_type: Optional[str] = None,
    ) -> List[LotOut]:
        start, end = self._interval(start_time, end_time)
        now = utcnow()
        lots = self.parking.list_lots(address)
        result = []
        for lot in lots:
            statuses = self.parking.spot_statuses_for_interval(lot.id, start, end, now)
            total = len(statuses)
            free = sum(1 for status in statuses.values() if status == SpotStatus.FREE)
            if vehicle_type == "ev":
                ev_spots = [spot for zone in lot.zones for spot in zone.spots if spot.spot_type.value == "ev"]
                if not ev_spots:
                    continue
            distance = None
            if latitude is not None and longitude is not None and lot.latitude is not None and lot.longitude is not None:
                distance = _haversine_km(latitude, longitude, lot.latitude, lot.longitude)
            result.append(
                serialize_lot(
                    lot,
                    free_spots=free,
                    total_spots=total,
                    hourly_rate=lot.tariff.base_hourly_rate if lot.tariff else None,
                    distance_km=distance,
                )
            )
        if latitude is not None and longitude is not None:
            result.sort(key=lambda item: (item.distance_km is None, item.distance_km or 0))
        else:
            result.sort(key=lambda item: (-item.free_spots, item.name))
        return result

    def get_lot_map(
        self,
        lot_id: int,
        *,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
    ) -> LotMapOut:
        start, end = self._interval(start_time, end_time)
        lot = self.parking.get_lot(lot_id)
        if not lot:
            raise ServiceError("Парковка не найдена", 404, "lot_not_found")
        now = utcnow()
        statuses = self.parking.spot_statuses_for_interval(lot.id, start, end, now)
        zones = []
        for zone in sorted(lot.zones, key=lambda item: (item.floor, item.name)):
            spots = [
                serialize_spot(spot, statuses.get(spot.id, SpotStatus.FREE))
                for spot in sorted(zone.spots, key=lambda item: (item.row, item.col, item.code))
            ]
            zones.append(
                ZoneOut(
                    id=zone.id,
                    name=zone.name,
                    floor=zone.floor,
                    description=zone.description,
                    spots=spots,
                )
            )
        total = len(statuses)
        free = sum(1 for status in statuses.values() if status == SpotStatus.FREE)
        occupancy = round(1 - free / total, 4) if total else 0.0
        return LotMapOut(
            lot=serialize_lot(
                lot,
                free_spots=free,
                total_spots=total,
                hourly_rate=lot.tariff.base_hourly_rate if lot.tariff else None,
            ),
            zones=zones,
            from_time=start,
            to_time=end,
            occupancy=occupancy,
        )

    def quote(
        self,
        spot_id: int,
        *,
        start_time: datetime,
        end_time: datetime,
        weather: Optional[str] = None,
    ) -> SpotQuoteOut:
        start, end = self._interval(start_time, end_time)
        spot = self.parking.get_spot(spot_id)
        if not spot:
            raise ServiceError("Парковочное место не найдено", 404, "spot_not_found")
        lot = spot.zone.lot
        if not lot.tariff:
            raise ServiceError("Для парковки не настроен тариф", 409, "tariff_missing")
        now = utcnow()
        available = self._is_available(spot, start, end, now)
        occupancy = self.parking.occupancy_for_interval(lot.id, start, end, now)
        price = self.tariffs.quote(
            tariff=lot.tariff,
            spot=spot,
            start_time=start,
            end_time=end,
            pricing_strategy=lot.pricing_strategy,
            occupancy=occupancy,
            weather=weather,
        )
        return SpotQuoteOut(
            spot_id=spot.id,
            spot_code=spot.code,
            lot_id=lot.id,
            duration_minutes=price.duration_minutes,
            base_amount=price.base_amount,
            total_amount=price.total_amount,
            multiplier=price.multiplier,
            currency=price.currency,
            available=available,
        )

    def _is_available(self, spot: ParkingSpot, start: datetime, end: datetime, now: datetime) -> bool:
        if spot.physical_status == SpotStatus.MAINTENANCE or not spot.sensor_online:
            return False
        if spot.physical_status == SpotStatus.OCCUPIED and start <= now <= end:
            return False
        if self.parking.open_session_for_spot(spot.id) and start <= now <= end:
            return False
        return self.parking.overlapping_booking(spot.id, start, end, now) is None

    def list_gates(self, lot_id: int):
        lot = self.parking.get_lot(lot_id)
        if not lot:
            raise ServiceError("Парковка не найдена", 404, "lot_not_found")
        return [serialize_gate(gate) for gate in self.parking.gates_for_lot(lot_id)]

    def set_spot_status(self, spot_id: int, status: str) -> None:
        spot = self.parking.get_spot(spot_id)
        if not spot:
            raise ServiceError("Парковочное место не найдено", 404, "spot_not_found")
        if status == "maintenance":
            if self.parking.open_session_for_spot(spot.id):
                raise ServiceError("Нельзя перевести занятое место на обслуживание", 409)
            spot.physical_status = SpotStatus.MAINTENANCE
        elif status == "occupied":
            spot.physical_status = SpotStatus.OCCUPIED
        else:
            spot.physical_status = SpotStatus.FREE
        self.parking.save(spot)

    # ------------------------------------------------------------- admin CRUD
    def create_lot(self, payload: LotCreate) -> ParkingLot:
        lot = ParkingLot(
            name=payload.name,
            address=payload.address,
            description=payload.description,
            floors=payload.floors,
            latitude=payload.latitude,
            longitude=payload.longitude,
            pricing_strategy=payload.pricing_strategy,
        )
        self.db.add(lot)
        self.db.flush()
        self.db.add(
            Tariff(
                lot_id=lot.id,
                base_hourly_rate=payload.base_hourly_rate,
                overtime_hourly_rate=payload.overtime_hourly_rate,
            )
        )
        self.db.commit()
        self.db.refresh(lot)
        return lot

    def create_zone(self, lot_id: int, payload: ZoneCreate) -> ParkingZone:
        if not self.parking.get_lot(lot_id):
            raise ServiceError("Парковка не найдена", 404, "lot_not_found")
        zone = ParkingZone(
            lot_id=lot_id,
            name=payload.name,
            floor=payload.floor,
            description=payload.description,
        )
        return self.parking.save(zone)

    def create_spot(self, zone_id: int, payload: SpotCreate) -> ParkingSpot:
        zone = self.parking.get_zone(zone_id)
        if not zone:
            raise ServiceError("Зона не найдена", 404, "zone_not_found")
        spot = ParkingSpot(
            zone_id=zone.id,
            code=payload.code,
            spot_type=payload.spot_type,
            price_multiplier=payload.price_multiplier,
            has_charger=payload.has_charger,
            charger_power_kw=payload.charger_power_kw,
            row=payload.row,
            col=payload.col,
        )
        return self.parking.save(spot)

    def update_tariff(self, tariff_id: int, payload: TariffUpdate) -> Tariff:
        tariff = self.db.get(Tariff, tariff_id)
        if not tariff:
            raise ServiceError("Тариф не найден", 404, "tariff_not_found")
        for field, value in payload.model_dump(exclude_unset=True).items():
            setattr(tariff, field, value)
        self.db.add(tariff)
        self.db.commit()
        self.db.refresh(tariff)
        return tariff

    def lot_out(self, lot_id: int) -> LotOut:
        lot = self.parking.get_lot(lot_id)
        if not lot:
            raise ServiceError("Парковка не найдена", 404, "lot_not_found")
        now = utcnow()
        statuses = self.parking.spot_statuses(lot.id, now)
        return serialize_lot(
            lot,
            free_spots=sum(1 for status in statuses.values() if status == SpotStatus.FREE),
            total_spots=len(statuses),
            hourly_rate=lot.tariff.base_hourly_rate if lot.tariff else None,
        )

    # UML operation names retained alongside the richer application methods.
    def checkAvailability(self, spotId: int, dates) -> bool:
        start, end = self._interval(
            getattr(dates, "start_time", None),
            getattr(dates, "end_time", None),
        )
        spot = self.parking.get_spot(spotId)
        return bool(spot and self._is_available(spot, start, end, utcnow()))

    def lockSpotTemporarily(self, spotId: int, minutes: int = 15) -> bool:
        """Preflight for the booking hold; BookingController persists the timed hold."""
        spot = self.parking.get_spot(spotId)
        return bool(spot and minutes > 0 and spot.sensor_online and spot.physical_status != SpotStatus.MAINTENANCE)

    def markSpotOccupied(self, spotId: int) -> None:
        self.set_spot_status(spotId, "occupied")

    def releaseSpot(self, spotId: int) -> None:
        self.set_spot_status(spotId, "free")


# Existing routers and callers use the descriptive service name.
ParkingService = SpotService
