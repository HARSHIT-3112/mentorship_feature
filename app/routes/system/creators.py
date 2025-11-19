from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import func, or_
from app.db.database import get_db
from app.dependencies import get_current_user
from app.managers.user_manager import UserManager
from app.managers.creator_manager import CreatorApplicationManager
from app.schemas.auth import APIResponse, UserRole, CreatorApplicationResponse
from app.db.models.models import User
from typing import Optional, List
import logging

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/creators", tags=["Creators"])



def require_creator_or_admin(current_user: User = Depends(get_current_user)):
    """Dependency to require creator or admin role"""
    if current_user.role.value not in [UserRole.CREATOR, UserRole.ADMIN]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Creator or admin access required"
        )
    return current_user

@router.get("/dashboard", response_model=APIResponse)
async def get_creator_dashboard(
    current_user: User = Depends(require_creator_or_admin),
    db: Session = Depends(get_db)
):
    """Get creator dashboard data"""
    try:
        # Basic dashboard info
        dashboard_data = {
            "user_id": current_user.id,
            "name": current_user.name,
            "username": current_user.username,
            "creator_since": current_user.creator_approved_at.isoformat() if current_user.creator_approved_at else None,
            "category": current_user.creator_category,
            "experience_years": current_user.creator_experience_years,
            "bio": current_user.creator_bio,
            "portfolio_url": current_user.creator_portfolio_url,
            "profile_complete": current_user.is_profile_complete,
            "is_profile_public": current_user.is_profile_public
        }

        return APIResponse(
            success=True,
            message="Creator dashboard data retrieved",
            data={"dashboard": dashboard_data}
        )

    except Exception as e:
        logger.error(f"Get creator dashboard error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve creator dashboard"
        )


# @router.get("", response_model=APIResponse)
# async def get_creators_list(
#     skip: int = Query(0, ge=0, description="Number of creators to skip"),
#     limit: int = Query(50, ge=1, le=100, description="Number of creators to return"),
#     category: Optional[str] = Query(None, description="Filter by creator category"),
#     search: Optional[str] = Query(None, description="Search by name or username"),
#     db: Session = Depends(get_db)
# ):
#     """Get list of approved creators (public endpoint)"""
#     try:
#         user_manager = UserManager(db)

#         # Start with creators query
#         query = db.query(User).filter(
#             User.role == UserRole.CREATOR,
#             User.creator_approved_at.isnot(None),
#             User.is_profile_public == True
#         )

#         # Apply category filter
#         if category:
#             query = query.filter(User.creator_category.ilike(f"%{category}%"))

#         # Apply search filter
#         if search:
#             search_pattern = f"%{search.lower()}%"
#             query = query.filter(
#                 or_(
#                     User.name.ilike(search_pattern),
#                     User.username.ilike(search_pattern),
#                     User.creator_bio.ilike(search_pattern)
#                 )
#             )

#         creators = query.offset(skip).limit(limit).all()

#         creators_data = []
#         for creator in creators:
#             creator_data = {
#                 "user_id": creator.id,
#                 "username": creator.username,
#                 "name": creator.name,
#                 "picture": creator.picture,
#                 "bio": creator.bio,
#                 "creator_bio": creator.creator_bio,
#                 "creator_category": creator.creator_category,
#                 "creator_experience_years": creator.creator_experience_years,
#                 "creator_portfolio_url": creator.creator_portfolio_url,
#                 "creator_since": creator.creator_approved_at.isoformat() if creator.creator_approved_at else None,
#                 "location": creator.location,
#                 "website": creator.website
#             }
#             creators_data.append(creator_data)

#         return APIResponse(
#             success=True,
#             message=f"Retrieved {len(creators_data)} creators",
#             data={
#                 "creators": creators_data,
#                 "total": len(creators_data),
#                 "skip": skip,
#                 "limit": limit,
#                 "filter_category": category,
#                 "search": search
#             }
#         )

#     except Exception as e:
#         logger.error(f"Get creators list error: {e}")
#         raise HTTPException(
#             status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
#             detail="Failed to retrieve creators"
#         )


# @router.get("/categories", response_model=APIResponse)
# async def get_creator_categories(db: Session = Depends(get_db)):
#     """Get list of creator categories"""
#     try:
#         # Get unique categories from approved creators
#         categories = db.query(User.creator_category).filter(
#             User.role == UserRole.CREATOR,
#             User.creator_approved_at.isnot(None),
#             User.creator_category.isnot(None)
#         ).distinct().all()

#         category_list = [cat[0] for cat in categories if cat[0]]
#         category_list.sort()

#         return APIResponse(
#             success=True,
#             message="Creator categories retrieved",
#             data={
#                 "categories": category_list,
#                 "total": len(category_list)
#             }
#         )

#     except Exception as e:
#         logger.error(f"Get creator categories error: {e}")
#         raise HTTPException(
#             status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
#             detail="Failed to retrieve creator categories"
#         )


# @router.get("/{creator_id}", response_model=APIResponse)
# async def get_creator_profile(
#     creator_id: str,
#     db: Session = Depends(get_db)
# ):
#     """Get specific creator profile"""
#     try:
#         user_manager = UserManager(db)
#         creator = user_manager.get_by_id(creator_id)

#         if not creator:
#             raise HTTPException(
#                 status_code=status.HTTP_404_NOT_FOUND,
#                 detail="Creator not found"
#             )

#         if creator.role != UserRole.CREATOR or not creator.creator_approved_at:
#             raise HTTPException(
#                 status_code=status.HTTP_404_NOT_FOUND,
#                 detail="Creator not found"
#             )

#         if not creator.is_profile_public:
#             raise HTTPException(
#                 status_code=status.HTTP_403_FORBIDDEN,
#                 detail="This creator profile is private"
#             )

#         creator_data = {
#             "user_id": creator.id,
#             "username": creator.username,
#             "name": creator.name,
#             "picture": creator.picture,
#             "bio": creator.bio,
#             "location": creator.location,
#             "website": creator.website,
#             "creator_bio": creator.creator_bio,
#             "creator_category": creator.creator_category,
#             "creator_experience_years": creator.creator_experience_years,
#             "creator_portfolio_url": creator.creator_portfolio_url,
#             "creator_since": creator.creator_approved_at.isoformat() if creator.creator_approved_at else None,
#             "created_at": creator.created_at.isoformat()
#         }

#         return APIResponse(
#             success=True,
#             message="Creator profile retrieved",
#             data={"creator": creator_data}
#         )

#     except HTTPException:
#         raise
#     except Exception as e:
#         logger.error(f"Get creator profile error: {e}")
#         raise HTTPException(
#             status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
#             detail="Failed to retrieve creator profile"
#         )


# @router.get("/applications/my", response_model=APIResponse)
# async def get_my_creator_applications(
#     current_user: User = Depends(get_current_user),
#     db: Session = Depends(get_db)
# ):
#     """Get current user's creator applications"""
#     try:
#         creator_manager = CreatorApplicationManager(db)
#         applications = creator_manager.get_user_applications(current_user.id)

#         apps_data = []
#         for app in applications:
#             app_data = CreatorApplicationResponse(
#                 id=app.id,
#                 user_id=app.user_id,
#                 bio=app.bio,
#                 category=app.category,
#                 experience_years=app.experience_years,
#                 portfolio_url=app.portfolio_url,
#                 why_creator=app.why_creator,
#                 status=app.status,
#                 applied_at=app.applied_at,
#                 reviewed_at=app.reviewed_at,
#                 reviewed_by=app.reviewed_by,
#                 review_notes=app.review_notes
#             )
#             apps_data.append(app_data.dict())

#         return APIResponse(
#             success=True,
#             message="Your creator applications retrieved",
#             data={
#                 "applications": apps_data,
#                 "total": len(apps_data)
#             }
#         )

#     except Exception as e:
#         logger.error(f"Get my creator applications error: {e}")
#         raise HTTPException(
#             status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
#             detail="Failed to retrieve creator applications"
#         )


# @router.get("/stats/overview", response_model=APIResponse)
# async def get_creator_stats(
#     current_user: User = Depends(require_creator_or_admin),
#     db: Session = Depends(get_db)
# ):
#     """Get creator statistics overview"""
#     try:
#         # Basic stats for creators
#         total_creators = db.query(User).filter(
#             User.role == UserRole.CREATOR,
#             User.creator_approved_at.isnot(None)
#         ).count()

#         # Category distribution
#         category_stats = db.query(User.creator_category, func.count(User.id)).filter(
#             User.role == UserRole.CREATOR,
#             User.creator_approved_at.isnot(None),
#             User.creator_category.isnot(None)
#         ).group_by(User.creator_category).all()

#         category_distribution = {cat: count for cat, count in category_stats}

#         stats_data = {
#             "total_creators": total_creators,
#             "category_distribution": category_distribution,
#             "user_role": current_user.role.value,
#             "user_creator_since": current_user.creator_approved_at.isoformat() if current_user.creator_approved_at else None
#         }

#         return APIResponse(
#             success=True,
#             message="Creator statistics retrieved",
#             data={"stats": stats_data}
#         )

#     except Exception as e:
#         logger.error(f"Get creator stats error: {e}")
#         raise HTTPException(
#             status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
#             detail="Failed to retrieve creator statistics"
#         )


# @router.put("/profile", response_model=APIResponse)
# async def update_creator_profile(
#     profile_updates: dict,
#     current_user: User = Depends(require_creator_or_admin),
#     db: Session = Depends(get_db)
# ):
#     """Update creator-specific profile information"""
#     try:
#         user_manager = UserManager(db)

#         # Filter creator-specific fields
#         creator_fields = {
#             "creator_bio": profile_updates.get("creator_bio"),
#             "creator_category": profile_updates.get("creator_category"),
#             "creator_experience_years": profile_updates.get("creator_experience_years"),
#             "creator_portfolio_url": profile_updates.get("creator_portfolio_url")
#         }

#         # Remove None values
#         creator_updates = {k: v for k, v in creator_fields.items() if v is not None}

#         if not creator_updates:
#             raise HTTPException(
#                 status_code=status.HTTP_400_BAD_REQUEST,
#                 detail="No valid creator fields provided"
#             )

#         # Update user
#         updated_user = user_manager.update_user(current_user, **creator_updates)

#         return APIResponse(
#             success=True,
#             message="Creator profile updated successfully",
#             data={
#                 "updated_fields": list(creator_updates.keys()),
#                 "creator_bio": updated_user.creator_bio,
#                 "creator_category": updated_user.creator_category,
#                 "creator_experience_years": updated_user.creator_experience_years,
#                 "creator_portfolio_url": updated_user.creator_portfolio_url
#             }
#         )

#     except HTTPException:
#         raise
#     except Exception as e:
#         logger.error(f"Update creator profile error: {e}")
#         raise HTTPException(
#             status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
#             detail="Failed to update creator profile"
#         )


# @router.get("/search/advanced", response_model=APIResponse)
# async def advanced_creator_search(
#     category: Optional[str] = Query(None, description="Filter by category"),
#     min_experience: Optional[int] = Query(None, ge=0, description="Minimum years of experience"),
#     max_experience: Optional[int] = Query(None, ge=0, description="Maximum years of experience"),
#     location: Optional[str] = Query(None, description="Filter by location"),
#     search: Optional[str] = Query(None, description="Search in bio, name, username"),
#     skip: int = Query(0, ge=0, description="Number of creators to skip"),
#     limit: int = Query(50, ge=1, le=100, description="Number of creators to return"),
#     db: Session = Depends(get_db)
# ):
#     """Advanced creator search with multiple filters"""
#     try:
#         # Start with base query
#         query = db.query(User).filter(
#             User.role == UserRole.CREATOR,
#             User.creator_approved_at.isnot(None),
#             User.is_profile_public == True
#         )

#         # Apply filters
#         if category:
#             query = query.filter(User.creator_category.ilike(f"%{category}%"))

#         if min_experience is not None:
#             query = query.filter(User.creator_experience_years >= min_experience)

#         if max_experience is not None:
#             query = query.filter(User.creator_experience_years <= max_experience)

#         if location:
#             query = query.filter(User.location.ilike(f"%{location}%"))

#         if search:
#             search_pattern = f"%{search.lower()}%"
#             query = query.filter(
#                 or_(
#                     User.name.ilike(search_pattern),
#                     User.username.ilike(search_pattern),
#                     User.bio.ilike(search_pattern),
#                     User.creator_bio.ilike(search_pattern)
#                 )
#             )

#         # Order by experience and creation date
#         query = query.order_by(User.creator_experience_years.desc(), User.creator_approved_at.desc())

#         creators = query.offset(skip).limit(limit).all()

#         creators_data = []
#         for creator in creators:
#             creator_data = {
#                 "user_id": creator.id,
#                 "username": creator.username,
#                 "name": creator.name,
#                 "picture": creator.picture,
#                 "bio": creator.bio,
#                 "location": creator.location,
#                 "website": creator.website,
#                 "creator_bio": creator.creator_bio,
#                 "creator_category": creator.creator_category,
#                 "creator_experience_years": creator.creator_experience_years,
#                 "creator_portfolio_url": creator.creator_portfolio_url,
#                 "creator_since": creator.creator_approved_at.isoformat() if creator.creator_approved_at else None
#             }
#             creators_data.append(creator_data)

#         return APIResponse(
#             success=True,
#             message=f"Advanced search found {len(creators_data)} creators",
#             data={
#                 "creators": creators_data,
#                 "total": len(creators_data),
#                 "skip": skip,
#                 "limit": limit,
#                 "filters_applied": {
#                     "category": category,
#                     "min_experience": min_experience,
#                     "max_experience": max_experience,
#                     "location": location,
#                     "search": search
#                 }
#             }
#         )

#     except Exception as e:
#         logger.error(f"Advanced creator search error: {e}")
#         raise HTTPException(
#             status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
#             detail="Failed to perform advanced search"
#         )