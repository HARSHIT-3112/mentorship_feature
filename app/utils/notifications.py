from app.services.email_service import EmailService
from app.db.models.models import Booking, BookingStatus
from app.db.models.fellowship import Fellowship, FellowshipApplication, ApplicationStatus
from jinja2 import Template
from app.config import settings
import logging

logger = logging.getLogger(__name__)

# --------------------------
# ENUM-LIKE Notification Types
# --------------------------
class NotificationType:
    BOOKING_CONFIRMED = "booking_confirmed"
    BOOKING_CANCELLED = "booking_cancelled"
    BOOKING_COMPLETED = "booking_completed"
    APPLICATION_APPROVED = "application_approved"
    APPLICATION_REJECTED = "application_rejected"
    FELLOWSHIP_STARTED = "fellowship_started"
    FELLOWSHIP_COMPLETED = "fellowship_completed"


# --------------------------
# TEMPLATE REGISTRY
# --------------------------
# Each notification has a subject and HTML body template.
TEMPLATES = {
    NotificationType.BOOKING_CONFIRMED: {
        "subject": "🎉 Booking Confirmed!",
        "body": """
            <h2>Booking Confirmed</h2>
            <p>Hello {{ student_name }},</p>
            <p>Your booking with mentor <strong>{{ mentor_name }}</strong>
            for <strong>{{ booking_date }}</strong> has been confirmed.</p>
            <p>Booking ID: <strong>{{ booking_id }}</strong></p>
            <hr><p style='font-size:12px;color:#777;'>This is an automated message, please do not reply.</p>
        """
    },
    NotificationType.BOOKING_CANCELLED: {
        "subject": "⚠️ Booking Cancelled",
        "body": """
            <h2>Booking Cancelled</h2>
            <p>Dear {{ student_name }},</p>
            <p>Unfortunately, your booking with mentor <strong>{{ mentor_name }}</strong>
            on <strong>{{ booking_date }}</strong> has been cancelled.</p>
            <p>Booking ID: {{ booking_id }}</p>
        """
    },
    NotificationType.APPLICATION_APPROVED: {
        "subject": "✅ Fellowship Application Approved",
        "body": """
            <h2>Congratulations {{ student_name }}!</h2>
            <p>Your application for the <strong>{{ fellowship_title }}</strong> fellowship has been approved.</p>
            <p>The fellowship will start on {{ start_date }}.</p>
        """
    },
    NotificationType.APPLICATION_REJECTED: {
        "subject": "❌ Fellowship Application Rejected",
        "body": """
            <h2>Hello {{ student_name }},</h2>
            <p>We appreciate your interest in <strong>{{ fellowship_title }}</strong>.</p>
            <p>Unfortunately, your application has not been selected this time.</p>
            <p>Keep improving and try again in the future!</p>
        """
    },
}


# --------------------------
# TEMPLATE RENDERER
# --------------------------
def render_notification(template_key: str, context: dict):
    """
    Render a template with given context data.
    """
    try:
        template_data = TEMPLATES.get(template_key)
        if not template_data:
            raise ValueError(f"No template found for key: {template_key}")

        subject = Template(template_data["subject"]).render(**context)
        body = Template(template_data["body"]).render(**context)
        return subject, body
    except Exception as e:
        logger.error(f"Failed to render notification template: {e}")
        return "Notification", f"<p>{context}</p>"


# --------------------------
# EMAIL + NOTIFICATION SENDER
# --------------------------
async def send_notification_email(email: str, template_key: str, context: dict):
    """
    Send an email using our EmailService and rendered template.
    """
    subject, body = render_notification(template_key, context)

    if settings.DEBUG:
        print(f"📧 [DEBUG EMAIL] → To: {email}")
        print(f"Subject: {subject}")
        print(f"Body:\n{body}\n")
        return True

    return await EmailService.send_custom_email(email, subject, body)


# --------------------------
# BOOKING NOTIFICATIONS
# --------------------------
async def send_booking_notification(booking: Booking, status: BookingStatus):
    """Notify both student and mentor when booking status changes"""
    mentor_email = booking.mentor.email if booking.mentor else None
    student_email = booking.student.email if booking.student else None

    if not (mentor_email and student_email):
        logger.warning(f"Booking {booking.id} has missing participant emails")
        return

    context = {
        "booking_id": booking.id,
        "mentor_name": booking.mentor.name,
        "student_name": booking.student.name,
        "booking_date": booking.start_time.strftime("%Y-%m-%d %H:%M"),
    }

    if status == BookingStatus.CONFIRMED:
        template_key = NotificationType.BOOKING_CONFIRMED
    elif status == BookingStatus.CANCELLED:
        template_key = NotificationType.BOOKING_CANCELLED
    elif status == BookingStatus.COMPLETED:
        template_key = NotificationType.BOOKING_COMPLETED
    else:
        logger.info(f"No email template for booking status: {status}")
        return

    # Send to both mentor and student
    await send_notification_email(student_email, template_key, context)
    await send_notification_email(mentor_email, template_key, context)


# --------------------------
# FELLOWSHIP APPLICATION NOTIFICATIONS
# --------------------------
async def send_application_status_notification(application: FellowshipApplication):
    """Notify student when their application status changes"""
    student_email = application.student.email if application.student else None
    if not student_email:
        return

    context = {
        "student_name": application.student.name,
        "fellowship_title": application.fellowship.title,
        "start_date": str(application.fellowship.start_date.date()) if application.fellowship.start_date else "TBA",
    }

    if application.status == ApplicationStatus.APPROVED:
        template_key = NotificationType.APPLICATION_APPROVED
    elif application.status == ApplicationStatus.REJECTED:
        template_key = NotificationType.APPLICATION_REJECTED
    else:
        return

    await send_notification_email(student_email, template_key, context)
