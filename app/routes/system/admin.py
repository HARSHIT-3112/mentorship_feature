from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import func, or_
from app.db.database import get_db
from app.dependencies import get_current_user
from app.db.models.models import User, Session as SessionModel, RefreshToken, OTP, UserRole, CreatorApplication, ApplicationStatus
from app.managers.session_manager import SessionManager
from app.managers.token_manager import TokenManager
from app.managers.otp_manager import OTPManager
from app.managers.user_manager import UserManager
from app.managers.creator_manager import CreatorApplicationManager
from app.schemas.auth import APIResponse, CreatorApplicationResponse, ReviewApplicationRequest
from app.config import settings
from typing import Optional, List
from datetime import datetime, timedelta
import logging

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/admin", tags=["Admin"])

def require_admin(current_user: User = Depends(get_current_user)):
    """Dependency to require admin role"""
    if current_user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required"
        )
    return current_user


@router.get("/stats")
async def get_system_stats(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin)
):
    """Get system statistics"""
    try:
        # Count users by role
        total_users = db.query(User).count()
        regular_users = db.query(User).filter(User.role == UserRole.USER).count()
        creators = db.query(User).filter(User.role == UserRole.CREATOR).count()
        admins = db.query(User).filter(User.role == UserRole.ADMIN).count()

        # Count users by provider
        email_users = db.query(User).filter(User.provider == "email").count()
        google_users = db.query(User).filter(User.provider == "google").count()

        # Count other user stats
        users_with_2fa = db.query(User).filter(User.two_fa_enabled == True).count()
        completed_profiles = db.query(User).filter(User.is_profile_complete == True).count()
        public_profiles = db.query(User).filter(User.is_profile_public == True).count()

        # Count sessions
        total_sessions = db.query(SessionModel).count()
        active_sessions = db.query(SessionModel).filter(SessionModel.is_active == True).count()

        # Count tokens
        total_refresh_tokens = db.query(RefreshToken).count()
        active_refresh_tokens = db.query(RefreshToken).filter(RefreshToken.is_revoked == False).count()

        # Count OTPs
        total_otps = db.query(OTP).count()
        active_otps = db.query(OTP).filter(OTP.is_used == False).count()

        # Count creator applications
        total_applications = db.query(CreatorApplication).count()
        pending_applications = db.query(CreatorApplication).filter(
            CreatorApplication.status == ApplicationStatus.PENDING
        ).count()
        approved_applications = db.query(CreatorApplication).filter(
            CreatorApplication.status == ApplicationStatus.APPROVED
        ).count()
        rejected_applications = db.query(CreatorApplication).filter(
            CreatorApplication.status == ApplicationStatus.REJECTED
        ).count()

        # Recent registrations (last 7 days)
        week_ago = datetime.utcnow() - timedelta(days=7)
        recent_registrations = db.query(User).filter(User.created_at >= week_ago).count()

        return {
            "system_info": {
                "database_type": "PostgreSQL",
                "authentication_method": "JWT + Database",
                "2fa_enabled": settings.ENABLE_2FA,
                "max_sessions_per_user": settings.MAX_SESSIONS_PER_USER
            },
            "user_stats": {
                "total_users": total_users,
                "regular_users": regular_users,
                "creators": creators,
                "admins": admins,
                "email_users": email_users,
                "google_users": google_users,
                "users_with_2fa": users_with_2fa,
                "completed_profiles": completed_profiles,
                "public_profiles": public_profiles,
                "recent_registrations_7d": recent_registrations
            },
            "session_stats": {
                "total_sessions": total_sessions,
                "active_sessions": active_sessions,
                "inactive_sessions": total_sessions - active_sessions
            },
            "token_stats": {
                "total_refresh_tokens": total_refresh_tokens,
                "active_refresh_tokens": active_refresh_tokens,
                "revoked_refresh_tokens": total_refresh_tokens - active_refresh_tokens
            },
            "otp_stats": {
                "total_otps": total_otps,
                "active_otps": active_otps,
                "used_otps": total_otps - active_otps
            },
            "application_stats": {
                "total_applications": total_applications,
                "pending_applications": pending_applications,
                "approved_applications": approved_applications,
                "rejected_applications": rejected_applications
            }
        }

    except Exception as e:
        logger.error(f"Error getting system stats: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve system statistics"
        )


@router.get("/applications", response_model=APIResponse)
async def get_creator_applications(
    status: Optional[ApplicationStatus] = Query(None, description="Filter by application status"),
    skip: int = Query(0, ge=0, description="Number of applications to skip"),
    limit: int = Query(50, ge=1, le=100, description="Number of applications to return"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin)
):
    """Get creator applications for admin review"""
    try:
        creator_manager = CreatorApplicationManager(db)
        applications = creator_manager.get_all_applications(status, skip, limit)

        apps_data = []
        for app in applications:
            app_data = CreatorApplicationResponse(
                id=app.id,
                user_id=app.user_id,
                bio=app.bio,
                category=app.category,
                experience_years=app.experience_years,
                portfolio_url=app.portfolio_url,
                why_creator=app.why_creator,
                status=app.status,
                applied_at=app.applied_at,
                reviewed_at=app.reviewed_at,
                reviewed_by=app.reviewed_by,
                review_notes=app.review_notes,
                user_name=app.user.name if app.user else None,
                user_email=app.user.email if app.user else None,
                user_username=app.user.username if app.user else None
            )
            apps_data.append(app_data.dict())

        return APIResponse(
            success=True,
            message=f"Retrieved {len(apps_data)} creator applications",
            data={
                "applications": apps_data,
                "total": len(apps_data),
                "skip": skip,
                "limit": limit,
                "filter_status": status.value if status else None
            }
        )

    except Exception as e:
        logger.error(f"Get creator applications error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve creator applications"
        )


@router.get("/applications/{application_id}", response_model=APIResponse)
async def get_creator_application(
    application_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin)
):
    """Get specific creator application"""
    try:
        creator_manager = CreatorApplicationManager(db)
        application = creator_manager.get_application_by_id(application_id)

        if not application:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Application not found"
            )

        app_data = CreatorApplicationResponse(
            id=application.id,
            user_id=application.user_id,
            bio=application.bio,
            category=application.category,
            experience_years=application.experience_years,
            portfolio_url=application.portfolio_url,
            why_creator=application.why_creator,
            status=application.status,
            applied_at=application.applied_at,
            reviewed_at=application.reviewed_at,
            reviewed_by=application.reviewed_by,
            review_notes=application.review_notes,
            user_name=application.user.name if application.user else None,
            user_email=application.user.email if application.user else None,
            user_username=application.user.username if application.user else None
        )

        return APIResponse(
            success=True,
            message="Creator application retrieved",
            data={"application": app_data.dict()}
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Get creator application error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve creator application"
        )


@router.put("/applications/{application_id}/review", response_model=APIResponse)
async def review_creator_application(
    application_id: str,
    review_data: ReviewApplicationRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin)
):
    """Review creator application (approve/reject)"""
    try:
        creator_manager = CreatorApplicationManager(db)
        application = creator_manager.review_application(
            application_id,
            current_user.id,
            review_data
        )
        app_data = CreatorApplicationResponse(
            id=application.id,
            user_id=application.user_id,
            bio=application.bio,
            category=application.category,
            experience_years=application.experience_years,
            portfolio_url=application.portfolio_url,
            why_creator=application.why_creator,
            status=application.status,
            applied_at=application.applied_at,
            reviewed_at=application.reviewed_at,
            reviewed_by=application.reviewed_by,
            review_notes=application.review_notes,
            user_name=application.user.name if application.user else None,
            user_email=application.user.email if application.user else None,
            user_username=application.user.username if application.user else None
        )

        return APIResponse(
            success=True,
            message=f"Application {review_data.status.value} successfully",
            data={"application": app_data.dict()}
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Review creator application error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to review creator application"
        )

@router.get("/users", response_model=APIResponse)
async def get_all_users(
    role: Optional[UserRole] = Query(None, description="Filter by user role"),
    skip: int = Query(0, ge=0, description="Number of users to skip"),
    limit: int = Query(50, ge=1, le=100, description="Number of users to return"),
    search: Optional[str] = Query(None, description="Search by name, username, or email"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin)
):
    """Get all users (admin only)"""
    try:
        query = db.query(User)

        if role:
            query = query.filter(User.role == role)

        if search:
            search_pattern = f"%{search.lower()}%"
            query = query.filter(
                or_(
                    User.name.ilike(search_pattern),
                    User.username.ilike(search_pattern),
                    User.email.ilike(search_pattern)
                )
            )

        users = query.offset(skip).limit(limit).all()

        users_data = []
        for user in users:
            user_data = {
                "user_id": user.id,
                "email": user.email,
                "username": user.username,
                "name": user.name,
                "role": user.role.value,
                "provider": user.provider,
                "is_verified": user.is_verified,
                "is_profile_complete": user.is_profile_complete,
                "two_fa_enabled": user.two_fa_enabled,
                "created_at": user.created_at.isoformat(),
                "last_login": user.last_login.isoformat() if user.last_login else None
            }
            users_data.append(user_data)

        return APIResponse(
            success=True,
            message=f"Retrieved {len(users_data)} users",
            data={
                "users": users_data,
                "total": len(users_data),
                "skip": skip,
                "limit": limit,
                "filter_role": role.value if role else None,
                "search": search
            }
        )

    except Exception as e:
        logger.error(f"Get all users error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve users"
        )


@router.put("/users/{user_id}/role", response_model=APIResponse)
async def update_user_role(
    user_id: str,
    new_role: UserRole,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin)
):
    """Update user role (admin only)"""
    try:
        user_manager = UserManager(db)
        user = user_manager.get_by_id(user_id)

        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found"
            )

        # Prevent self-demotion from admin
        if current_user.id == user_id and current_user.role == UserRole.ADMIN and new_role != UserRole.ADMIN:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot demote yourself from admin role"
            )

        old_role = user.role

        if new_role == UserRole.CREATOR:
            user_manager.promote_to_creator(user)
        elif new_role == UserRole.ADMIN:
            user_manager.promote_to_admin(user)
        elif new_role == UserRole.USER:
            if old_role == UserRole.CREATOR:
                user_manager.demote_from_creator(user)
            else:
                user_manager.update_user(user, role=UserRole.USER)

        return APIResponse(
            success=True,
            message=f"User role updated from {old_role.value} to {new_role.value}",
            data={
                "user_id": user_id,
                "old_role": old_role.value,
                "new_role": new_role.value
            }
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Update user role error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update user role"
        )


@router.delete("/users/{user_id}", response_model=APIResponse)
async def delete_user_admin(
    user_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin)
):
    """Delete user (admin only)"""
    try:
        user_manager = UserManager(db)
        user = user_manager.get_by_id(user_id)

        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found"
            )

        # Prevent admin from deleting themselves
        if current_user.id == user_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot delete your own account"
            )

        # Prevent deletion of other admins
        if user.role == UserRole.ADMIN:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot delete admin accounts"
            )

        # Delete user
        success = user_manager.delete_user(user)
        if not success:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to delete user"
            )

        return APIResponse(
            success=True,
            message="User deleted successfully",
            data={
                "deleted_user_id": user_id,
                "deleted_user_email": user.email
            }
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Delete user error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete user"
        )


@router.post("/cleanup")
async def cleanup_expired_data(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin)
):
    """Cleanup expired sessions, tokens, and OTPs"""
    try:
        session_manager = SessionManager(db)
        token_manager = TokenManager(db)
        otp_manager = OTPManager(db)

        # Cleanup expired data
        expired_sessions = session_manager.cleanup_expired_sessions()
        expired_tokens = token_manager.cleanup_expired_refresh_tokens()
        expired_otps = otp_manager.cleanup_expired_otps()

        logger.info(f"Cleanup completed: {expired_sessions} sessions, {expired_tokens} tokens, {expired_otps} OTPs")

        return {
            "success": True,
            "message": "Cleanup completed successfully",
            "data": {
                "expired_sessions_cleaned": expired_sessions,
                "expired_tokens_cleaned": expired_tokens,
                "expired_otps_cleaned": expired_otps,
                "cleaned_by": current_user.email
            }
        }

    except Exception as e:
        logger.error(f"Cleanup error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Cleanup operation failed"
        )


@router.get("/dashboard", response_model=APIResponse)
async def get_admin_dashboard(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin)
):
    """Get admin dashboard data"""
    try:
        # Recent activity (last 24 hours)
        day_ago = datetime.utcnow() - timedelta(days=1)

        recent_users = db.query(User).filter(User.created_at >= day_ago).count()
        recent_applications = db.query(CreatorApplication).filter(
            CreatorApplication.applied_at >= day_ago
        ).count()
        pending_applications = db.query(CreatorApplication).filter(
            CreatorApplication.status == ApplicationStatus.PENDING
        ).count()

        # System health
        active_sessions = db.query(SessionModel).filter(SessionModel.is_active == True).count()
        active_tokens = db.query(RefreshToken).filter(RefreshToken.is_revoked == False).count()

        dashboard_data = {
            "admin_info": {
                "admin_id": current_user.id,
                "admin_name": current_user.name,
                "admin_email": current_user.email
            },
            "recent_activity": {
                "new_users_24h": recent_users,
                "new_applications_24h": recent_applications,
                "pending_applications": pending_applications
            },
            "system_health": {
                "active_sessions": active_sessions,
                "active_tokens": active_tokens,
                "status": "healthy"
            },
            "quick_actions": [
                {"name": "Review Applications", "endpoint": "/admin/applications"},
                {"name": "Manage Users", "endpoint": "/admin/users"},
                {"name": "System Stats", "endpoint": "/admin/stats"},
                {"name": "Cleanup Data", "endpoint": "/admin/cleanup"}
            ]
        }

        return APIResponse(
            success=True,
            message="Admin dashboard data retrieved",
            data={"dashboard": dashboard_data}
        )

    except Exception as e:
        logger.error(f"Get admin dashboard error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve admin dashboard"
        )

