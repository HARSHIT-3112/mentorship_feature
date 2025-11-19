from pydantic import BaseModel, EmailStr, Field, ConfigDict
from typing import List, Optional
from datetime import datetime
from enum import Enum

from app.db.models.models import ServiceType


# ---------- User (public) schema ----------
class UserPublic(BaseModel):
    """
    Public view of a User exposed in nested responses.
    Do NOT include sensitive fields like hashed_password, refresh tokens, etc.
    """
    id: str
    email: str
    username: Optional[str] = None
    name: Optional[str] = None
    picture: Optional[str] = None
    role: Optional[str] = None
    is_profile_complete: Optional[bool] = None
    bio: Optional[str] = None
    location: Optional[str] = None
    creator_profession: Optional[str] = None
    creator_category: Optional[str] = None
    profile_score: Optional[int] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class SpecializationBase(BaseModel):
    name: str


class SpecializationCreate(SpecializationBase):
    pass


class SpecializationResponse(SpecializationBase):
    id: str

    model_config = ConfigDict(from_attributes=True)


class EducationItem(BaseModel):
    degree: str
    institution: str
    year: Optional[int] = None


class ContributionItem(BaseModel):
    project: str
    description: Optional[str] = None
    link: Optional[str] = None


class MentorBase(BaseModel):
    bio: str
    skills: List[str] = []
    experience_years: int
    portfolio_urls: List[str] = Field(default_factory=list)
    location: Optional[str] = None
    education: List[EducationItem] = []       # ✅ JSON structure
    contributions: List[ContributionItem] = [] # ✅ JSON structure

class MentorCreate(MentorBase):
    specialization_ids: List[str] = []


class MentorResponse(MentorBase):
    id: str
    created_at: datetime
    updated_at: datetime

    # Just added
    completed_sessions_count: Optional[int] = 0  # ✅ counts the number of completed sessions
    user: UserPublic
    services: List["MentorServiceResponse"] = Field(default_factory=list)  # nested services
    specializations: List[SpecializationResponse] = []


    model_config = ConfigDict(from_attributes=True)


class MentorUpdate(BaseModel):
    bio: Optional[str] = None
    skills: Optional[List[str]] = None
    experience_years: Optional[int] = None
    portfolio_urls: Optional[List[str]] = None
    location: Optional[str] = None
    services: List["MentorServiceResponse"] = Field(default_factory=list)


# ---------- MentorService Schemas ----------
class MentorServiceBase(BaseModel):
    service_type: ServiceType
    price: int
    description: Optional[str] = None


class MentorServiceCreate(MentorServiceBase):
    pass


class MentorServiceUpdate(BaseModel):
    service_type: Optional[ServiceType] = None
    price: Optional[int] = None
    description: Optional[str] = None


class MentorServiceResponse(MentorServiceBase):
    mentor_id: str
    id: str
    created_at: datetime
    updated_at: Optional[datetime]

    model_config = ConfigDict(from_attributes=True)




MentorUpdate.model_rebuild()
MentorResponse.model_rebuild()