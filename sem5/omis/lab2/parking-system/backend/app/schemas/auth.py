from datetime import datetime
from typing import List, Optional

from pydantic import EmailStr, Field, field_validator

from app.models.enums import Role, VehicleType
from app.schemas.common import ORMModel


class RegisterIn(ORMModel):
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)
    full_name: str = Field(min_length=2, max_length=255)
    phone: Optional[str] = Field(default=None, max_length=32)


class LoginIn(ORMModel):
    email: EmailStr
    password: str


class UserOut(ORMModel):
    id: int
    email: str
    full_name: str
    phone: Optional[str] = None
    role: Role
    is_active: bool
    created_at: datetime


class VehicleIn(ORMModel):
    plate: str = Field(min_length=3, max_length=16)
    brand: str = Field(min_length=1, max_length=64)
    model: Optional[str] = Field(default=None, max_length=64)
    vehicle_type: VehicleType = VehicleType.CAR
    is_default: bool = False

    @field_validator("plate")
    @classmethod
    def normalize_plate(cls, value: str) -> str:
        return value.strip().upper().replace(" ", "")


class VehicleOut(ORMModel):
    id: int
    plate: str
    brand: str
    model: Optional[str] = None
    vehicle_type: VehicleType
    is_default: bool


class UserWithVehicles(UserOut):
    vehicles: List[VehicleOut] = []


class TokenOut(ORMModel):
    access_token: str
    token_type: str = "bearer"
    user: UserWithVehicles
