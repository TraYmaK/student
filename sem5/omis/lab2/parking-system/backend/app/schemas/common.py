from datetime import datetime

from pydantic import BaseModel, ConfigDict


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class DateRange(BaseModel):
    """Date interval shared by the search and quote flows in the UML model."""

    start_time: datetime
    end_time: datetime
