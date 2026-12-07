"""Adapters from persisted ORM rows to the data-class names in the UML PDF."""

from app.models import (
    Booking,
    CorporateContract,
    ParkingSpot,
    Tariff,
    User,
)
from app.models.uml_data import (
    BookingData,
    CorporateContractData,
    ElectricParkingSpotData,
    ParkingSpotData,
    TariffData,
    UserData,
)


class UMLDataMapper:
    @staticmethod
    def user_data(user: User) -> UserData:
        return UserData(
            userId=user.id,
            fullName=user.full_name,
            phone=user.phone or "",
            email=user.email,
            role=user.role.value,
        )

    @staticmethod
    def parking_spot_data(spot: ParkingSpot) -> ParkingSpotData:
        return ParkingSpotData(
            spotId=spot.id,
            spotNumber=spot.code,
            zoneType=spot.spot_type.value,
            isOccupied=spot.physical_status.value == "occupied",
        )

    @staticmethod
    def electric_spot_data(spot: ParkingSpot) -> ElectricParkingSpotData:
        return ElectricParkingSpotData(
            spotId=spot.id,
            spotNumber=spot.code,
            zoneType=spot.spot_type.value,
            isOccupied=spot.physical_status.value == "occupied",
            chargerPowerKW=float(spot.charger_power_kw or 0),
        )

    @staticmethod
    def booking_data(booking: Booking) -> BookingData:
        return BookingData(
            bookingId=booking.id,
            vehiclePlate=booking.vehicle.plate,
            startTime=booking.start_time,
            endTime=booking.end_time,
            cost=float(booking.total_amount),
            status=booking.status.value,
        )

    @staticmethod
    def tariff_data(tariff: Tariff) -> TariffData:
        return TariffData(
            tariffId=tariff.id,
            name=tariff.name,
            baseHourlyRate=float(tariff.base_hourly_rate),
            penaltyRate=float(tariff.overtime_hourly_rate),
        )

    @staticmethod
    def corporate_contract_data(contract: CorporateContract) -> CorporateContractData:
        return CorporateContractData(
            contractId=contract.id,
            companyName=contract.organization,
            inn="",
            quotaCount=contract.quota,
            startDate=contract.valid_from,
            endDate=contract.valid_to,
        )
