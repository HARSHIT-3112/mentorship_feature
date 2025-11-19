from sqlalchemy import (
    Column, String, Text, DateTime, Integer, ForeignKey, Enum as SQLEnum
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.db.database import Base
import uuid
from enum import Enum


def generate_uuid():
    return str(uuid.uuid4())


class ApplicationStatus(str, Enum):
    PENDING = "pending"
    UNDER_REVIEW = "under_review"
    APPROVED = "approved"
    REJECTED = "rejected"


class FellowshipStatus(str, Enum):
    OPEN = "open"
    CLOSED = "closed"
    ONGOING = "ongoing"
    COMPLETED = "completed"


class Fellowship(Base):
    __tablename__ = "fellowships"
    id = Column(String, primary_key=True, default=generate_uuid, index=True)
    mentor_id = Column(String, ForeignKey("mentors.id"), nullable=False)
    title = Column(String, nullable=False)
    description = Column(Text, nullable=False)
    status = Column(SQLEnum(FellowshipStatus), default=FellowshipStatus.OPEN)
    start_date = Column(DateTime, nullable=True)
    end_date = Column(DateTime, nullable=True)
    progress = Column(Integer, default=0)  # new field: completion percentage
    notes = Column(Text, default="")       # new field: mentor/admin notes
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    mentor = relationship("Mentor", back_populates="fellowships")
    applications = relationship("FellowshipApplication",
                                back_populates="fellowship")


class FellowshipApplication(Base):
    __tablename__ = "fellowship_applications"
    id = Column(String, primary_key=True, default=generate_uuid)
    fellowship_id = Column(String, ForeignKey("fellowships.id"),
                           nullable=False)
    student_id = Column(String, ForeignKey("students.id"), nullable=False)
    motivation = Column(Text, nullable=True)
    cv_url = Column(String, nullable=True)
    status = Column(SQLEnum(ApplicationStatus),
                    default=ApplicationStatus.PENDING)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    fellowship = relationship("Fellowship", back_populates="applications")
    student = relationship("Student", back_populates="applied_fellowships")
    review = relationship("FellowshipReview", back_populates="application")
