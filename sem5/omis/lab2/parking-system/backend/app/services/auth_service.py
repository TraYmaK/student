from typing import List, Optional

from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password, verify_password
from app.models import User, Vehicle
from app.models.enums import Role
from app.repositories.user_repository import UserRepository
from app.schemas.auth import RegisterIn, TokenOut, UserWithVehicles, VehicleIn
from app.schemas.admin import CreateStaffIn, UserAdminOut
from app.services.errors import ServiceError


class AuthService:
    def __init__(self, db: Session):
        self.db = db
        self.users = UserRepository(db)

    def _user_out(self, user: User) -> UserWithVehicles:
        return UserWithVehicles.model_validate(user)

    def register(self, payload: RegisterIn, role: Role = Role.DRIVER) -> TokenOut:
        if self.users.get_by_email(payload.email):
            raise ServiceError("Пользователь с таким email уже существует", 409, "email_taken")
        user = User(
            email=payload.email.lower(),
            full_name=payload.full_name.strip(),
            phone=payload.phone,
            password_hash=hash_password(payload.password),
            role=role,
        )
        self.users.create(user)
        user = self.users.load_with_vehicles(user.id)
        token = create_access_token(str(user.id), user.role.value)
        return TokenOut(access_token=token, user=self._user_out(user))

    def create_staff(self, payload: CreateStaffIn) -> User:
        if payload.role == Role.DRIVER:
            raise ServiceError("Для создания водителя используйте регистрацию", 400)
        if self.users.get_by_email(payload.email):
            raise ServiceError("Пользователь с таким email уже существует", 409, "email_taken")
        user = User(
            email=payload.email.lower(),
            full_name=payload.full_name.strip(),
            phone=payload.phone,
            password_hash=hash_password(payload.password),
            role=payload.role,
        )
        return self.users.create(user)

    def login(self, email: str, password: str) -> TokenOut:
        user = self.users.get_by_email(email)
        if not user or not verify_password(password, user.password_hash):
            raise ServiceError("Неверный email или пароль", 401, "invalid_credentials")
        if not user.is_active:
            raise ServiceError("Учётная запись заблокирована", 403, "user_blocked")
        user = self.users.load_with_vehicles(user.id)
        token = create_access_token(str(user.id), user.role.value)
        return TokenOut(access_token=token, user=self._user_out(user))

    def get_user(self, user_id: int) -> User:
        user = self.users.load_with_vehicles(user_id)
        if not user:
            raise ServiceError("Пользователь не найден", 404, "user_not_found")
        return user

    def add_vehicle(self, user: User, payload: VehicleIn) -> Vehicle:
        if self.users.find_vehicle_by_plate(payload.plate):
            raise ServiceError("Автомобиль с таким госномером уже добавлен", 409, "plate_taken")
        if payload.is_default:
            for vehicle in self.users.vehicles(user.id):
                vehicle.is_default = False
        vehicle = Vehicle(
            user_id=user.id,
            plate=payload.plate,
            brand=payload.brand,
            model=payload.model,
            vehicle_type=payload.vehicle_type,
            is_default=payload.is_default or not self.users.vehicles(user.id),
        )
        return self.users.add_vehicle(vehicle)

    def delete_vehicle(self, user: User, vehicle_id: int) -> None:
        vehicle = self.users.get_vehicle(vehicle_id)
        if not vehicle or vehicle.user_id != user.id:
            raise ServiceError("Автомобиль не найден", 404, "vehicle_not_found")
        self.users.delete_vehicle(vehicle)

    def list_users(self) -> List[UserAdminOut]:
        result = []
        for user in self.users.list():
            result.append(
                UserAdminOut(
                    id=user.id,
                    email=user.email,
                    full_name=user.full_name,
                    phone=user.phone,
                    role=user.role,
                    is_active=user.is_active,
                    created_at=user.created_at,
                    vehicles_count=len(self.users.vehicles(user.id)),
                    bookings_count=len(user.bookings),
                )
            )
        return result

    def set_active(self, user_id: int, is_active: bool) -> User:
        user = self.users.get(user_id)
        if not user:
            raise ServiceError("Пользователь не найден", 404, "user_not_found")
        user.is_active = is_active
        return self.users.save(user)
