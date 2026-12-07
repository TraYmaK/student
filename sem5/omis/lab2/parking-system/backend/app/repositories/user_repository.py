from typing import List, Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.models import User, Vehicle
from app.models.enums import Role


class UserRepository:
    def __init__(self, db: Session):
        self.db = db

    def get(self, user_id: int) -> Optional[User]:
        return self.db.get(User, user_id)

    def get_by_email(self, email: str) -> Optional[User]:
        return self.db.scalar(select(User).where(func.lower(User.email) == email.lower()))

    def create(self, user: User) -> User:
        self.db.add(user)
        self.db.commit()
        self.db.refresh(user)
        return user

    def list(self, role: Optional[Role] = None) -> List[User]:
        stmt = select(User).order_by(User.created_at.desc())
        if role:
            stmt = stmt.where(User.role == role)
        return list(self.db.scalars(stmt))

    def vehicles(self, user_id: int) -> List[Vehicle]:
        return list(
            self.db.scalars(
                select(Vehicle).where(Vehicle.user_id == user_id).order_by(Vehicle.created_at)
            )
        )

    def get_vehicle(self, vehicle_id: int) -> Optional[Vehicle]:
        return self.db.get(Vehicle, vehicle_id)

    def find_vehicle_by_plate(self, plate: str) -> Optional[Vehicle]:
        normalized = plate.strip().upper().replace(" ", "")
        return self.db.scalar(select(Vehicle).where(Vehicle.plate == normalized))

    def add_vehicle(self, vehicle: Vehicle) -> Vehicle:
        self.db.add(vehicle)
        self.db.commit()
        self.db.refresh(vehicle)
        return vehicle

    def delete_vehicle(self, vehicle: Vehicle) -> None:
        self.db.delete(vehicle)
        self.db.commit()

    def save(self, user: User) -> User:
        self.db.add(user)
        self.db.commit()
        self.db.refresh(user)
        return user

    def load_with_vehicles(self, user_id: int) -> Optional[User]:
        return self.db.scalar(
            select(User).options(selectinload(User.vehicles)).where(User.id == user_id)
        )
