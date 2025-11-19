import enum
import uuid
from sqlalchemy import (
    Column, String, Integer, Float, Boolean, Text, ForeignKey,
    DateTime, JSON, Enum as SQLEnum, Table, func
)
from sqlalchemy.orm import relationship
from app.db.database import Base


# -----------------------------------
# UTIL
# -----------------------------------
def generate_uuid():
    return str(uuid.uuid4())


# -----------------------------------
# USER ROLES & APPLICATION STATUS
# -----------------------------------
class UserRole(enum.Enum):
    USER = "user"
    CREATOR = "creator"
    ADMIN = "admin"


class ApplicationStatus(enum.Enum):
    PENDING = "pending"
    UNDER_REVIEW = "under_review"
    APPROVED = "approved"
    REJECTED = "rejected"


# -----------------------------------
# CORE USER MODEL
# -----------------------------------
class User(Base):
    __tablename__ = "users"

    id = Column(String, primary_key=True, default=generate_uuid, index=True)
    email = Column(String, unique=True, nullable=False, index=True)
    username = Column(String, unique=True, nullable=True, index=True)
    name = Column(String, nullable=True)
    picture = Column(String, nullable=True)
    hashed_password = Column(String, nullable=True)
    provider = Column(String, nullable=False, default="email")
    google_id = Column(String, nullable=True, unique=True, index=True)
    is_verified = Column(Boolean, default=True)
    two_fa_enabled = Column(Boolean, default=False)
    login_attempts = Column(Integer, default=0)
    role = Column(SQLEnum(UserRole), default=UserRole.USER, nullable=False)
    interests = Column(JSON, default=list)

    # Profile fields
    bio = Column(Text, nullable=True)
    location = Column(String, nullable=True)
    website = Column(String, nullable=True)
    phone = Column(String, nullable=True)
    date_of_birth = Column(DateTime(timezone=True), nullable=True)
    is_profile_complete = Column(Boolean, default=False)
    is_profile_public = Column(Boolean, default=True)
    profile_score = Column(Integer, default=0)

    creator_profession = Column(String, nullable=True)
    creator_content_types = Column(JSON, default=list)
    creator_bio = Column(Text, nullable=True)
    creator_category = Column(String, nullable=True)
    creator_experience_years = Column(Integer, nullable=True)
    creator_portfolio_url = Column(String, nullable=True)
    creator_approved_at = Column(DateTime(timezone=True), nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    last_login = Column(DateTime(timezone=True), nullable=True)

    # Relationships
    sessions = relationship("Session", back_populates="user", cascade="all, delete-orphan")
    refresh_tokens = relationship("RefreshToken", back_populates="user", cascade="all, delete-orphan")
    otps = relationship("OTP", back_populates="user", cascade="all, delete-orphan")
    creator_applications = relationship("CreatorApplication", back_populates="user", foreign_keys="CreatorApplication.user_id")


# -----------------------------------
# SESSION + TOKENS + OTP
# -----------------------------------
class Session(Base):
    __tablename__ = "sessions"

    id = Column(String, primary_key=True, default=generate_uuid, index=True)
    session_id = Column(String, unique=True, nullable=False, index=True)
    user_id = Column(String, ForeignKey("users.id"), nullable=False)
    device_info = Column(String, nullable=True)
    ip_address = Column(String, nullable=True)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    last_active = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    user = relationship("User", back_populates="sessions")
    refresh_tokens = relationship("RefreshToken", back_populates="session", cascade="all, delete-orphan")


class RefreshToken(Base):
    __tablename__ = "refresh_tokens"

    id = Column(String, primary_key=True, default=generate_uuid, index=True)
    token_id = Column(String, unique=True, nullable=False, index=True)
    user_id = Column(String, ForeignKey("users.id"), nullable=False)
    session_id = Column(String, ForeignKey("sessions.id"), nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    is_revoked = Column(Boolean, default=False)

    user = relationship("User", back_populates="refresh_tokens")
    session = relationship("Session", back_populates="refresh_tokens")


class OTP(Base):
    __tablename__ = "otps"

    id = Column(String, primary_key=True, default=generate_uuid, index=True)
    user_id = Column(String, ForeignKey("users.id"), nullable=True)
    email = Column(String, nullable=False, index=True)
    otp_code = Column(String, nullable=False)
    otp_type = Column(String, nullable=False)
    attempts = Column(Integer, default=0)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    is_used = Column(Boolean, default=False)

    additional_data = Column(Text, nullable=True)
    user = relationship("User", back_populates="otps")


# -----------------------------------
# CREATOR APPLICATION
# -----------------------------------
class CreatorApplication(Base):
    __tablename__ = "creator_applications"

    id = Column(String, primary_key=True, default=generate_uuid, index=True)
    user_id = Column(String, ForeignKey("users.id"), nullable=False)
    bio = Column(Text, nullable=False)
    category = Column(String, nullable=False)
    experience_years = Column(Integer, nullable=False)
    portfolio_url = Column(String, nullable=True)
    why_creator = Column(Text, nullable=False)
    status = Column(SQLEnum(ApplicationStatus), default=ApplicationStatus.PENDING, nullable=False)

    applied_at = Column(DateTime(timezone=True), server_default=func.now())
    reviewed_at = Column(DateTime(timezone=True), nullable=True)
    reviewed_by = Column(String, ForeignKey("users.id"), nullable=True)
    review_notes = Column(Text, nullable=True)

    user = relationship("User", foreign_keys=[user_id], back_populates="creator_applications")


# -----------------------------------
# MENTORSHIP MODELS
# -----------------------------------

class ServiceType(str, enum.Enum):
    CALL = "call"
    SHORT_TERM = "short_term"
    LONG_TERM = "long_term"


class BookingStatus(enum.Enum):
    PENDING = "pending"
    CONFIRMED = "confirmed"
    CANCELLED = "cancelled"
    COMPLETED = "completed"


mentor_specializations = Table(
    "mentor_specializations",
    Base.metadata,
    Column("mentor_id", ForeignKey("mentors.id"), primary_key=True),
    Column("specialization_id", ForeignKey("specializations.id"), primary_key=True),
)


class Specialization(Base):
    __tablename__ = "specializations"
    id = Column(String, primary_key=True, default=generate_uuid, index=True)
    name = Column(String, unique=True, nullable=False)
    mentors = relationship("Mentor", secondary=mentor_specializations, back_populates="specializations")


class Mentor(Base):
    __tablename__ = "mentors"

    id = Column(String, primary_key=True, default=generate_uuid, index=True)
    name = Column(String, nullable=False)
    bio = Column(Text, nullable=False)
    skills = Column(JSON, default=list)
    experience_years = Column(Integer, nullable=False)
    portfolio_urls = Column(JSON, default=list)
    location = Column(String, nullable=True)
    education = Column(JSON, default=list)
    contributions = Column(JSON, default=list)
    is_active = Column(Boolean, default=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    services = relationship("MentorService", back_populates="mentor", cascade="all, delete-orphan")
    availabilities = relationship("MentorAvailability", back_populates="mentor", cascade="all, delete-orphan")
    bookings = relationship("Booking", back_populates="mentor", cascade="all, delete-orphan")
    specializations = relationship("Specialization", secondary=mentor_specializations, back_populates="mentors")


class MentorService(Base):
    __tablename__ = "mentor_services"

    id = Column(String, primary_key=True, default=generate_uuid, index=True)
    mentor_id = Column(String, ForeignKey("mentors.id", ondelete="CASCADE"), nullable=False)
    service_type = Column(SQLEnum(ServiceType), default=ServiceType.SHORT_TERM, nullable=False)
    price = Column(Float, nullable=False)
    description = Column(Text, nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    mentor = relationship("Mentor", back_populates="services")


class MentorAvailability(Base):
    __tablename__ = "mentor_availabilities"

    id = Column(String, primary_key=True, default=generate_uuid, index=True)
    mentor_id = Column(String, ForeignKey("mentors.id", ondelete="CASCADE"), nullable=False)
    start_time = Column(DateTime(timezone=True), nullable=False)
    end_time = Column(DateTime(timezone=True), nullable=False)
    is_booked = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    mentor = relationship("Mentor", back_populates="availabilities")


class Booking(Base):
    __tablename__ = "bookings"

    id = Column(String, primary_key=True, default=generate_uuid, index=True)
    mentor_id = Column(String, ForeignKey("mentors.id", ondelete="CASCADE"), nullable=False)

    student_id = Column(String, nullable=False)
    student_name = Column(String, nullable=False)
    student_email = Column(String, nullable=True)

    slot_start = Column(DateTime(timezone=True), nullable=False)
    slot_end = Column(DateTime(timezone=True), nullable=False)
    duration_minutes = Column(Integer, default=60)

    status = Column(SQLEnum(BookingStatus), default=BookingStatus.PENDING, nullable=False)

    notes = Column(Text, nullable=True)
    goals_text = Column(Text, nullable=True)
    documents_meta = Column(JSON, nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    booking_goals = relationship("BookingGoal", back_populates="booking", cascade="all, delete-orphan")
    booking_documents = relationship("BookingDocument", back_populates="booking", cascade="all, delete-orphan")

    mentor = relationship("Mentor", back_populates="bookings")


class BookingGoal(Base):
    __tablename__ = "booking_goals"

    id = Column(String, primary_key=True, default=generate_uuid, index=True)
    booking_id = Column(String, ForeignKey("bookings.id", ondelete="CASCADE"), nullable=False)
    goal_text = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    booking = relationship("Booking", back_populates="booking_goals")


class BookingDocument(Base):
    __tablename__ = "booking_documents"

    id = Column(String, primary_key=True, default=generate_uuid, index=True)
    booking_id = Column(String, ForeignKey("bookings.id", ondelete="CASCADE"), nullable=False)
    filename = Column(String, nullable=False)
    file_path = Column(String, nullable=False)
    uploaded_at = Column(DateTime(timezone=True), server_default=func.now())

    booking = relationship("Booking", back_populates="booking_documents")
