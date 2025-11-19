# app/schemas/booking.py
from __future__ import annotations
from typing import List, Optional
from datetime import datetime, timezone
from uuid import UUID

from pydantic import BaseModel, Field, ConfigDict, field_validator

# Enums (pydantic-friendly)
from enum import Enum as PyEnum


class BookingStatus(str, PyEnum):
    PENDING = "pending"
    CONFIRMED = "confirmed"
    CANCELLED = "cancelled"


class BookingBase(BaseModel):
    mentor_id: str
    student_id: str
    slot_start: datetime = Field(
        ...,
        description="ISO8601 date-time string. Include timezone or use Z for UTC. e.g. 2025-10-20T10:00:00Z",
    )
    slot_end: datetime = Field(
        ...,
        description="ISO8601 date-time string. Include timezone or use Z for UTC. e.g. 2025-10-20T11:00:00Z",
    )
    duration_minutes: int = Field(60)
    status: BookingStatus = BookingStatus.PENDING
    notes: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class BookingCreate(BookingBase):
    """
    Request body for creating a booking. Validator normalizes incoming
    strings like "2025-10-20T10:00:00Z" to timezone-aware UTC datetimes.
    """

    # Use mode="before" for Pydantic v2 instead of pre=True
    @field_validator("slot_start", "slot_end", mode="before")
    def parse_datetime_allow_strings(cls, v):
        # Accept datetime objects or ISO strings with optional 'Z'
        if v is None:
            return v

        if isinstance(v, datetime):
            dt = v
        elif isinstance(v, str):
            try:
                # allow trailing Z (UTC) by converting to +00:00 for fromisoformat
                dt = datetime.fromisoformat(v.replace("Z", "+00:00"))
            except Exception as e:
                raise ValueError(f"Invalid datetime format: {v}") from e
        else:
            raise ValueError("slot_start/slot_end must be datetime or ISO8601 string")

        # If naive, assume UTC (policy choice) — you can change to reject instead
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)

        # Normalize to UTC
        dt = dt.astimezone(timezone.utc)
        return dt


class BookingResponse(BookingBase):
    id: str
    created_at: datetime
    updated_at: Optional[datetime]
    goals: Optional[str] = None
    # avoid mutable default; use default_factory
    documents: Optional[List["BookingDocumentResponse"]] = Field(default_factory=list)

    model_config = ConfigDict(from_attributes=True)


class BookingGoalBase(BaseModel):
    goal_text: str


class BookingGoalCreate(BookingGoalBase):
    pass


class BookingGoalResponse(BookingGoalBase):
    id: str
    created_at: datetime
    updated_at: Optional[datetime]

    model_config = ConfigDict(from_attributes=True)


class BookingDocumentBase(BaseModel):
    filename: str
    file_path: str  # S3 key


class BookingDocumentResponse(BookingDocumentBase):
    id: str
    uploaded_at: datetime
    presigned_url: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


# Resolve forward refs (Pydantic v2): rebuild models that reference each other
BookingDocumentResponse.model_rebuild()
BookingGoalResponse.model_rebuild()
BookingResponse.model_rebuild()
BookingCreate.model_rebuild()
BookingBase.model_rebuild()
