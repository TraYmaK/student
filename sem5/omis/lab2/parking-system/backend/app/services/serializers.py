import json
from typing import Optional

from app.models import (
    Booking,
    CorporateContract,
    Gate,
    ParkingLot,
    ParkingSession,
    ParkingSpot,
    Payment,
    Violation,
)
from app.models.enums import SpotStatus
from app.schemas.admin import CorporateContractOut, PaymentOut
from app.schemas.booking import BookingOut, SessionOut
from app.schemas.operator import GateOut, ViolationOut
from app.schemas.parking import LotOut, SpotOut


def _currency(lot: Optional[ParkingLot]) -> str:
    if lot and lot.tariff:
        return lot.tariff.currency
    return "BYN"


def serialize_booking(booking: Booking) -> BookingOut:
    spot = booking.spot
    zone = spot.zone
    lot = zone.lot
    vehicle = booking.vehicle
    vehicle_label = " ".join(part for part in [vehicle.brand, vehicle.model] if part)
    return BookingOut(
        id=booking.id,
        code=booking.code,
        status=booking.status,
        spot_id=spot.id,
        spot_code=spot.code,
        zone_name=zone.name,
        lot_id=lot.id,
        lot_name=lot.name,
        lot_address=lot.address,
        vehicle_id=vehicle.id,
        plate=vehicle.plate,
        vehicle_label=vehicle_label,
        start_time=booking.start_time,
        end_time=booking.end_time,
        hold_expires_at=booking.hold_expires_at,
        base_amount=booking.base_amount,
        total_amount=booking.total_amount,
        paid_amount=booking.paid_amount,
        qr_token=booking.qr_token,
        currency=_currency(lot),
        session_id=booking.session.id if booking.session else None,
        created_at=booking.created_at,
    )


def serialize_session(session: ParkingSession) -> SessionOut:
    spot = session.spot
    lot = spot.zone.lot
    plate = session.plate_snapshot
    if not plate and session.vehicle:
        plate = session.vehicle.plate
    return SessionOut(
        id=session.id,
        booking_id=session.booking_id,
        booking_code=session.booking.code if session.booking else None,
        spot_id=spot.id,
        spot_code=spot.code,
        lot_id=lot.id,
        lot_name=lot.name,
        plate=plate,
        entry_time=session.entry_time,
        exit_time=session.exit_time,
        status=session.status,
        amount=session.amount,
        overtime_amount=session.overtime_amount,
        charging_kwh=session.charging_kwh,
        charging_amount=session.charging_amount,
        payment_status=session.payment_status,
        currency=_currency(lot),
    )


def serialize_lot(
    lot: ParkingLot,
    *,
    free_spots: int = 0,
    total_spots: int = 0,
    hourly_rate: Optional[float] = None,
    distance_km: Optional[float] = None,
) -> LotOut:
    return LotOut(
        id=lot.id,
        name=lot.name,
        address=lot.address,
        description=lot.description,
        floors=lot.floors,
        latitude=lot.latitude,
        longitude=lot.longitude,
        pricing_strategy=lot.pricing_strategy,
        is_active=lot.is_active,
        tariff=lot.tariff,
        total_spots=total_spots,
        free_spots=free_spots,
        hourly_rate=hourly_rate,
        distance_km=distance_km,
    )


def serialize_spot(spot: ParkingSpot, status: SpotStatus) -> SpotOut:
    return SpotOut(
        id=spot.id,
        code=spot.code,
        spot_type=spot.spot_type,
        status=status,
        physical_status=spot.physical_status,
        price_multiplier=spot.price_multiplier,
        has_charger=spot.has_charger,
        charger_power_kw=spot.charger_power_kw,
        sensor_online=spot.sensor_online,
        row=spot.row,
        col=spot.col,
    )


def serialize_gate(gate: Gate) -> GateOut:
    return GateOut(
        id=gate.id,
        name=gate.name,
        direction=gate.direction,
        status=gate.status,
        is_online=gate.is_online,
        last_plate=gate.last_plate,
        last_action_at=gate.last_action_at,
        lot_id=gate.lot_id,
    )


def serialize_violation(violation: Violation) -> ViolationOut:
    return ViolationOut(
        id=violation.id,
        spot_id=violation.spot_id,
        spot_code=violation.spot.code if violation.spot else None,
        session_id=violation.session_id,
        plate=violation.plate,
        violation_type=violation.violation_type,
        description=violation.description,
        fine_amount=violation.fine_amount,
        status=violation.status,
        created_at=violation.created_at,
    )


def serialize_payment(payment: Payment) -> PaymentOut:
    return PaymentOut(
        id=payment.id,
        user_id=payment.user_id,
        booking_id=payment.booking_id,
        session_id=payment.session_id,
        amount=payment.amount,
        payment_type=payment.payment_type,
        status=payment.status,
        provider_ref=payment.provider_ref,
        description=payment.description,
        created_at=payment.created_at,
    )


def serialize_contract(contract: CorporateContract) -> CorporateContractOut:
    try:
        plates = json.loads(contract.allowed_plates or "[]")
    except (TypeError, ValueError):
        plates = []
    return CorporateContractOut(
        id=contract.id,
        organization=contract.organization,
        contact_email=contract.contact_email,
        quota=contract.quota,
        allowed_plates=plates,
        valid_from=contract.valid_from,
        valid_to=contract.valid_to,
        monthly_fee=contract.monthly_fee,
        status=contract.status,
    )
