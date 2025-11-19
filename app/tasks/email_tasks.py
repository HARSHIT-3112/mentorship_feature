from app.celery import celery_app
from app.db.models.booking import Booking, BookingStatus
from app.db.database import SessionLocal
from app.utils.notifications import send_notification_email
from sqlalchemy.orm import Session
import logging

logger = logging.getLogger(__name__)

@celery_app.task
def send_booking_notification_task(booking_id: str, status: str):
    """
    Celery task to send booking notifications asynchronously.
    """
    db: Session = SessionLocal()
    try:
        booking: Booking = db.query(Booking).filter(Booking.id == booking_id).first()
        if not booking:
            logger.warning(f"Booking not found for notification: {booking_id}")
            return False

        # Convert string status to enum (will raise if invalid)
        try:
            status_enum = BookingStatus(status)
        except ValueError:
            logger.error(f"Invalid booking status provided to email task: {status}")
            return False

        # Context for template
        context = {
            "booking_id": booking.id,
            "mentor_name": booking.mentor.name if booking.mentor else "Mentor",
            "student_name": booking.student.name if booking.student else "Student",
            "booking_date": booking.slot_start.strftime("%Y-%m-%d %H:%M") if booking.slot_start else "TBA",
        }

        # Determine template key
        from app.utils.notifications import NotificationType
        if status_enum == BookingStatus.CONFIRMED:
            template_key = NotificationType.BOOKING_CONFIRMED
        elif status_enum == BookingStatus.CANCELLED:
            template_key = NotificationType.BOOKING_CANCELLED
        elif status_enum == BookingStatus.COMPLETED:
            template_key = NotificationType.BOOKING_COMPLETED
        else:
            logger.info(f"No email template for booking status: {status_enum}")
            return False

        # Send email to student and mentor
        if booking.student and getattr(booking.student, "email", None):
            send_notification_email(booking.student.email, template_key, context)

        if booking.mentor and getattr(booking.mentor, "email", None):
            send_notification_email(booking.mentor.email, template_key, context)

        logger.info(f"Booking notification task executed for booking {booking_id}")
        return True

    except Exception as e:
        logger.exception(f"Failed to send booking notification task for {booking_id}: {e}")
        return False
    finally:
        db.close()
