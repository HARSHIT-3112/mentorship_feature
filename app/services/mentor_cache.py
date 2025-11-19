# app/services/mentor_cache.py
import json
from app.services.redis_client import cache_get, cache_set
from app.db.database import SessionLocal
from app.db.models.models import Mentor

CACHE_PREFIX = "mentor:"

def get_mentor_cached(mentor_id: str):
    key = f"{CACHE_PREFIX}{mentor_id}"
    raw = cache_get(key)
    if raw:
        return json.loads(raw)
    db = SessionLocal()
    try:
        m = db.query(Mentor).filter(Mentor.id == mentor_id).first()
        if not m:
            return None
        doc = {
            "id": m.id,
            "name": m.name,
            "bio": m.bio,
            "skills": m.skills,
            "location": m.location,
            "experience_years": m.experience_years,
        }
        cache_set(key, json.dumps(doc), ttl=300)
        return doc
    finally:
        db.close()
