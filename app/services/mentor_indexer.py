"""
Mentor Indexing Service
-----------------------
Indexes mentor profiles into Elasticsearch for search and discovery.
"""

from app.services.es_client import es
from app.db.database import SessionLocal
from app.db.models.models import Mentor
from app.db.models.models import MentorService
from app.db.models.models import MentorAvailability
from sqlalchemy import func
import logging

logger = logging.getLogger(__name__)


def _mentor_doc(mentor, db):
    """Convert a Mentor SQLAlchemy object into an Elasticsearch document."""

    # Fetch related services and availabilities
    services = db.query(MentorService).filter(MentorService.mentor_id == mentor.id).all()
    availabilities = db.query(MentorAvailability).filter(
        MentorAvailability.mentor_id == mentor.id
    ).all()

    # Build Elasticsearch document
    return {
        "id": str(mentor.id),
        "user_id": str(mentor.user_id),
        "name": getattr(mentor.user, "full_name", None),
        "bio": mentor.bio,
        "skills": mentor.skills or [],
        "education": mentor.education or [],
        "contributions": mentor.contributions or [],
        "location": mentor.location,
        "experience_years": mentor.experience_years,
        "specializations": [
            s.name for s in getattr(mentor, "specializations", []) if hasattr(s, "name")
        ],
        "rating": float(getattr(mentor, "average_rating", 0.0) or 0.0),
        "total_sessions": int(getattr(mentor, "completed_sessions_count", 0) or 0),
        "services": [
            {
                "id": str(s.id),
                "type": s.service_type,
                "price": float(s.price),
                "description": s.description,
            }
            for s in services
        ],
        "availability": [
            {
                "start_time": a.start_time.isoformat() if a.start_time else None,
                "end_time": a.end_time.isoformat() if a.end_time else None,
                "is_booked": bool(a.is_booked),
            }
            for a in availabilities
        ],
        "updated_at": (
            mentor.updated_at.isoformat()
            if getattr(mentor, "updated_at", None)
            else None
        ),
    }


def index_mentor_by_id(mentor_id: str):
    """
    Index a single mentor into Elasticsearch.
    Called after mentor creation, update, or admin approval.
    """
    db = SessionLocal()
    try:
        mentor = db.query(Mentor).filter(Mentor.id == mentor_id).first()
        if not mentor:
            logger.warning(f"⚠️ Mentor {mentor_id} not found in DB.")
            return None

        doc = _mentor_doc(mentor, db)
        es.index(index="mentors", id=str(mentor.id), document=doc)
        logger.info(f"✅ Indexed mentor {mentor.id} into Elasticsearch")
        return doc

    except Exception as e:
        logger.error(f"❌ Error indexing mentor {mentor_id}: {e}")
        return None

    finally:
        db.close()


def reindex_all_mentors():
    """
    Reindex all mentors from the database into Elasticsearch.
    Use this for bulk refresh.
    """
    db = SessionLocal()
    count = 0
    try:
        mentors = db.query(Mentor).all()
        for mentor in mentors:
            doc = _mentor_doc(mentor, db)
            es.index(index="mentors", id=str(mentor.id), document=doc)
            count += 1
        logger.info(f"✅ Reindexed {count} mentors successfully.")
    except Exception as e:
        logger.error(f"❌ Failed to reindex mentors: {e}")
    finally:
        db.close()
