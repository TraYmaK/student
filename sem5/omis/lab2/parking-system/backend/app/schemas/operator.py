from datetime import datetime
from typing import List, Optional

from pydantic import Field

from app.models.enums import GateDirection, GateStatus, ViolationStatus
from app.schemas.booking import SessionOut
from app.schemas.common import ORMModel


class GateOut(ORMModel):
    id: int
    name: str
    direction: GateDirection
    status: GateStatus
    is_online: bool
    last_plate: Optional[str] = None
    last_action_at: Optional[datetime] = None
    lot_id: int


class GateCommand(ORMModel):
    action: str = Field(pattern="^(open|close)$")


class SpotStatusUpdate(ORMModel):
    status: str = Field(pattern="^(free|maintenance)$")


class ViolationCreate(ORMModel):
    spot_id: Optional[int] = None
    session_id: Optional[int] = None
    plate: Optional[str] = None
    violation_type: str
    description: Optional[str] = None
    fine_amount: float = 0.0


class ViolationOut(ORMModel):
    id: int
    spot_id: Optional[int] = None
    spot_code: Optional[str] = None
    session_id: Optional[int] = None
    plate: Optional[str] = None
    violation_type: str
    description: Optional[str] = None
    fine_amount: float
    status: ViolationStatus
    created_at: datetime


class SpotCounts(ORMModel):
    total: int
    free: int
    occupied: int
    reserved: int
    maintenance: int


class OperatorOverview(ORMModel):
    lot_id: int
    lot_name: str
    gates: List[GateOut]
    spot_counts: SpotCounts
    occupancy: float
    active_sessions: List[SessionOut]
    violations: List[ViolationOut]
