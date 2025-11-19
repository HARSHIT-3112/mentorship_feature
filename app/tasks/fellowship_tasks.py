from app.celery import celery_app
from app.db.database import SessionLocal
from app.db.models.fellowship import FellowshipApplication, ApplicationStatus, Fellowship
from app.utils.notifications import send_notification_email
from sqlalchemy.orm import Session
import logging


logger = logging.getLogger(__name__)


@celery_app.task
def send_fellowship_application_notification(application_id: str, status: str):
    """
    Celery task to notify student when application status changes.
    """
    db: Session = SessionLocal()
    try:
        app: FellowshipApplication = db.query(FellowshipApplication).filter(
            FellowshipApplication.id == application_id
        ).first()

        if not app:
            logger.warning(f"FellowshipApplication not found: {application_id}")
            return

        # Context for email
        context = {
            "student_name": app.student.user.name if app.student else "Student",
            "fellowship_title": app.fellowship.title if app.fellowship else "Fellowship",
            "status": status,
        }

        # Send email to student
        if app.student and app.student.user.email:
            send_notification_email(
                recipient_email=app.student.user.email,
                template_key=f"fellowship_{status.lower()}",
                context=context
            )

        logger.info(f"Notification sent for application {application_id} with status {status}")

    except Exception as e:
        logger.error(f"Failed to send fellowship notification: {e}")
    finally:
        db.close()

@celery_app.task
def send_fellowship_status_update_notification(fellowship_id: str, new_status: str):
    """
    Notify students or mentor when fellowship status changes.
    """
    db: Session = SessionLocal()
    try:
        fellowship = db.query(Fellowship).filter_by(id=fellowship_id).first()
        if not fellowship:
            return

        context = {
            "fellowship_title": fellowship.title,
            "new_status": new_status,
            "mentor_name": fellowship.mentor.name if fellowship.mentor else "Mentor",
        }

        # Notify all applicants
        for app in fellowship.applications:
            if app.student and app.student.user.email:
                send_notification_email(
                    recipient_email=app.student.user.email,
                    template_key=f"fellowship_status_{new_status.lower()}",
                    context=context
                )

        # Optionally notify mentor
        if fellowship.mentor and fellowship.mentor.email:
            send_notification_email(
                recipient_email=fellowship.mentor.email,
                template_key=f"fellowship_status_{new_status.lower()}",
                context=context
            )

    finally:
        db.close()