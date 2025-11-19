from sqlalchemy.orm import Session
from sqlalchemy import and_
from app.db.models.models import OTP, User
from app.utils.auth import OTPUtils
from app.config import settings
from fastapi import HTTPException, status
from typing import Optional
from datetime import datetime, timedelta
import json
import logging

logger = logging.getLogger(__name__)


class OTPManager:
    """Manager class for OTP-related database operations"""

    def __init__(self, db: Session):
        self.db = db

    def create_otp(
        self,
        email: str,
        otp_type: str,
        user_id: str = None
    ) -> tuple[OTP, str]:
        """Create OTP and return OTP object and code"""

        # Clean up existing OTPs of same type for this email
        self.cleanup_user_otps(email, otp_type)

        # Generate OTP code
        otp_code = OTPUtils.generate_otp()
        expires_at = datetime.utcnow() + timedelta(minutes=settings.OTP_EXPIRY_MINUTES)

        # Create OTP record
        otp = OTP(
            user_id=user_id,
            email=email,
            otp_code=otp_code,
            otp_type=otp_type,
            expires_at=expires_at
        )

        self.db.add(otp)
        self.db.commit()
        self.db.refresh(otp)

        logger.info(f"OTP created for {email}, type: {otp_type}")
        return otp, otp_code

    def get_otp(self, email: str, otp_type: str) -> Optional[OTP]:
        """Get active OTP by email and type"""
        return self.db.query(OTP).filter(
            OTP.email == email,
            OTP.otp_type == otp_type,
            OTP.is_used == False,
            OTP.expires_at > datetime.utcnow()
        ).first()

    def verify_otp(self, email: str, otp_code: str, otp_type: str) -> tuple[bool, OTP, dict]:
        """Verify OTP and return result, OTP object, and additional data"""

        otp = self.get_otp(email, otp_type)
        if not otp:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="OTP not found or expired"
            )

        # Check if OTP has expired
        if otp.expires_at < datetime.utcnow():
            self.mark_otp_used(otp)
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="OTP has expired"
            )

        # Check attempts
        if otp.attempts >= settings.MAX_OTP_ATTEMPTS:
            self.mark_otp_used(otp)
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Maximum OTP attempts exceeded"
            )

        # Verify OTP code
        if otp.otp_code != otp_code:
            otp.attempts += 1
            self.db.commit()
            remaining = settings.MAX_OTP_ATTEMPTS - otp.attempts
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid OTP. {remaining} attempts remaining"
            )

        # OTP is valid, mark as used
        self.mark_otp_used(otp)

        # Parse additional data
        additional_data = {}
        if otp.additional_data:
            try:
                additional_data = json.loads(otp.additional_data)
            except json.JSONDecodeError:
                logger.warning(f"Failed to parse additional_data for OTP {otp.id}")

        logger.info(f"OTP verified successfully for {email}, type: {otp_type}")
        return True, otp, additional_data

    def mark_otp_used(self, otp: OTP) -> OTP:
        """Mark OTP as used"""
        otp.is_used = True
        self.db.commit()
        self.db.refresh(otp)
        return otp

    def cleanup_user_otps(self, email: str, otp_type: str = None) -> int:
        """Clean up existing OTPs for user"""
        query = self.db.query(OTP).filter(OTP.email == email)

        if otp_type:
            query = query.filter(OTP.otp_type == otp_type)

        otps = query.all()
        count = 0

        for otp in otps:
            if not otp.is_used:
                otp.is_used = True
                count += 1

        if count > 0:
            self.db.commit()
            logger.info(f"Cleaned up {count} OTPs for {email}")

        return count

    def cleanup_expired_otps(self) -> int:
        """Clean up expired OTPs"""
        expired_otps = self.db.query(OTP).filter(
            OTP.expires_at < datetime.utcnow(),
            OTP.is_used == False
        ).all()

        count = 0
        for otp in expired_otps:
            otp.is_used = True
            count += 1

        if count > 0:
            self.db.commit()
            logger.info(f"Cleaned up {count} expired OTPs")

        return count

    def get_otp_by_id(self, otp_id: str) -> Optional[OTP]:
        """Get OTP by ID"""
        return self.db.query(OTP).filter(OTP.id == otp_id).first()

    def delete_otp(self, otp: OTP) -> bool:
        """Delete OTP record"""
        try:
            self.db.delete(otp)
            self.db.commit()
            return True
        except Exception as e:
            logger.error(f"Error deleting OTP {otp.id}: {e}")
            self.db.rollback()
            return False