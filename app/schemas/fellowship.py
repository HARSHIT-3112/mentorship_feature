from pydantic import BaseModel, EmailStr, Field, HttpUrl, ConfigDict
from typing import List, Optional
from datetime import datetime
from app.db.models.fellowship import FellowshipStatus, ApplicationStatus


class FellowshipStatusUpdate(BaseModel):
    status: FellowshipStatus


class FellowshipBase(BaseModel):
    mentor_id: str
    title: str
    description: str
    status: FellowshipStatus = FellowshipStatus.OPEN
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None


class FellowshipCreate(FellowshipBase):
    pass


class FellowshipResponse(FellowshipBase):
    id: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)



class FellowshipApplicationBase(BaseModel):
    fellowship_id: str
    motivation: Optional[str]
    cv_url: Optional[HttpUrl] = None


class FellowshipApplicationCreate(FellowshipApplicationBase):
    pass


class FellowshipApplicationResponse(FellowshipApplicationBase):
    id: str
    student_id: str
    created_at: datetime
    status: ApplicationStatus = ApplicationStatus.PENDING

    model_config = ConfigDict(from_attributes=True)



class FellowshipApplicationDetail(FellowshipApplicationBase):
    id: str
    student_name: Optional[str] = Field(
        None, description="Student full name")
    fellowship_title: Optional[str] = Field(
        None, description="Related fellowship title")
    status: ApplicationStatus
    created_at: datetime
    admin_comment: Optional[str] = None


# --- Status Update Request ---
class ApplicationStatusUpdate(BaseModel):
    status: ApplicationStatus
    admin_comment: Optional[str] = None