from sqlalchemy import Column, String, ForeignKey, Text
from app.db.database import Base
from sqlalchemy.orm import relationship
from app.db.models.models import generate_uuid

class FellowshipReview(Base):
    __tablename__ = "fellowship_reviews"

    id = Column(String, primary_key=True)
    application_id = Column(String, ForeignKey("fellowship_applications.id"), nullable=False)
    admin_id = Column(String, ForeignKey("users.id"), nullable=False)
    comment = Column(Text, nullable=True)

    application = relationship("FellowshipApplication", back_populates="review")
    admin = relationship("User")


class AdminReview(Base):
    __tablename__ = "admin_reviews"

    id = Column(String, primary_key=True, default=generate_uuid)
    application_id = Column(String, ForeignKey("fellowship_applications.id"), nullable=False)
    admin_id = Column(String, ForeignKey("users.id"), nullable=False)
    comment = Column(Text, nullable=True)

    # Relations
    application = relationship("FellowshipApplication", back_populates="review")
    admin = relationship("User")