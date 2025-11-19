from __future__ import annotations
from pydantic import BaseModel, EmailStr, ConfigDict
from typing import List, Optional, TYPE_CHECKING
from datetime import datetime
from app.schemas.booking import BookingResponse
from app.schemas.fellowship import FellowshipApplicationResponse


if TYPE_CHECKING:
    from app.schemas.review import ReviewResponse  # only for type hints


class StudentBase(BaseModel):
    user_id: str


class StudentCreate(StudentBase):
    pass


class StudentResponse(StudentBase):
    id: str
    created_at: datetime
    updated_at: Optional[datetime]
    bookings: List[BookingResponse] = []
    reviews: List[ReviewResponse] = []
    applied_fellowships: List[FellowshipApplicationResponse] = []

    model_config = ConfigDict(from_attributes=True)


# --- actual import needed for model_rebuild ---
from app.schemas.review import ReviewResponse
StudentResponse.model_rebuild()