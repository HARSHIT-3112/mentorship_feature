from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from datetime import datetime, timedelta
from typing import Optional, List
from dateutil import parser as dateparser

from app.db.models.models import MentorAvailability
from app.schemas.availability import AvailabilityCreate, AvailabilityResponse
from app.managers.redis_manager import lock_slot, unlock_slot, check_lock_ttl
from app.db.database import get_db
from app.dependencies import get_current_user


router = APIRouter(prefix="/availability", tags=["Availability"])


# GET /availability?mentor_id=&from=&to=
@router.get("/", response_model=List[dict])
def list_availability(
    mentor_id: Optional[str] = Query(None, alias="mentor_id"),
    from_dt: Optional[str] = Query(None, alias="from"),
    to_dt: Optional[str] = Query(None, alias="to"),
    db: Session = Depends(get_db)
):
    q = db.query(MentorAvailability)
    if mentor_id:
        q = q.filter(MentorAvailability.mentor_id == mentor_id)
    if from_dt:
        try:
            f = dateparser.parse(from_dt)
            q = q.filter(MentorAvailability.end_time >= f)
        except Exception:
            raise HTTPException(status_code=400, detail="Invalid 'from' datetime")
    if to_dt:
        try:
            t = dateparser.parse(to_dt)
            q = q.filter(MentorAvailability.start_time <= t)
        except Exception:
            raise HTTPException(status_code=400, detail="Invalid 'to' datetime")
    q = q.order_by(MentorAvailability.start_time)
    slots = q.all()
    return [{
        "id": s.id,
        "mentor_id": s.mentor_id,
        "startTime": s.start_time,
        "endTime": s.end_time,
        "isBooked": bool(s.is_booked)
    } for s in slots]


# DELETE /availability/{slot_id}
@router.delete("/{slot_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_availability(slot_id: str, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    slot = db.query(MentorAvailability).filter(MentorAvailability.id == slot_id).first()
    if not slot:
        raise HTTPException(status_code=404, detail="Slot not found")
    # owner or admin
    if current_user.id != slot.mentor_id and getattr(current_user, "role", None) != "admin":
        raise HTTPException(status_code=403, detail="Not allowed")
    if slot.is_booked:
        raise HTTPException(status_code=409, detail="Cannot delete a booked slot")
    db.delete(slot)
    db.commit()
    return None


# GET /availability/{slot_id}/lock-status
@router.get("/{slot_id}/lock-status")
async def lock_status(slot_id: str):
    """
    Returns lock TTL info for the slot.
    """
    ttl = await check_lock_ttl(slot_id)
    if ttl is None:
        return {"locked": False}
    return {"locked": True, "ttl_seconds": ttl}


# ----------------- Cruds ----------------

async def create_availability(
    db: Session,
    mentor_id: str,
    data: AvailabilityCreate):
    """Create new availability slot for a mentor."""

    # 1️⃣ Validate sharp start time
    if (data.start_time.minute != 0 or data.start_time.second != 0
        or data.start_time.microsecond != 0):
        raise HTTPException(
            status_code=400,
            detail="Start time must be on the hour (e.g., 11:00, 12:00)."
        )

    # 2️⃣ Validate 1-hour duration
    if data.end_time - data.start_time != timedelta(hours=1):
        raise HTTPException(status_code=400,
                            detail="Session duration must be exactly 1 hour.")

    # 3️⃣ Check for overlapping slots for the same mentor
    overlap = db.query(MentorAvailability).filter(
        MentorAvailability.mentor_id == mentor_id,
        MentorAvailability.start_time < data.end_time,
        MentorAvailability.end_time > data.start_time
    ).first()

    if overlap:
        raise HTTPException(status_code=400,
                            detail="This slot overlaps with an existing slot.")

    # 4️⃣ Create the slot
    slot = MentorAvailability(
        mentor_id=mentor_id,
        start_time=data.start_time,
        end_time=data.end_time
    )
    db.add(slot)
    db.commit()
    db.refresh(slot)
    return slot


async def reserve_slot(db: Session, slot_id: str):
    """Temporarily lock slot using Redis before final booking."""
    slot = db.query(MentorAvailability).filter_by(
        id=slot_id, is_booked=False).first()
    if not slot:
        return None  # Slot not found or already booked

    # Try Redis lock
    locked = await lock_slot(slot_id)
    if not locked:
        return None  # Someone else already locked this slot

    return slot


async def finalize_booking(db: Session, slot_id: str):
    """Confirm booking, mark slot as booked and unlock in Redis."""
    slot = db.query(MentorAvailability).filter_by(id=slot_id).first()
    if slot:
        slot.is_booked = True
        db.commit()
        await unlock_slot(slot_id)
        return slot
    return None



# --------------- Routes --------------

@router.post("/", response_model=AvailabilityResponse)
async def create_mentor_availability(
    data: AvailabilityCreate,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Mentor creates an availability slot."""

    # Find the mentor record for this user
    from app.db.models.models import Mentor  # Import locally to avoid circular imports

    mentor = db.query(Mentor).filter(Mentor.user_id == current_user.id).first()
    if not mentor:
        raise HTTPException(status_code=400, detail="Current user is not a mentor")

    # Use the mentor.id instead of the user.id
    return await create_availability(db, mentor.id, data)


@router.post("/{slot_id}/confirm")
async def confirm_booking(slot_id: str, db: Session = Depends(get_db)):
    """Finalize a booking and mark the slot as booked."""
    slot = await finalize_booking(db, slot_id)
    if not slot:
        raise HTTPException(status_code=404, detail="Slot not found")
    return {"message": "Booking confirmed", "slot_id": slot_id}


@router.post("/{slot_id}/lock")
async def lock_slot_endpoint(slot_id: str, db: Session = Depends(get_db)):
    """Temporarily lock a mentor slot to avoid double-booking."""

    # 1️⃣ Fetch the slot from the database
    slot = db.query(MentorAvailability).filter(MentorAvailability.id == slot_id).first()
    if not slot:
        raise HTTPException(status_code=404, detail="Slot not found")

    # 2️⃣ Check if already booked
    if slot.is_booked:
        raise HTTPException(status_code=400, detail="Slot already booked")

    # 3️⃣ Try Redis lock
    success = await lock_slot(str(slot_id))
    if not success:
        raise HTTPException(status_code=409, detail="Slot is already locked")

    return {"message": "Slot locked", "slot_id": slot_id}