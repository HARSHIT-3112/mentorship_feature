from pydantic import BaseModel, EmailStr, field_validator, Field, ConfigDict
from typing import Optional, List
from datetime import datetime, date
from enum import Enum


class AuthProvider(str, Enum):
    EMAIL = "email"
    GOOGLE = "google"


class UserRole(str, Enum):
    USER = "user"
    CREATOR = "creator"
    ADMIN = "admin"

    @classmethod
    def _missing_(cls, value):
        """Handle case-insensitive lookup for Enum"""
        if isinstance(value, str):
            normalized = value.strip().lower()
            for member in cls:
                if member.value == normalized:
                    return member
        return None


class ApplicationStatus(Enum):
    PENDING = "pending"
    UNDER_REVIEW = "under_review"
    APPROVED = "approved"
    REJECTED = "rejected"


    @classmethod
    def _missing_(cls, value):
        """Handle case-insensitive lookup for Enum"""
        if isinstance(value, str):
            normalized = value.strip().lower()
            for member in cls:
                if member.value == normalized:
                    return member
        return None


# Auth schemas (existing)
class SignupRequest(BaseModel):
    email: EmailStr
    password: str


class VerifyOTPRequest(BaseModel):
    email: EmailStr
    otp: str
    password: str

    @field_validator('otp')
    @classmethod
    def validate_otp(cls, v):
        if not v.isdigit() or len(v) != 6:
            raise ValueError(f"OTP must be 6 digits")
        return v


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    email: EmailStr
    otp: str
    new_password: str

    @field_validator('otp')
    @classmethod
    def validate_otp(cls, v):
        if not v.isdigit() or len(v) != 6:
            raise ValueError(f"OTP must be 6 digits")
        return v


class Enable2FARequest(BaseModel):
    password: str


class Verify2FARequest(BaseModel):
    email: EmailStr
    otp: str


class Disable2FARequest(BaseModel):
    password: str


class RefreshTokenRequest(BaseModel):
    refresh_token: str


class APIResponse(BaseModel):
    success: bool
    message: str
    data: Optional[dict] = None


# Profile schemas
class ProfileUpdateRequest(BaseModel):
    username: Optional[str] = None
    name: Optional[str] = None
    picture: Optional[str] = None
    bio: Optional[str] = None
    location: Optional[str] = None
    website: Optional[str] = None
    phone: Optional[str] = None
    date_of_birth: Optional[datetime] = None
    interests: Optional[List[str]] = None

    @field_validator('website')
    @classmethod
    def validate_website(cls, v):
        if v and not (v.startswith('http://') or v.startswith('https://')):
            v = 'https://' + v
        return v


class UsernameUpdateRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=30, pattern=r'^[a-zA-Z0-9_]+$')


class UserProfileResponse(BaseModel):
    user_id: str
    username: Optional[str]
    name: Optional[str]
    email: str
    picture: Optional[str]
    provider: str
    role: UserRole
    bio: Optional[str]
    location: Optional[str]
    website: Optional[str]
    phone: Optional[str]
    date_of_birth: Optional[datetime]
    is_profile_complete: bool
    is_profile_public: bool
    created_at: datetime
    last_login: Optional[datetime]
    interests: List[str] = []

    # Creator fields (if applicable)
    creator_bio: Optional[str]
    creator_category: Optional[str]
    creator_experience_years: Optional[int]
    creator_portfolio_url: Optional[str]
    creator_approved_at: Optional[datetime]

    model_config = ConfigDict(from_attributes=True)



class PublicUserProfileResponse(BaseModel):
    user_id: str
    username: Optional[str]
    name: Optional[str]
    picture: Optional[str]
    role: UserRole
    bio: Optional[str]
    location: Optional[str]
    website: Optional[str]
    is_profile_complete: bool
    created_at: datetime

    # Creator fields (if applicable)
    creator_bio: Optional[str]
    creator_category: Optional[str]
    creator_experience_years: Optional[int]
    creator_portfolio_url: Optional[str]
    creator_approved_at: Optional[datetime]

    model_config = ConfigDict(from_attributes=True)


class UserResponse(BaseModel):
    user_id: str
    email: str
    name: Optional[str]
    username: Optional[str]
    picture: Optional[str]
    provider: str
    role: UserRole
    is_verified: bool
    two_fa_enabled: bool
    is_profile_complete: bool
    created_at: datetime
    last_login: Optional[datetime]

    model_config = ConfigDict(from_attributes=True)



# Creator Application schemas
class CreatorApplicationRequest(BaseModel):
    bio: str = Field(..., min_length=100, max_length=2000)
    category: str = Field(..., min_length=2, max_length=50)
    experience_years: int = Field(..., ge=0, le=50)
    portfolio_url: Optional[str] = Field(None, max_length=200)
    why_creator: str = Field(..., min_length=50, max_length=1000)

    @field_validator('portfolio_url')
    @classmethod
    def validate_portfolio_url(cls, v):
        if v and not (v.startswith('http://') or v.startswith('https://')):
            v = 'https://' + v
        return v


class CreatorApplicationResponse(BaseModel):
    id: str
    user_id: str
    bio: str
    category: str
    experience_years: int
    portfolio_url: Optional[str]
    why_creator: str
    status: ApplicationStatus
    applied_at: datetime
    reviewed_at: Optional[datetime]
    reviewed_by: Optional[str]
    review_notes: Optional[str]

    # User info
    user_name: Optional[str] = None
    user_email: Optional[str] = None
    user_username: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)



class ReviewApplicationRequest(BaseModel):
    status: ApplicationStatus = Field(..., description="approved or rejected")
    review_notes: Optional[str] = Field(None, max_length=1000)

    # normalize case BEFORE validation
    @field_validator("status")
    @classmethod
    def normalize_status(cls, v):
        if isinstance(v, str):
            return v.lower()
        return v

    @field_validator('status')
    @classmethod
    def validate_status(cls, v):
        if v == ApplicationStatus.PENDING:
            raise ValueError("Status must be either approved or rejected")
        return v


# Session schemas
class SessionResponse(BaseModel):
    session_id: str
    device_info: Optional[str]
    ip_address: Optional[str]
    is_active: bool
    created_at: datetime
    last_active: datetime
    is_current: bool = False

    model_config = ConfigDict(from_attributes=True)



# User listing schemas
class UserListResponse(BaseModel):
    user_id: str
    username: Optional[str]
    name: Optional[str]
    picture: Optional[str]
    role: UserRole
    is_profile_complete: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)



class ProfileCompletionResponse(BaseModel):
    is_complete: bool
    completion_percentage: int
    missing_fields: List[str]
    required_fields: List[str]
    optional_fields: List[str]



class CurrentUserDTO(BaseModel):
    id: str
    email: str | None = None

    model_config = ConfigDict(from_attributes=True)