from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models import User
from app.schemas.auth import (
    LoginIn,
    RegisterIn,
    TokenOut,
    UserWithVehicles,
    VehicleIn,
    VehicleOut,
)
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=TokenOut, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterIn, db: Session = Depends(get_db)):
    return AuthService(db).register(payload)


@router.post("/login", response_model=TokenOut)
def login(payload: LoginIn, db: Session = Depends(get_db)):
    return AuthService(db).login(payload.email, payload.password)


@router.get("/me", response_model=UserWithVehicles)
def me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return AuthService(db).get_user(user.id)


@router.post("/me/vehicles", response_model=VehicleOut, status_code=status.HTTP_201_CREATED)
def add_vehicle(
    payload: VehicleIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return AuthService(db).add_vehicle(user, payload)


@router.delete("/me/vehicles/{vehicle_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_vehicle(
    vehicle_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    AuthService(db).delete_vehicle(user, vehicle_id)
