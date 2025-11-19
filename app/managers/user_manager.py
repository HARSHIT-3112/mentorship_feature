from sqlalchemy.orm import Session
from sqlalchemy import and_, or_
from app.db.models.models import User, UserRole
from app.utils.auth import HashUtils, TokenUtils
from app.schemas.auth import (
    AuthProvider, ProfileUpdateRequest, UsernameUpdateRequest, ProfileCompletionResponse
)
from passlib.context import CryptContext

from fastapi import HTTPException, status
from typing import Optional, List, Dict, Any
from datetime import datetime, date
import logging

logger = logging.getLogger(__name__)


class UserManager:
    """Manager class for user-related database operations"""

    def __init__(self, db: Session):
        self.db = db

    def get_by_email(self, email: str) -> Optional[User]:
        """Get user by email"""
        return self.db.query(User).filter(User.email == email).first()

    def get_by_id(self, user_id: str) -> Optional[User]:
        """Get user by ID"""
        return self.db.query(User).filter(User.id == user_id).first()

    def get_by_username(self, username: str) -> Optional[User]:
        """Get user by username"""
        return self.db.query(User).filter(User.username == username).first()

    def get_by_google_id(self, google_id: str) -> Optional[User]:
        """Get user by Google ID"""
        return self.db.query(User).filter(User.google_id == google_id).first()

    def get_public_users(self, skip: int = 0, limit: int = 50) -> List[User]:
        """Get list of users with public profiles"""
        return self.db.query(User).filter(
            User.is_profile_public == True
        ).offset(skip).limit(limit).all()

    def get_creators(self, skip: int = 0, limit: int = 50) -> List[User]:
        """Get list of approved creators"""
        return self.db.query(User).filter(
            User.role == UserRole.CREATOR,
            User.creator_approved_at.isnot(None)
        ).offset(skip).limit(limit).all()

    def search_users(self, query: str, skip: int = 0, limit: int = 50) -> List[User]:
        """Search users by name, username, or email"""
        search_pattern = f"%{query.lower()}%"
        return self.db.query(User).filter(
            and_(
                User.is_profile_public == True,
                or_(
                    User.name.ilike(search_pattern),
                    User.username.ilike(search_pattern),
                    User.email.ilike(search_pattern)
                )
            )
        ).offset(skip).limit(limit).all()

    def create_user(
        self,
        email: str,
        password: str = None,
        provider: AuthProvider = AuthProvider.EMAIL,
        google_id: str = None,
        name: str = None,
        picture: str = None,
        username: str = None
    ) -> User:
        """Create a new user"""

        # Check if user already exists
        if self.get_by_email(email):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email already registered"
            )

        if username and self.get_by_username(username):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Username already taken"
            )

        if google_id and self.get_by_google_id(google_id):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Google account already linked"
            )

        # ✅ Truncate password if longer than 72 bytes (bcrypt limit)
        if password and len(password.encode("utf-8")) > 72:
            logger.warning(f"Password too long ({len(password)} chars) — truncating to 72 bytes.")
            password = password[:72]

        # Hash password if provided
        hashed_password = HashUtils.hash_password(password) if password else None

        # Create user
        user = User(
            id=TokenUtils.generate_user_id(),
            email=email,
            username=username,
            name=name,
            picture=picture,
            hashed_password=hashed_password,
            provider=provider.value,
            google_id=google_id,
            is_verified=True,
            two_fa_enabled=False,
            login_attempts=0,
            role=UserRole.USER
        )

        self.db.add(user)
        self.db.commit()
        self.db.refresh(user)

        # Check profile completion after creation
        self._update_profile_completion(user)

        logger.info(f"User created: {user.id} ({provider.value})")
        return user

    def update_user(self, user: User, **updates) -> User:
        """Update user fields"""
        print(2)
        for key, value in updates.items():
            if hasattr(user, key):
                setattr(user, key, value)
        print(3)
        user.updated_at = datetime.utcnow()
        self.db.commit()
        self.db.refresh(user)

        # Update profile completion status
        self._update_profile_completion(user)
        print(4)
        return user

    def update_profile(self, user: User, profile_data: ProfileUpdateRequest) -> User:
        """Update user profile"""
        updates = {}

        for field, value in profile_data.dict(exclude_unset=True).items():
            if field == 'date_of_birth' and value:
                # Convert date to datetime
                updates[field] = datetime.combine(value, datetime.min.time())
            elif field == 'username' and value:
                # Just delegate to the dedicated function
                return self.update_username(user, UsernameUpdateRequest(username=value))
            else:
                updates[field] = value

        return self.update_user(user, **updates)

    def update_username(self, user: User, username_data: UsernameUpdateRequest) -> User:
        """Update username with validation"""
        if self.get_by_username(username_data.username):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Username already taken"
            )

        return self.update_user(user, username=username_data.username)

    def verify_password(self, user: User, password: str) -> bool:
        """Verify user password"""
        if not user.hashed_password:
            return False
        return HashUtils.verify_password(password, user.hashed_password)

    def update_password(self, user: User, new_password: str) -> User:
        """Update user password"""
        hashed_password = HashUtils.hash_password(new_password)
        return self.update_user(user, hashed_password=hashed_password, login_attempts=0)

    def increment_login_attempts(self, user: User) -> User:
        """Increment failed login attempts"""
        return self.update_user(user, login_attempts=user.login_attempts + 1)

    def reset_login_attempts(self, user: User) -> User:
        """Reset failed login attempts"""
        return self.update_user(user, login_attempts=0)

    def update_last_login(self, user: User) -> User:
        """Update last login timestamp"""
        return self.update_user(user, last_login=datetime.utcnow())

    def enable_2fa(self, user: User) -> User:
        """Enable 2FA for user"""
        return self.update_user(user, two_fa_enabled=True)

    def disable_2fa(self, user: User) -> User:
        """Disable 2FA for user"""
        return self.update_user(user, two_fa_enabled=False)

    def promote_to_creator(self, user: User) -> User:
        """Promote user to creator role"""
        return self.update_user(
            user,
            role=UserRole.CREATOR,
            creator_approved_at=datetime.utcnow()
        )

    def demote_from_creator(self, user: User) -> User:
        """Demote user from creator role"""
        return self.update_user(
            user,
            role=UserRole.USER,
            creator_approved_at=None,
            creator_bio=None,
            creator_category=None,
            creator_experience_years=None,
            creator_portfolio_url=None
        )

    def promote_to_admin(self, user: User) -> User:
        """Promote user to admin role"""
        return self.update_user(user, role=UserRole.ADMIN)

    def get_profile_completion(self, user: User) -> ProfileCompletionResponse:
        """Get profile completion status"""
        print(7)
        # i will added more in future
        required_fields = ['name', 'bio', 'location']
        optional_fields = ['website', 'phone', 'date_of_birth']

        missing_fields = []
        completed_required = 0
        completed_optional = 0

        # Check required fields
        for field in required_fields:
            value = getattr(user, field, None)
            if not value or (isinstance(value, str) and not value.strip()):
                missing_fields.append(field)
            else:
                completed_required += 1

        # Check optional fields
        for field in optional_fields:
            value = getattr(user, field, None)
            if value and (not isinstance(value, str) or value.strip()):
                completed_optional += 1

        # Calculate completion percentage
        total_fields = len(required_fields) + len(optional_fields)
        completed_fields = completed_required + completed_optional
        completion_percentage = int((completed_fields / total_fields) * 100)

        # Profile is complete if all required fields are filled
        is_complete = len(missing_fields) == 0
        print(8)
        return ProfileCompletionResponse(
            is_complete=is_complete,
            completion_percentage=completion_percentage,
            missing_fields=missing_fields,
            required_fields=required_fields,
            optional_fields=optional_fields
        )

    def _update_profile_completion(self, user: User) -> None:
        """Internal method to update profile completion status"""
        print(5)
        completion = self.get_profile_completion(user)
        if user.is_profile_complete != completion.is_complete:
            user.is_profile_complete = completion.is_complete
            self.db.commit()
        print(6)

    def delete_user(self, user: User) -> bool:
        """Delete user"""
        try:
            self.db.delete(user)
            self.db.commit()
            return True
        except Exception as e:
            logger.error(f"Error deleting user {user.id}: {e}")
            self.db.rollback()
            return False

    def can_apply_for_creator(self, user: User) -> tuple[bool, str]:
        """Check if user can apply for creator status"""
        if user.role != UserRole.USER:
            return False, "Only regular users can apply for creator status"

        if not user.is_profile_complete:
            return False, "Profile must be completed before applying"

        if user.role == UserRole.CREATOR:
            return False, "You are already a creator"
        if user.role == UserRole.ADMIN:
            return False, "Admins cannot apply for creator status"

        return True, "Eligible to apply"