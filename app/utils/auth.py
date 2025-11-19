from passlib.context import CryptContext
import secrets
import hashlib
import uuid
import random
import string
from app.config import settings
import logging


logger = logging.getLogger(__name__)

# single shared context
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

class HashUtils:
    """Utility class for password hashing and verification."""
    @staticmethod
    def _truncate_to_bcrypt_limit(value: str) -> str:
        """Return a string truncated to bcrypt's 72-byte limit (preserving UTF-8)."""
        if value is None:
            return value
        encoded = value.encode("utf-8")
        if len(encoded) > 72:
            logger.warning(f"[HashUtils] input encoded length {len(encoded)} >72 — truncating to 72 bytes.")
            encoded = encoded[:72]
            # decode with ignore to avoid slicing in the middle of multi-byte char
            return encoded.decode("utf-8", errors="ignore")
        return value

    @staticmethod
    def hash_password(password: str) -> str:
        if not password:
            raise ValueError("Password cannot be empty")
        safe = HashUtils._truncate_to_bcrypt_limit(password)
        return pwd_context.hash(safe)

    @staticmethod
    def verify_password(plain_password: str, hashed_password: str) -> bool:
        if not plain_password:
            return False
        # truncate the incoming plain password the same way before verifying
        safe = HashUtils._truncate_to_bcrypt_limit(plain_password)
        return pwd_context.verify(safe, hashed_password)


class TokenUtils:
    """Utility class for token generation"""

    @staticmethod
    def generate_user_id() -> str:
        """Generate a unique user ID"""
        return str(uuid.uuid4())

    @staticmethod
    def generate_session_id() -> str:
        """Generate a secure session ID"""
        return secrets.token_urlsafe(32)

    @staticmethod
    def generate_token_id() -> str:
        """Generate a unique token ID"""
        return str(uuid.uuid4())

    @staticmethod
    def generate_state() -> str:
        """Generate OAuth state parameter"""
        return secrets.token_urlsafe(32)


class OTPUtils:
    """Utility class for OTP generation"""

    @staticmethod
    def generate_otp() -> str:
        """Generate a random OTP"""
        if settings.DEBUG:
            return "000000"  # bypass OTP for testing

        return ''.join(
            random.SystemRandom().choices(
                string.digits,
                k=settings.OTP_LENGTH
            )
        )

    @staticmethod
    def hash_identifier(identifier: str) -> str:
        """Hash an identifier for storage keys"""
        return hashlib.sha256(identifier.encode()).hexdigest()[:16]