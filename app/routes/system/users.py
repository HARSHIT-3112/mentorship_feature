from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from app.db.database import get_db
from app.dependencies import get_current_user
from app.managers.user_manager import UserManager
from app.managers.creator_manager import CreatorApplicationManager
from app.schemas.auth import (
    APIResponse, UserResponse, UserProfileResponse, PublicUserProfileResponse,
    ProfileUpdateRequest, UsernameUpdateRequest, ProfileCompletionResponse,
    UserListResponse, CreatorApplicationRequest, CreatorApplicationResponse,
    UserRole
)
from app.db.models.models import User
from typing import List, Optional
import logging

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/users", tags=["Users"])



@router.get("/profile", response_model=APIResponse)
async def get_user_profile(
    current_user: User = Depends(get_current_user)
):
    """Get detailed user profile"""
    try:
        profile_data = UserProfileResponse(
            user_id=current_user.id,
            username=current_user.username,
            name=current_user.name,
            email=current_user.email,
            picture=current_user.picture,
            provider=current_user.provider,
            role=current_user.role,
            bio=current_user.bio,
            location=current_user.location,
            website=current_user.website,
            phone=current_user.phone,
            date_of_birth=current_user.date_of_birth,
            is_profile_complete=current_user.is_profile_complete,
            is_profile_public=current_user.is_profile_public,
            profile_score=current_user.profile_score,
            interests=current_user.interests or [],
            created_at=current_user.created_at,
            last_login=current_user.last_login,

            # Creator fields
            creator_profession=current_user.creator_profession,
            creator_content_types=current_user.creator_content_types or [],
            creator_bio=current_user.creator_bio,
            creator_category=current_user.creator_category,
            creator_experience_years=current_user.creator_experience_years,
            creator_portfolio_url=current_user.creator_portfolio_url,
            creator_approved_at=current_user.creator_approved_at,
        )

        return APIResponse(
            success=True,
            message="User profile retrieved",
            data={"profile": profile_data.dict()}
        )

    except Exception as e:
        logger.error(f"Get user profile error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get user profile"
        )


@router.patch("/profile", response_model=APIResponse)
async def update_user_profile(
    profile_data: ProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Update user profile"""
    try:
        user_manager = UserManager(db)
        updated_user = user_manager.update_profile(current_user, profile_data)

        return APIResponse(
            success=True,
            message="Profile updated successfully",
            data={
                "is_profile_complete": updated_user.is_profile_complete,
                "updated_fields": list(profile_data.dict(exclude_unset=True).keys())
            }
        )

    except Exception as e:
        logger.error(f"Update profile error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update profile"
        )


@router.get("/profile-completion", response_model=APIResponse)
async def get_profile_completion(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get profile completion status"""
    try:
        user_manager = UserManager(db)
        completion = user_manager.get_profile_completion(current_user)

        return APIResponse(
            success=True,
            message="Profile completion status retrieved",
            data={"completion": completion.dict()}
        )

    except Exception as e:
        logger.error(f"Get profile completion error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get profile completion"
        )


@router.get("", response_model=APIResponse)
async def get_users_list(
    skip: int = Query(0, ge=0, description="Number of users to skip"),
    limit: int = Query(50, ge=1, le=100, description="Number of users to return"),
    search: Optional[str] = Query(None, description="Search by name, username, or email"),
    role: Optional[UserRole] = Query(None, description="Filter by user role"),
    db: Session = Depends(get_db)
):
    """Get list of users (public profiles only)"""
    try:
        user_manager = UserManager(db)

        if search:
            users = user_manager.search_users(search, skip, limit)
        elif role == UserRole.CREATOR:
            users = user_manager.get_creators(skip, limit)
        else:
            users = user_manager.get_public_users(skip, limit)

        users_data = []
        for user in users:
            user_data = UserListResponse(
                user_id=user.id,
                username=user.username,
                name=user.name,
                picture=user.picture,
                role=user.role,
                is_profile_complete=user.is_profile_complete,
                created_at=user.created_at
            )
            users_data.append(user_data.dict())

        return APIResponse(
            success=True,
            message=f"Retrieved {len(users_data)} users",
            data={
                "users": users_data,
                "total": len(users_data),
                "skip": skip,
                "limit": limit
            }
        )

    except Exception as e:
        logger.error(f"Get users list error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve users"
        )


@router.get("/{user_id}", response_model=APIResponse)
async def get_user_by_id(
    user_id: str,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user)
):
    """Get user profile by ID"""
    try:
        user_manager = UserManager(db)
        user = user_manager.get_by_id(user_id)

        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found"
            )

        # Check if user can view this profile
        if not user.is_profile_public and (not current_user or current_user.id != user.id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="This profile is private"
            )

        # Return full profile for own profile, public profile for others
        if current_user and current_user.id == user.id:
            # Own profile - full details
            profile_data = UserProfileResponse(
                user_id=user.id,
                username=user.username,
                name=user.name,
                email=user.email,
                picture=user.picture,
                provider=user.provider,
                role=user.role,
                bio=user.bio,
                location=user.location,
                website=user.website,
                phone=user.phone,
                date_of_birth=user.date_of_birth,
                is_profile_complete=user.is_profile_complete,
                is_profile_public=user.is_profile_public,
                created_at=user.created_at,
                last_login=user.last_login,
                creator_bio=user.creator_bio,
                creator_category=user.creator_category,
                creator_experience_years=user.creator_experience_years,
                creator_portfolio_url=user.creator_portfolio_url,
                creator_approved_at=user.creator_approved_at
            )
        else:
            # Public profile - limited details
            profile_data = PublicUserProfileResponse(
                user_id=user.id,
                username=user.username,
                name=user.name,
                picture=user.picture,
                role=user.role,
                bio=user.bio,
                location=user.location,
                website=user.website,
                is_profile_complete=user.is_profile_complete,
                created_at=user.created_at,
                creator_bio=user.creator_bio,
                creator_category=user.creator_category,
                creator_experience_years=user.creator_experience_years,
                creator_portfolio_url=user.creator_portfolio_url,
                creator_approved_at=user.creator_approved_at
            )

        return APIResponse(
            success=True,
            message="User profile retrieved",
            data={"profile": profile_data.dict()}
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Get user by ID error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve user profile"
        )


@router.get("/{user_id}/public", response_model=APIResponse)
async def get_user_public_profile(
    user_id: str,
    db: Session = Depends(get_db)
):
    """Get user's public profile (no authentication required)"""
    try:
        user_manager = UserManager(db)
        user = user_manager.get_by_id(user_id)

        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found"
            )

        if not user.is_profile_public:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="This profile is private"
            )

        profile_data = PublicUserProfileResponse(
            user_id=user.id,
            username=user.username,
            name=user.name,
            picture=user.picture,
            role=user.role,
            bio=user.bio,
            location=user.location,
            website=user.website,
            is_profile_complete=user.is_profile_complete,
            created_at=user.created_at,
            creator_bio=user.creator_bio,
            creator_category=user.creator_category,
            creator_experience_years=user.creator_experience_years,
            creator_portfolio_url=user.creator_portfolio_url,
            creator_approved_at=user.creator_approved_at
        )

        return APIResponse(
            success=True,
            message="Public profile retrieved",
            data={"profile": profile_data.dict()}
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Get public profile error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve public profile"
        )


# Creator Application Routes
@router.post("/creator/apply", response_model=APIResponse)
async def apply_for_creator(
    application_data: CreatorApplicationRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Apply to become a creator"""
    try:
        creator_manager = CreatorApplicationManager(db)
        user_manager = UserManager(db)

        # Check if user can apply
        can_apply, message = user_manager.can_apply_for_creator(current_user)
        if not can_apply:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=message
            )

        # Create application
        application = creator_manager.create_application(current_user.id, application_data)

        return APIResponse(
            success=True,
            message="Creator application submitted successfully",
            data={
                "application_id": application.id,
                "status": application.status.value,
                "applied_at": application.applied_at.isoformat()
            }
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Creator application error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to submit creator application"
        )


@router.get("/creator/application", response_model=APIResponse)
async def get_my_creator_application(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get current user's creator applications"""
    try:
        creator_manager = CreatorApplicationManager(db)
        applications = creator_manager.get_user_applications(current_user.id)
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
                review_notes=app.review_notes
            )
            apps_data.append(app_data.dict())

        return APIResponse(
            success=True,
            message="Creator applications retrieved",
            data={
                "applications": apps_data,
                "total": len(apps_data)
            }
        )

    except Exception as e:
        logger.error(f"Get creator applications error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve creator applications"
        )


@router.get("/creator/eligibility", response_model=APIResponse)
async def check_creator_eligibility(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Check if user is eligible to apply for creator status"""
    try:
        user_manager = UserManager(db)
        can_apply, message = user_manager.can_apply_for_creator(current_user)

        return APIResponse(
            success=True,
            message="Creator eligibility checked",
            data={
                "eligible": can_apply,
                "message": message,
                "profile_complete": current_user.is_profile_complete,
                "current_role": current_user.role.value
            }
        )

    except Exception as e:
        logger.error(f"Check creator eligibility error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to check creator eligibility"
        )


# User CRUD operations for other users
@router.put("/{user_id}/profile", response_model=APIResponse)
async def update_other_user_profile(
    user_id: str,
    profile_data: ProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Update another user's profile (only for admins or the user themselves)"""
    try:
        user_manager = UserManager(db)

        # Check permissions
        if current_user.id != user_id and current_user.role.value != "admin":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only update your own profile"
            )

        # Get target user
        target_user = user_manager.get_by_id(user_id)
        if not target_user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found"
            )

        # Update profile
        updated_user = user_manager.update_profile(target_user, profile_data)

        return APIResponse(
            success=True,
            message="Profile updated successfully",
            data={
                "user_id": user_id,
                "is_profile_complete": updated_user.is_profile_complete,
                "updated_fields": list(profile_data.dict(exclude_unset=True).keys())
            }
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Update other user profile error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update profile"
        )


@router.delete("/{user_id}", response_model=APIResponse)
async def delete_user(
    user_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Delete user (only for admins or the user themselves)"""
    try:
        user_manager = UserManager(db)

        # Check permissions
        if current_user.id != user_id and current_user.role.value != "admin":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only delete your own account"
            )

        # Prevent admin from deleting themselves
        if current_user.id == user_id and current_user.role.value == "admin":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Admin cannot delete their own account"
            )

        # Get target user
        target_user = user_manager.get_by_id(user_id)
        if not target_user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found"
            )

        # Delete user
        success = user_manager.delete_user(target_user)
        if not success:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to delete user"
            )

        return APIResponse(
            success=True,
            message="User deleted successfully",
            data={"deleted_user_id": user_id}
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Delete user error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete user"
        )