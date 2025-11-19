# app/services/slot_lock.py
from fastapi import HTTPException
from datetime import datetime
from app.services.redis_client import redis_client
from app.db.database import SessionLocal
from app.db.models import MentorAvailability, Booking
import uuid


# -----------------------------
# Redis Lock Utilities
# -----------------------------
def acquire_lock(key: str, ttl: int = 15):
    """Acquire lock in Redis. Returns token if acquired, else None."""
    token = str(uuid.uuid4())
    ok = redis_client.set(key, token, nx=True, ex=ttl)
    return token if ok else None


def release_lock(key: str, token: str):
    """Release Redis lock (only if same token matches)."""
    script = """
    if redis.call("get", KEYS[1]) == ARGV[1] then
        return redis.call("del", KEYS[1])
    else
        return 0
    end
    """
    redis_client.eval(script, 1, key, token)


# -----------------------------
# Core Slot Booking Logic
# -----------------------------
def book_slot(
    mentor_id: str,
    availability_id: str,
    student_id: str,
    student_name: str,
    slot_start,
    slot_end
):
    lock_key = f"slot_lock:{availability_id}"

    # 1) Acquire Redis lock
    token = acquire_lock(lock_key, ttl=15)
    if not token:
        raise HTTPException(
            status_code=409, 
            detail="Slot is currently being booked by another user. Try again."
        )

    db = SessionLocal()

    try:
        # 2) Fetch slot from DB
        slot = (
            db.query(MentorAvailability)
            .filter(
                MentorAvailability.id == availability_id,
                MentorAvailability.mentor_id == mentor_id
            )
            .first()
        )

        if not slot:
            raise HTTPException(status_code=404, detail="Slot not found")

        if slot.is_booked:
            raise HTTPException(status_code=400, detail="Slot already booked")

        # 3) Create Booking
        booking = Booking(
            mentor_id=mentor_id,
            student_id=student_id,
            student_name=student_name,
            slot_start=slot_start,
            slot_end=slot_end,
            duration_minutes=int((slot_end - slot_start).total_seconds() / 60),
        )

        slot.is_booked = True

        db.add(booking)
        db.add(slot)
        db.commit()
        db.refresh(booking)

        return booking

    finally:
        db.close()
        release_lock(lock_key, token)
