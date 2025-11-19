# app/services/mentor_indexer.py
from app.services.es_client import index_doc
from app.db.database import SessionLocal
from app.db.models.models import Mentor, MentorService, MentorAvailability, Specialization
from datetime import datetime

INDEX = "mentors"

def _mentor_doc(mentor, db):
    # collect services and availability
    services = db.query(MentorService).filter(MentorService.mentor_id == mentor.id).all()
    availabilities = db.query(MentorAvailability).filter(MentorAvailability.mentor_id == mentor.id).all()

    return {
        "id": str(mentor.id),
        "user_id": getattr(mentor, "user_id", None),
        "name": mentor.name,
        "bio": mentor.bio,
        "skills": mentor.skills or [],
        "education": mentor.education or [],
        "contributions": mentor.contributions or [],
        "location": mentor.location,
        "experience_years": mentor.experience_years,
        "specializations": [s.name for s in mentor.specializations] if getattr(mentor, "specializations", None) else [],
        "rating": float(getattr(mentor, "rating", 0.0) or 0.0),
        "total_sessions": int(getattr(mentor, "completed_sessions_count", 0) or 0),
        "services": [
            {"id": str(s.id), "type": (s.service_type.name if hasattr(s.service_type, "name") else str(s.service_type)), "price": float(s.price), "description": s.description}
            for s in services
        ],
        "availability": [
            {"start_time": a.start_time.isoformat(), "end_time": a.end_time.isoformat(), "is_booked": bool(a.is_booked)}
            for a in availabilities
        ],
        "updated_at": (mentor.updated_at.isoformat() if getattr(mentor, "updated_at", None) else None),
    }

def index_all():
    db = SessionLocal()
    try:
        mentors = db.query(Mentor).all()
        for m in mentors:
            doc = _mentor_doc(m, db)
            index_doc(INDEX, str(m.id), doc)
            print("Indexed", m.id)
    finally:
        db.close()

def index_one(mentor_id: str):
    db = SessionLocal()
    try:
        mentor = db.query(Mentor).filter(Mentor.id == mentor_id).first()
        if mentor:
            doc = _mentor_doc(mentor, db)
            index_doc(INDEX, str(mentor.id), doc)
            print("Indexed", mentor.id)
    finally:
        db.close()
