import logging
from typing import Any, List

from sqlalchemy.orm import Session
from fastapi import HTTPException
from uuid import uuid4
import asyncio

from app.schemas.booking import BookingCreate
from app.db.models.models import Booking, BookingStatus
from app.db.database import SessionLocal
from app.db.models.models import MentorAvailability
from app.managers.redis_manager import lock_slot, unlock_slot
from datetime import datetime


logger = logging.getLogger(__name__)


async def create_booking_async(db: Session, booking_in: Any, current_user) -> Booking:
    """
    Create a booking atomically using a Redis lock.
    - db: SQLAlchemy Session (sync). MUST be created in the same thread that calls this function.
    - booking_in: object (Pydantic or SimpleNamespace) with at least .slotId (preferred) or .slot_id.
    - current_user: user object with .id
    Returns: SQLAlchemy Booking instance (fully persisted / refreshed).
    NOTE: DB operations are performed synchronously (same thread) to avoid passing Session across threads.
    """
    slot_id = getattr(booking_in, "slotId", None) or getattr(booking_in, "slot_id", None)
    if not slot_id:
        raise HTTPException(status_code=400, detail="slotId is required for atomic booking")

    # Acquire async lock (module symbol so tests can monkeypatch booking_service.lock_slot)
    locked = await lock_slot(slot_id)
    if not locked:
        raise HTTPException(status_code=409, detail="Slot is currently locked by another user")

    try:
        # Synchronous DB operations using the provided Session (must be same-thread session)
        with db.begin():
            slot = db.query(MentorAvailability).filter(MentorAvailability.id == slot_id).first()
            if not slot:
                raise HTTPException(status_code=404, detail="Slot not found")
            if slot.is_booked:
                raise HTTPException(status_code=409, detail="Slot already booked")

            # compute duration (ensure start_time/end_time are datetime objects)
            if not isinstance(slot.start_time, datetime) or not isinstance(slot.end_time, datetime):
                raise HTTPException(status_code=500, detail="Slot times are invalid")

            duration_minutes = int((slot.end_time - slot.start_time).total_seconds() // 60)

            # Create Booking model instance (DB enum accepts Python enum)
            b = Booking(
                id=str(uuid4()),
                mentor_id=slot.mentor_id,
                student_id=current_user.id,
                slot_start=slot.start_time,
                slot_end=slot.end_time,
                duration_minutes=duration_minutes,
                status=BookingStatus.CONFIRMED,  # use DB enum
            )
            db.add(b)

            # mark slot as booked
            slot.is_booked = True
            db.add(slot)
        # Commit happened at context exit. Refresh instance to populate DB defaults.
        db.refresh(b)
        return b
    finally:
        # Always try to release the lock; swallow errors but log in real app
        try:
            await unlock_slot(slot_id)
        except Exception:
            # Replace with logger.warning(...) in your app
            print(f"Warning: unlock_slot failed for slot {slot_id}")

# Optional sync wrapper for tests/scripts that are not running an event loop.
def create_booking_sync(db: Session, booking_in: Any, current_user):
    """
    Synchronous wrapper for create_booking_async.
    Only call this from code that does NOT already have a running event loop.
    """
    import asyncio

    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        # safe to run
        return asyncio.run(create_booking_async(db, booking_in, current_user))
    else:
        raise RuntimeError("create_booking_sync cannot be called when an event loop is running. Await create_booking_async instead.")


def list_bookings(current_user: Any) -> List[Booking]:
    """
    Return bookings for the current user (student). Opens and closes its own DB session.
    """
    db: Session = SessionLocal()
    try:
        bookings = db.query(Booking).filter(Booking.student_id == current_user.id).all()
        return bookings
    finally:
        db.close()


def get_booking_by_id(db: Session, booking_id: str) -> Booking | None:
    """Helper to fetch a booking by id from an existing session."""
    return db.query(Booking).filter(Booking.id == booking_id).first()


def update_booking_status(db: Session, booking_id: str, new_status: BookingStatus) -> Booking:
    """
    Update booking status with validation and enqueue email notification.
    `db` is an active SQLAlchemy Session passed from the caller.
    """
    booking = get_booking_by_id(db, booking_id)
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")

    valid_transitions = {
        BookingStatus.PENDING: [BookingStatus.CONFIRMED, BookingStatus.CANCELLED],
        BookingStatus.CONFIRMED: [BookingStatus.COMPLETED, BookingStatus.CANCELLED],
        BookingStatus.COMPLETED: [],
        BookingStatus.CANCELLED: [],
    }

    if new_status not in valid_transitions.get(booking.status, []):
        raise HTTPException(
            status_code=400,
            detail=f"Invalid transition from {booking.status.value} to {new_status.value}"
        )

    booking.status = new_status
    db.commit()
    db.refresh(booking)

    # Enqueue the email task. Import inside to avoid circular import issues.
    try:
        from app.tasks.email_tasks import send_booking_notification_task
        send_booking_notification_task.delay(booking.id, new_status.value)
        logger.info(f"Enqueued send_booking_notification_task for booking {booking.id} -> {new_status.value}")
    except Exception as e:
        logger.exception(f"Failed to enqueue email notification for booking {booking.id}: {e}")

    return booking
