from sqlalchemy.orm import Session
from sqlalchemy import and_
from app.db.models.models import RefreshToken, Session as SessionModel
from app.utils.auth import TokenUtils
from app.config import settings
from jose import JWTError, jwt, ExpiredSignatureError
from fastapi import HTTPException, status
from typing import Optional, Dict, Any
from datetime import datetime, timedelta
import logging

logger = logging.getLogger(__name__)


class TokenManager:
    """Manager class for JWT token operations"""

    def __init__(self, db: Session):
        self.db = db

    def create_access_token(self, data: dict, session_id: str = None) -> str:
        """Create JWT access token"""
        to_encode = data.copy()
        expire = datetime.utcnow() + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
        to_encode.update({
            "exp": expire,
            "type": "access",
            "session_id": session_id
        })
        return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)

    def create_refresh_token(self, user_id: str, session_id: str) -> str:
        """Create JWT refresh token and store in database"""
        token_id = TokenUtils.generate_token_id()
        expire = datetime.utcnow() + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)

        # Store refresh token in database
        refresh_token = RefreshToken(
            token_id=token_id,
            user_id=user_id,
            session_id=session_id,
            expires_at=expire
        )

        self.db.add(refresh_token)
        self.db.commit()
        self.db.refresh(refresh_token)

        # Create JWT payload
        payload = {
            "sub": user_id,
            "token_id": token_id,
            "session_id": session_id,
            "exp": expire,
            "type": "refresh"
        }

        return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)

    def verify_token(self, token: str, token_type: str = "access") -> Dict[str, Any]:
        """Verify JWT token"""
        try:
            payload = jwt.decode(
                token,
                settings.SECRET_KEY,
                algorithms=[settings.ALGORITHM],
                options={"verify_exp": True}
            )

            if payload.get("type") != token_type:
                raise JWTError("Invalid token type")

            return payload

        except ExpiredSignatureError:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token expired",
                headers={"WWW-Authenticate": "Bearer"},
            )
        except JWTError:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token",
                headers={"WWW-Authenticate": "Bearer"},
            )

    def get_refresh_token(self, token_id: str) -> Optional[RefreshToken]:
        """Get refresh token from database"""
        return self.db.query(RefreshToken).filter(
            RefreshToken.token_id == token_id,
            RefreshToken.is_revoked == False
        ).first()

    def revoke_refresh_token(self, token_id: str) -> bool:
        """Revoke refresh token"""
        refresh_token = self.get_refresh_token(token_id)
        if refresh_token:
            refresh_token.is_revoked = True
            self.db.commit()
            logger.info(f"Refresh token revoked: {token_id}")
            return True
        return False

    def revoke_user_refresh_tokens(self, user_id: str) -> int:
        """Revoke all refresh tokens for a user"""
        refresh_tokens = self.db.query(RefreshToken).filter(
            RefreshToken.user_id == user_id,
            RefreshToken.is_revoked == False
        ).all()

        count = 0
        for token in refresh_tokens:
            token.is_revoked = True
            count += 1

        if count > 0:
            self.db.commit()
            logger.info(f"Revoked {count} refresh tokens for user {user_id}")

        return count

    def cleanup_expired_refresh_tokens(self) -> int:
        """Clean up expired refresh tokens"""
        expired_tokens = self.db.query(RefreshToken).filter(
            RefreshToken.expires_at < datetime.utcnow()
        ).all()

        count = 0
        for token in expired_tokens:
            if not token.is_revoked:
                token.is_revoked = True
                count += 1

        if count > 0:
            self.db.commit()
            logger.info(f"Cleaned up {count} expired refresh tokens")

        return count

    def validate_refresh_token(self, token: str) -> tuple[RefreshToken, Dict[str, Any]]:
        """Validate refresh token and return token data and payload"""
        # Verify JWT
        payload = self.verify_token(token, "refresh")
        token_id = payload.get("token_id")

        if not token_id:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid refresh token"
            )

        # Get token from database
        refresh_token = self.get_refresh_token(token_id)
        if not refresh_token:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid refresh token"
            )

        # Check expiry
        if refresh_token.expires_at < datetime.utcnow():
            self.revoke_refresh_token(token_id)
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Refresh token expired"
            )

        return refresh_token, payload