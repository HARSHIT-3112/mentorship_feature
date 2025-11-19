# app/routes/mentorship/__init__.py

from fastapi import APIRouter

from .mentors import router as mentors_router
from .mentor_service import router as mentor_service_router
from .availability import router as availability_router
from .bookings import router as bookings_router
from .booking_documents import router as booking_documents_router
from .search import router as search_router
from .realtime import router as realtime_router

router = APIRouter()

router.include_router(mentors_router, prefix="/mentors", tags=["Mentors"])
router.include_router(mentor_service_router, prefix="/services", tags=["Mentor Services"])
router.include_router(availability_router, prefix="/availability", tags=["Availability"])
router.include_router(bookings_router, prefix="/bookings", tags=["Bookings"])
router.include_router(booking_documents_router, prefix="/booking-documents", tags=["Booking Documents"])
router.include_router(search_router, prefix="/search", tags=["Search"])
router.include_router(realtime_router, prefix="/realtime", tags=["Realtime"])

