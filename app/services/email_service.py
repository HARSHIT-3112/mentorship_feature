import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from app.config import settings
import logging

logger = logging.getLogger(__name__)


class EmailService:
    """Service class for sending emails (OTP, Welcome, and Custom)."""

    @staticmethod
    async def send_custom_email(email: str, subject: str, html_body: str) -> bool:
        """
        Send a general-purpose HTML email.
        Used by the notification system for booking/fellowship updates.
        """
        try:
            # Skip sending in debug mode (prints instead)
            if settings.DEBUG:
                print(f"\n📧 [DEBUG EMAIL] To: {email}")
                print(f"Subject: {subject}")
                print(f"Body:\n{html_body}\n")
                return True

            if not settings.EMAIL_ADDRESS or not settings.EMAIL_PASSWORD:
                logger.error("Email credentials not configured")
                if settings.DEBUG:
                    logger.info(f"DEBUG - Email to {email} would have been sent here.")
                    return True
                raise Exception("Email service not configured")

            msg = MIMEMultipart()
            msg["From"] = settings.EMAIL_ADDRESS
            msg["To"] = email
            msg["Subject"] = subject
            msg.attach(MIMEText(html_body, "html"))

            # Send email
            with smtplib.SMTP(settings.SMTP_SERVER, settings.SMTP_PORT) as server:
                server.starttls()
                server.login(settings.EMAIL_ADDRESS, settings.EMAIL_PASSWORD)
                server.sendmail(settings.EMAIL_ADDRESS, email, msg.as_string())

            logger.info(f"Custom email sent to {email} (Subject: {subject})")
            return True

        except Exception as e:
            logger.error(f"Custom email sending failed: {e}")
            if settings.DEBUG:
                logger.info(f"DEBUG MODE - Email content for {email}:\n{html_body}")
                return True
            return False


    @staticmethod
    async def send_otp_email(email: str, otp: str, purpose: str = "signup") -> bool:
        """Send OTP email to user"""
        try:
            if not settings.EMAIL_ADDRESS or not settings.EMAIL_PASSWORD:
                logger.error("Email credentials not configured")
                if settings.DEBUG:
                    logger.info(f"DEBUG - OTP for {email}: {otp}")
                    return True
                raise Exception("Email service not configured")

            msg = MIMEMultipart()
            msg["From"] = settings.EMAIL_ADDRESS
            msg["To"] = email

            # Email content based on purpose
            if purpose == "signup":
                msg["Subject"] = "Verify Your Email - Signup"
                body = f"""
                <h2>Email Verification</h2>
                <p>Your verification code is:</p>
                <h3 style="color: #007bff; font-size: 24px; letter-spacing: 2px;">{otp}</h3>
                <p>This code expires in {settings.OTP_EXPIRY_MINUTES} minutes.</p>
                """
            elif purpose == "2fa":
                msg["Subject"] = "Two-Factor Authentication Code"
                body = f"""
                <h2>Two-Factor Authentication</h2>
                <p>Your 2FA login code is:</p>
                <h3 style="color: #007bff; font-size: 24px; letter-spacing: 2px;">{otp}</h3>
                <p>This code expires in {settings.OTP_EXPIRY_MINUTES} minutes.</p>
                """
            elif purpose == "forgot_password":
                msg["Subject"] = "Password Reset Code"
                body = f"""
                <h2>Password Reset</h2>
                <p>Your password reset code is:</p>
                <h3 style="color: #007bff; font-size: 24px; letter-spacing: 2px;">{otp}</h3>
                <p>This code expires in {settings.OTP_EXPIRY_MINUTES} minutes.</p>
                <p><strong>If you didn't request a password reset, please ignore this email.</strong></p>
                """
            else:
                msg["Subject"] = "Verification Code"
                body = f"""
                <h2>Verification Code</h2>
                <p>Your verification code is:</p>
                <h3 style="color: #007bff; font-size: 24px; letter-spacing: 2px;">{otp}</h3>
                <p>This code expires in {settings.OTP_EXPIRY_MINUTES} minutes.</p>
                """

            body += """
            <hr>
            <p style="color: #666; font-size: 12px;">
                If you didn't request this, please ignore this email.<br>
                <em>This is an automated message - please do not reply.</em>
            </p>
            """

            msg.attach(MIMEText(body, "html"))

            # Send email
            with smtplib.SMTP(settings.SMTP_SERVER, settings.SMTP_PORT) as server:
                server.starttls()
                server.login(settings.EMAIL_ADDRESS, settings.EMAIL_PASSWORD)
                server.sendmail(settings.EMAIL_ADDRESS, email, msg.as_string())

            logger.info(f"OTP email sent to {email} for {purpose}")
            return True

        except Exception as e:
            logger.error(f"Email sending failed: {e}")
            if settings.DEBUG:
                logger.info(f"DEBUG - OTP for {email}: {otp}")
                return True
            return False


    @staticmethod
    async def send_welcome_email(email: str, name: str = None) -> bool:
        """Send welcome email to new user"""
        try:
            if not settings.EMAIL_ADDRESS or not settings.EMAIL_PASSWORD:
                logger.error("Email credentials not configured")
                return True if settings.DEBUG else False

            msg = MIMEMultipart()
            msg["From"] = settings.EMAIL_ADDRESS
            msg["To"] = email
            msg["Subject"] = "Welcome to FastAPI Auth!"

            display_name = name or "there"
            body = f"""
            <h2>Welcome {display_name}!</h2>
            <p>Thank you for signing up with FastAPI Auth. Your account has been successfully created.</p>
            <p>You can now enjoy all the features of our platform.</p>
            <hr>
            <p style="color: #666; font-size: 12px;">
                <em>This is an automated message - please do not reply.</em>
            </p>
            """

            msg.attach(MIMEText(body, "html"))

            # Send email
            with smtplib.SMTP(settings.SMTP_SERVER, settings.SMTP_PORT) as server:
                server.starttls()
                server.login(settings.EMAIL_ADDRESS, settings.EMAIL_PASSWORD)
                server.sendmail(settings.EMAIL_ADDRESS, email, msg.as_string())

            logger.info(f"Welcome email sent to {email}")
            return True

        except Exception as e:
            logger.error(f"Welcome email sending failed: {e}")
            return False
