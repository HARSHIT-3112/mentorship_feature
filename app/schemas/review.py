from __future__ import annotations  
from pydantic import BaseModel, EmailStr, Field, ConfigDict
from typing import List, Optional, Dict
from datetime import datetime
from enum import Enum
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from app.schemas.student import StudentResponse


class ReviewBase(BaseModel):
    mentor_id: str
    student_id: str
    rating: int = Field(..., ge=1, le=5)
    comment: Optional[str] = None


class ReviewCreate(ReviewBase):
    pass


class ReviewResponse(ReviewBase):
    id: str
    created_at: datetime
    studentSummary: Optional["StudentResponse"]

    model_config = ConfigDict(from_attributes=True)



class RatingsSummary(BaseModel):
    average: Optional[float]
    count: int
    breakdown: Dict[str, int]


from app.schemas.student import StudentResponse
if TYPE_CHECKING:
    ReviewResponse.model_rebuild()