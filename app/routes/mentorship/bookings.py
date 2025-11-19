from fastapi import APIRouter, Depends, HTTPException
from typing import List
from app.schemas.booking import BookingResponse, BookingCreate
from app.services.booking_service import create_booking_async, list_bookings, update_booking_status
from app.dependencies import get_current_user
from app.db.models.models import BookingStatus
from sqlalchemy.orm import Session
from app.db.database import get_db
from app.db.models.models import Booking, BookingStatus


router = APIRouter(prefix="/bookings", tags=["bookings"])


@router.get("/{booking_id}")
def get_booking(booking_id: str, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    booking = db.query(Booking).filter(Booking.id == booking_id).first()
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")
    # only participants or admin can view
    if booking.student_id != current_user.id and booking.mentor_id != current_user.id and getattr(current_user, "role", None) != "admin":
        raise HTTPException(status_code=403, detail="Not authorized")
    return booking


@router.post("/{booking_id}/cancel")
def cancel_booking(booking_id: str, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    booking = db.query(Booking).filter(Booking.id == booking_id).first()
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")
    # Only student who booked or mentor or admin can cancel depending on policy
    if booking.student_id != current_user.id and booking.mentor_id != current_user.id and getattr(current_user, "role", None) != "admin":
        raise HTTPException(status_code=403, detail="Not authorized to cancel this booking")
    if booking.status in [BookingStatus.CANCELLED, BookingStatus.COMPLETED]:
        raise HTTPException(status_code=400, detail="Booking cannot be cancelled")
    booking.status = BookingStatus.CANCELLED
    db.add(booking)
    db.commit()
    # Optionally free slot if using MentorAvailability
    # slot = db.query(MentorAvailability).filter(MentorAvailability.start_time == booking.slot_start, MentorAvailability.mentor_id==booking.mentor_id).first()
    # if slot:
    #     slot.is_booked = False
    #     db.add(slot)
    #     db.commit()
    return booking


@router.post("/", response_model=BookingResponse)
async def create_booking_route(
    request: BookingCreate,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user),
):
    booking = await create_booking_async(db, request, current_user)
    return booking


@router.get("/", response_model=List[BookingResponse])
def list_bookings_route(db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    return list_bookings(db, current_user)


@router.patch("/{booking_id}/status", response_model=BookingResponse)
def change_booking_status(
    booking_id: str,
    status: BookingStatus,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    booking = update_booking_status(db, booking_id, status)
    return booking
