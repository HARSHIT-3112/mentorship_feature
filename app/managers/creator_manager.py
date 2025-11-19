from sqlalchemy.orm import Session, joinedload
from sqlalchemy import desc
from app.db.models.models import CreatorApplication, User, ApplicationStatus
from app.schemas.auth import (
    CreatorApplicationRequest, ReviewApplicationRequest, ApplicationStatus as Schema_ApplicationStatus
)
from app.utils.auth import TokenUtils
from fastapi import HTTPException, status
from typing import Optional, List
from datetime import datetime
import logging
from app.db.models.models import User, UserRole
from typing import Union

logger = logging.getLogger(__name__)

from app.schemas.auth import (
    APIResponse,
    CreatorApplicationResponse,
    ReviewApplicationRequest,
    ApplicationStatus as Schema_ApplicationStatus,
    UserResponse
)


class CreatorApplicationManager:
    """Manager class for creator application operations"""

    def __init__(self, db: Session):
        self.db = db

    def create_application(self, user_id: str, application_data: CreatorApplicationRequest) -> CreatorApplication:
        """Create a new creator application"""
        # Check if user has a pending application
        existing_pending = self.get_pending_application_by_user(user_id)
        if existing_pending:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="You already have a pending application"
            )

        # Create new application
        application = CreatorApplication(
            id=TokenUtils.generate_user_id(),
            user_id=user_id,
            bio=application_data.bio,
            category=application_data.category,
            experience_years=application_data.experience_years,
            portfolio_url=application_data.portfolio_url,
            why_creator=application_data.why_creator,
            status=ApplicationStatus.PENDING
        )

        self.db.add(application)
        self.db.commit()
        self.db.refresh(application)

        logger.info(f"Creator application created: {application.id} for user {user_id}")
        return application

    def get_application_by_id(self, application_id: str) -> Optional[CreatorApplication]:
        """Get application by ID with user details"""
        query = self.db.query(CreatorApplication).options(
            joinedload(CreatorApplication.user),
            joinedload(CreatorApplication.reviewer)
        ).filter(CreatorApplication.id == application_id)

        result = query.first()
        return result

    def get_pending_application_by_user(self, user_id: str) -> Optional[CreatorApplication]:
        """Get pending application by user ID"""
        return self.db.query(CreatorApplication).filter(
            CreatorApplication.user_id == user_id,
            CreatorApplication.status == ApplicationStatus.PENDING
        ).first()

    def get_user_latest_application(self, user_id: str) -> Optional[CreatorApplication]:
        """Get user's latest application"""
        return self.db.query(CreatorApplication).filter(
            CreatorApplication.user_id == user_id
        ).order_by(desc(CreatorApplication.applied_at)).first()

    def get_user_applications(self, user_id: str) -> List[CreatorApplication]:
        """Get all applications by user"""
        return self.db.query(CreatorApplication).filter(
            CreatorApplication.user_id == user_id
        ).order_by(desc(CreatorApplication.applied_at)).all()

    def get_all_applications(
        self,
        status: Optional[ApplicationStatus] = None,
        skip: int = 0,
        limit: int = 50
    ) -> List[CreatorApplication]:
        """Get all applications with optional status filter"""
        query = self.db.query(CreatorApplication).options(
            joinedload(CreatorApplication.user),
            joinedload(CreatorApplication.reviewer)
        )

        if status:
            query = query.filter(CreatorApplication.status == status)

        return query.order_by(desc(CreatorApplication.applied_at)).offset(skip).limit(limit).all()

    def get_pending_applications(self, skip: int = 0, limit: int = 50) -> List[CreatorApplication]:
        """Get all pending applications"""
        return self.get_all_applications(ApplicationStatus.PENDING, skip, limit)

    def _coerce_status(self, value: Union[str, Schema_ApplicationStatus, ApplicationStatus]):
        """Accept strings in any case or enum instances and return ApplicationStatus enum."""
        # If it's already DB enum
        try:
            if isinstance(value, ApplicationStatus):
                return value
        except Exception:
            pass

        # Schema enum -> get value
        if isinstance(value, Schema_ApplicationStatus):
            val = value.value if hasattr(value, "value") else str(value)
        else:
            val = str(value)

        val_stripped = val.strip()

        # Try direct constructor (works if DB enum is str-subclass Enum)
        try:
            return ApplicationStatus(val_stripped)
        except Exception:
            pass

        # Try name-based access (value -> NAME)
        try:
            return ApplicationStatus[val_stripped.upper()]
        except Exception:
            pass

        # Try matching by lowercased value
        for member in ApplicationStatus:
            if member.value.lower() == val_stripped.lower():
                return member

        raise ValueError(f"Invalid status value: {value!r}")

    def review_application(self, application_id: str, reviewer_id: str, review_data: ReviewApplicationRequest) -> CreatorApplication:
        application = self.get_application_by_id(application_id)
        if not application:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found")

        # Ensure currently pending
        try:
            current_status_enum = self._coerce_status(application.status)
        except Exception:
            current_status_enum = None

        if current_status_enum is not None:
            if current_status_enum != ApplicationStatus.PENDING:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Application has already been reviewed")
        else:
            if str(application.status).strip().lower() != str(ApplicationStatus.PENDING.value).strip().lower():
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Application has already been reviewed")

        # Normalize incoming status to DB enum
        try:
            status_enum = self._coerce_status(review_data.status)
        except ValueError as e:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

        if status_enum == ApplicationStatus.PENDING:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Status must be either approved or rejected")

        try:
            # assign application.status (try enum, fallback to value if needed)
            try:
                application.status = status_enum
            except Exception:
                application.status = status_enum.value

            application.reviewed_at = datetime.utcnow()
            application.reviewed_by = reviewer_id
            application.review_notes = review_data.review_notes

            if status_enum == ApplicationStatus.APPROVED:
                user = application.user
                if user:
                    # update user directly
                    try:
                        user.role = UserRole.CREATOR
                    except Exception:
                        try:
                            user.role = UserRole.CREATOR.value
                        except Exception:
                            user.role = "creator"

                    user.creator_bio = application.bio
                    user.creator_category = application.category
                    user.creator_experience_years = application.experience_years
                    user.creator_portfolio_url = application.portfolio_url
                    user.creator_approved_at = datetime.utcnow()
                    user.updated_at = datetime.utcnow()

            # commit both application and user updates as a single transaction
            self.db.commit()
            self.db.refresh(application)
            if application.user:
                self.db.refresh(application.user)

            logger.info(f"Application {application_id} reviewed by {reviewer_id}: {status_enum}")
            return application

        except HTTPException:
            raise
        except Exception as e:
            logger.exception(f"Failed to review application {application_id}: {e}")
            self.db.rollback()
            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to review application")

    def delete_application(self, application_id: str) -> bool:
        """Delete an application"""
        application = self.get_application_by_id(application_id)
        if not application:
            return False

        try:
            self.db.delete(application)
            self.db.commit()
            logger.info(f"Application deleted: {application_id}")
            return True
        except Exception as e:
            logger.error(f"Error deleting application {application_id}: {e}")
            self.db.rollback()
            return False

    def get_application_stats(self) -> dict:
        """Get application statistics"""
        total_applications = self.db.query(CreatorApplication).count()
        pending_applications = self.db.query(CreatorApplication).filter(
            CreatorApplication.status == ApplicationStatus.PENDING
        ).count()
        approved_applications = self.db.query(CreatorApplication).filter(
            CreatorApplication.status == ApplicationStatus.APPROVED
        ).count()
        rejected_applications = self.db.query(CreatorApplication).filter(
            CreatorApplication.status == ApplicationStatus.REJECTED
        ).count()

        return {
            "total_applications": total_applications,
            "pending_applications": pending_applications,
            "approved_applications": approved_applications,
            "rejected_applications": rejected_applications
        }

    def can_user_apply(self, user_id: str) -> tuple[bool, str]:
        """Check if user can apply for creator status"""
        # Get user
        user = self.db.query(User).filter(User.id == user_id).first()
        if not user:
            return False, "User not found"

        # Check user role
        if user.role.value != "user":
            return False, "Only regular users can apply for creator status"

        # Check profile completion
        if not user.is_profile_complete:
            return False, "Profile must be completed before applying"

        # Check for existing applications
        latest_application = self.get_user_latest_application(user_id)
        if latest_application:
            if latest_application.status == ApplicationStatus.PENDING:
                return False, "You already have a pending application"
            elif latest_application.status == ApplicationStatus.APPROVED:
                return False, "You are already a creator"

        return True, "Eligible to apply"

    def get_applications_by_status(self, status: ApplicationStatus, skip: int = 0, limit: int = 50) -> List[CreatorApplication]:
        """Get applications filtered by status"""
        return self.db.query(CreatorApplication).options(
            joinedload(CreatorApplication.user),
            joinedload(CreatorApplication.reviewer)
        ).filter(
            CreatorApplication.status == status
        ).order_by(desc(CreatorApplication.applied_at)).offset(skip).limit(limit).all()

    def get_applications_by_category(self, category: str, skip: int = 0, limit: int = 50) -> List[CreatorApplication]:
        """Get applications filtered by category"""
        return self.db.query(CreatorApplication).options(
            joinedload(CreatorApplication.user),
            joinedload(CreatorApplication.reviewer)
        ).filter(
            CreatorApplication.category.ilike(f"%{category}%")
        ).order_by(desc(CreatorApplication.applied_at)).offset(skip).limit(limit).all()

    def get_applications_by_reviewer(self, reviewer_id: str, skip: int = 0, limit: int = 50) -> List[CreatorApplication]:
        """Get applications reviewed by a specific admin"""
        return self.db.query(CreatorApplication).options(
            joinedload(CreatorApplication.user),
            joinedload(CreatorApplication.reviewer)
        ).filter(
            CreatorApplication.reviewed_by == reviewer_id
        ).order_by(desc(CreatorApplication.reviewed_at)).offset(skip).limit(limit).all()

    def get_application_categories(self) -> List[str]:
        """Get unique categories from all applications"""
        categories = self.db.query(CreatorApplication.category).filter(
            CreatorApplication.category.isnot(None)
        ).distinct().all()

        category_list = [cat[0] for cat in categories if cat[0]]
        category_list.sort()
        return category_list

    def search_applications(self, search_term: str, skip: int = 0, limit: int = 50) -> List[CreatorApplication]:
        """Search applications by bio, category, or why_creator content"""
        search_pattern = f"%{search_term.lower()}%"

        return self.db.query(CreatorApplication).options(
            joinedload(CreatorApplication.user),
            joinedload(CreatorApplication.reviewer)
        ).filter(
            or_(
                CreatorApplication.bio.ilike(search_pattern),
                CreatorApplication.category.ilike(search_pattern),
                CreatorApplication.why_creator.ilike(search_pattern)
            )
        ).order_by(desc(CreatorApplication.applied_at)).offset(skip).limit(limit).all()

    def get_monthly_application_stats(self, year: int, month: int) -> dict:
        """Get application statistics for a specific month"""
        from datetime import datetime, timedelta
        from calendar import monthrange

        # Get start and end of month
        start_date = datetime(year, month, 1)
        _, last_day = monthrange(year, month)
        end_date = datetime(year, month, last_day, 23, 59, 59)

        # Get applications in date range
        applications = self.db.query(CreatorApplication).filter(
            CreatorApplication.applied_at >= start_date,
            CreatorApplication.applied_at <= end_date
        ).all()

        # Count by status
        stats = {
            "total": len(applications),
            "pending": sum(1 for app in applications if app.status == ApplicationStatus.PENDING),
            "approved": sum(1 for app in applications if app.status == ApplicationStatus.APPROVED),
            "rejected": sum(1 for app in applications if app.status == ApplicationStatus.REJECTED),
            "month": month,
            "year": year
        }

        return stats

    def bulk_update_application_status(
        self, application_ids: List[str],
        new_status: ApplicationStatus,
        reviewer_id: str,
        review_notes: str = None
    ) -> int:
        """Bulk update multiple applications status"""
        updated_count = 0

        for app_id in application_ids:
            try:
                application = self.get_application_by_id(app_id)
                if application and application.status == ApplicationStatus.PENDING:
                    application.status = new_status
                    application.reviewed_at = datetime.utcnow()
                    application.reviewed_by = reviewer_id
                    if review_notes:
                        application.review_notes = review_notes

                    # ✅ If approved, update user role
                    if new_status == ApplicationStatus.APPROVED:
                        user = application.user
                        if user:
                            from managers.user_manager import UserManager
                            user_manager = UserManager(self.db)
                            user_manager.update_user(
                                user,
                                role=UserRole.CREATOR,   # 🔥 FIXED
                                creator_bio=application.bio,
                                creator_category=application.category,
                                creator_experience_years=application.experience_years,
                                creator_portfolio_url=application.portfolio_url,
                                creator_approved_at=datetime.utcnow()
                            )

                    updated_count += 1
            except Exception as e:
                logger.error(f"Error updating application {app_id}: {e}")
                continue

        if updated_count > 0:
            self.db.commit()
            logger.info(f"Bulk updated {updated_count} applications to {new_status.value}")

        return updated_count
        """Bulk update multiple applications status"""
        updated_count = 0

        for app_id in application_ids:
            try:
                application = self.get_application_by_id(app_id)
                if application and application.status == ApplicationStatus.PENDING:
                    application.status = new_status
                    application.reviewed_at = datetime.utcnow()
                    application.reviewed_by = reviewer_id
                    if review_notes:
                        application.review_notes = review_notes

                    # If approved, update user role
                    if new_status == ApplicationStatus.APPROVED:
                        user = application.user
                        if user:
                            from managers.user_manager import UserManager
                            user_manager = UserManager(self.db)
                            user_manager.update_user(
                                user,
                                role="creator",
                                creator_bio=application.bio,
                                creator_category=application.category,
                                creator_experience_years=application.experience_years,
                                creator_portfolio_url=application.portfolio_url,
                                creator_approved_at=datetime.utcnow()
                            )

                    updated_count += 1
            except Exception as e:
                logger.error(f"Error updating application {app_id}: {e}")
                continue

        if updated_count > 0:
            self.db.commit()
            logger.info(f"Bulk updated {updated_count} applications to {new_status.value}")

        return updated_count