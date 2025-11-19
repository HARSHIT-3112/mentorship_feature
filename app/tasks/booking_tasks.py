from app.celery import celery_app
from app.db.database import SessionLocal
from app.db.models.booking import Booking
import logging


logger = logging.getLogger(__name__)

@celery_app.task
def notify_booking_status_change(booking_id: str, status: str):
    """
    Celery task to locate booking and enqueue the actual email notification task.
    Avoids module-level DB sessions and circular imports by importing the email task
    inside the function.
    """
    db = SessionLocal()
    try:
        booking = db.query(Booking).filter(Booking.id == booking_id).first()
        if not booking:
            logger.warning(f"notify_booking_status_change: booking not found: {booking_id}")
            return

        # Import the email sending task here to avoid circular imports
        from app.tasks.email_tasks import send_booking_notification_task

        # Enqueue the email task (async)
        send_booking_notification_task.delay(booking_id, status)

        logger.info(f"Enqueued email notification for booking {booking_id} status {status}")
    except Exception as e:
        logger.exception(f"Error in notify_booking_status_change for booking {booking_id}: {e}")
    finally:
        db.close()
