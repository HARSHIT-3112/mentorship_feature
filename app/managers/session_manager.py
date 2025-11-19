from sqlalchemy.orm import Session
from sqlalchemy import and_, desc
from app.db.models.models import Session as SessionModel, User
from app.utils.auth import TokenUtils
from app.config import settings
from typing import List, Optional
from datetime import datetime, timedelta
import logging

logger = logging.getLogger(__name__)


class SessionManager:
    """Manager class for session-related database operations"""

    def __init__(self, db: Session):
        self.db = db

    def create_session(
        self,
        user_id: str,
        user_agent: str = None,
        ip_address: str = None
    ) -> SessionModel:
        """Create a new session"""

        # Check session limit and remove oldest if necessary
        user_sessions = self.get_active_sessions_by_user(user_id)
        if len(user_sessions) >= settings.MAX_SESSIONS_PER_USER:
            # Remove oldest session
            oldest_session = min(user_sessions, key=lambda x: x.last_active)
            self.invalidate_session(oldest_session.session_id)
            logger.info(f"Session limit exceeded for user {user_id}, removed oldest session: {oldest_session.session_id}")

        # Create new session
        session = SessionModel(
            session_id=TokenUtils.generate_session_id(),
            user_id=user_id,
            device_info=user_agent or "Unknown",
            ip_address=ip_address or "Unknown",
            is_active=True
        )

        self.db.add(session)
        self.db.commit()
        self.db.refresh(session)

        logger.info(f"New session created for user {user_id}: {session.session_id}")
        return session

    def get_session(self, session_id: str) -> Optional[SessionModel]:
        """Get session by session_id"""
        return self.db.query(SessionModel).filter(
            SessionModel.session_id == session_id,
            SessionModel.is_active == True
        ).first()

    def get_session_by_user(self, user_id: str, session_id: str) -> Optional[SessionModel]:
        """Get session by user_id and session_id"""
        return self.db.query(SessionModel).filter(
            SessionModel.user_id == user_id,
            SessionModel.session_id == session_id,
            SessionModel.is_active == True
        ).first()

    def get_active_sessions_by_user(self, user_id: str) -> List[SessionModel]:
        """Get all active sessions for a user"""
        return self.db.query(SessionModel).filter(
            SessionModel.user_id == user_id,
            SessionModel.is_active == True
        ).order_by(desc(SessionModel.last_active)).all()

    def update_session_activity(self, session_id: str) -> bool:
        """Update session last activity timestamp"""
        session = self.get_session(session_id)
        if session:
            session.last_active = datetime.utcnow()
            self.db.commit()
            return True
        return False

    def invalidate_session(self, session_id: str) -> bool:
        """Invalidate a session"""
        session = self.get_session(session_id)
        if session:
            session.is_active = False
            # Also revoke associated refresh tokens
            for refresh_token in session.refresh_tokens:
                refresh_token.is_revoked = True
            self.db.commit()
            logger.info(f"Session invalidated: {session_id}")
            return True
        return False

    def invalidate_user_session(self, user_id: str, session_id: str) -> bool:
        """Invalidate a specific session for a user"""
        session = self.get_session_by_user(user_id, session_id)
        if session:
            session.is_active = False
            # Also revoke associated refresh tokens
            for refresh_token in session.refresh_tokens:
                refresh_token.is_revoked = True
            self.db.commit()
            logger.info(f"User session invalidated: {session_id} for user {user_id}")
            return True
        return False

    def invalidate_all_user_sessions(self, user_id: str) -> int:
        """Invalidate all sessions for a user"""
        sessions = self.get_active_sessions_by_user(user_id)
        count = 0

        for session in sessions:
            session.is_active = False
            # Also revoke associated refresh tokens
            for refresh_token in session.refresh_tokens:
                refresh_token.is_revoked = True
            count += 1

        self.db.commit()
        logger.info(f"All sessions invalidated for user {user_id}, count: {count}")
        return count

    def cleanup_expired_sessions(self) -> int:
        """Clean up expired sessions (older than refresh token expiry)"""
        cutoff_date = datetime.utcnow() - timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS + 1)

        expired_sessions = self.db.query(SessionModel).filter(
            SessionModel.last_active < cutoff_date
        ).all()

        count = 0
        for session in expired_sessions:
            session.is_active = False
            # Also revoke associated refresh tokens
            for refresh_token in session.refresh_tokens:
                refresh_token.is_revoked = True
            count += 1

        if count > 0:
            self.db.commit()
            logger.info(f"Cleaned up {count} expired sessions")

        return count