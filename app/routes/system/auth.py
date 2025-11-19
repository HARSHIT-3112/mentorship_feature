from fastapi import APIRouter, Depends, HTTPException, status, Request, Query, BackgroundTasks
from sqlalchemy.orm import Session
from app.db.database import get_db
from app.dependencies import get_current_user, get_client_info
from app.services.auth_service import AuthService
from app.services.google_oauth import GoogleOAuthService
from app.managers.user_manager import UserManager
from app.managers.session_manager import SessionManager
from app.schemas.auth import (
    SignupRequest, VerifyOTPRequest, LoginRequest,
    ForgotPasswordRequest, ResetPasswordRequest,
    Enable2FARequest, Verify2FARequest, Disable2FARequest,
    RefreshTokenRequest, APIResponse, SessionResponse
)
from app.db.models.models import User
from app.config import settings
from typing import List
import logging

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/signup", response_model=APIResponse)
async def signup(
    request: SignupRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    """Accept email, generate OTP, send email verification"""
    auth_service = AuthService(db)
    return await auth_service.signup(request, background_tasks)


@router.post("/verify-otp", response_model=APIResponse)
async def verify_otp(
    request: VerifyOTPRequest,
    req: Request,
    db: Session = Depends(get_db)
):
    """Validate OTP, create user, issue tokens"""
    auth_service = AuthService(db)
    return await auth_service.verify_otp(request, req)


@router.post("/login", response_model=APIResponse)
async def login(
    request: LoginRequest,
    background_tasks: BackgroundTasks,
    req: Request,
    db: Session = Depends(get_db)
):
    """Email/password login with optional 2FA"""
    auth_service = AuthService(db)
    return await auth_service.login(request, background_tasks, req)


@router.post("/verify-2fa", response_model=APIResponse)
async def verify_2fa(
    request: Verify2FARequest,
    db: Session = Depends(get_db)
):
    """Verify 2FA OTP and complete login"""
    auth_service = AuthService(db)
    return await auth_service.verify_2fa(request)


@router.post("/forgot-password", response_model=APIResponse)
async def forgot_password(
    request: ForgotPasswordRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    """Send password reset OTP"""
    auth_service = AuthService(db)
    return await auth_service.forgot_password(request, background_tasks)


@router.post("/reset-password", response_model=APIResponse)
async def reset_password(
    request: ResetPasswordRequest,
    db: Session = Depends(get_db)
):
    """Reset password using OTP"""
    auth_service = AuthService(db)
    return await auth_service.reset_password(request)


@router.post("/refresh", response_model=APIResponse)
async def refresh_token(
    request: RefreshTokenRequest,
    db: Session = Depends(get_db)
):
    """Refresh access token using refresh token"""
    auth_service = AuthService(db)
    return await auth_service.refresh_token(request)


# 2FA Management Routes
@router.post("/enable-2fa", response_model=APIResponse)
async def enable_2fa(
    request: Enable2FARequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Enable 2FA for user account"""
    try:
        user_manager = UserManager(db)

        # Only allow for email-based accounts
        if current_user.provider != "email":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="2FA is only available for email accounts"
            )

        # Verify current password
        if not user_manager.verify_password(current_user, request.password):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid password"
            )

        # Enable 2FA
        user_manager.enable_2fa(current_user)

        logger.info(f"2FA enabled for user: {current_user.id}")

        return APIResponse(
            success=True,
            message="Two-factor authentication enabled successfully",
            data={"two_fa_enabled": True}
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Enable 2FA error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to enable 2FA"
        )


@router.post("/disable-2fa", response_model=APIResponse)
async def disable_2fa(
    request: Disable2FARequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Disable 2FA for user account"""
    try:
        user_manager = UserManager(db)

        # Only allow for email-based accounts
        if current_user.provider != "email":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="2FA is only available for email accounts"
            )

        # Verify current password
        if not user_manager.verify_password(current_user, request.password):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid password"
            )

        # Disable 2FA
        user_manager.disable_2fa(current_user)

        logger.info(f"2FA disabled for user: {current_user.id}")

        return APIResponse(
            success=True,
            message="Two-factor authentication disabled successfully",
            data={"two_fa_enabled": False}
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Disable 2FA error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to disable 2FA"
        )


# Google OAuth Routes
@router.get("/google/url", response_model=APIResponse)
async def get_google_auth_url():
    """Get Google OAuth authorization URL"""
    try:
        auth_url = GoogleOAuthService.generate_auth_url()
        return APIResponse(
            success=True,
            message="Google auth URL generated",
            data={"auth_url": auth_url}
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error generating Google auth URL: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to generate authentication URL"
        )


@router.get("/google/callback", response_model=APIResponse)
async def google_callback(
    req: Request,
    code: str = Query(..., description="Authorization code from Google"),
    state: str = Query(None, description="State for CSRF protection"),
    db: Session = Depends(get_db)
):
    """Handle Google OAuth callback"""
    auth_service = AuthService(db)
    return await auth_service.google_login(code, req)


# Session Management Routes
@router.post("/logout", response_model=APIResponse)
async def logout(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Logout user and invalidate current session"""
    try:
        session_manager = SessionManager(db)
        session_id = getattr(current_user, '_session_id', None)

        if session_id:
            session_manager.invalidate_session(session_id)
        else:
            session_manager.invalidate_all_user_sessions(current_user.id)

        logger.info(f"User logged out: {current_user.id}")

        return APIResponse(success=True, message="Logged out successfully")

    except Exception as e:
        logger.error(f"Logout error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Logout failed"
        )


@router.post("/logout-all", response_model=APIResponse)
async def logout_all_sessions(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Logout from all sessions"""
    try:
        session_manager = SessionManager(db)
        session_count = session_manager.invalidate_all_user_sessions(current_user.id)

        logger.info(f"All sessions logged out for user: {current_user.id}")

        return APIResponse(
            success=True,
            message=f"Logged out from {session_count} sessions successfully"
        )

    except Exception as e:
        logger.error(f"Logout all error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Logout all failed"
        )


@router.get("/sessions", response_model=APIResponse)
async def get_user_sessions(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get all active sessions for current user"""
    try:
        session_manager = SessionManager(db)
        sessions = session_manager.get_active_sessions_by_user(current_user.id)
        current_session_id = getattr(current_user, '_session_id', None)

        # Format sessions for response
        formatted_sessions = []
        for session in sessions:
            session_data = SessionResponse(
                session_id=session.session_id,
                device_info=session.device_info,
                ip_address=session.ip_address,
                is_active=session.is_active,
                created_at=session.created_at,
                last_active=session.last_active,
                is_current=(session.session_id == current_session_id)
            )
            formatted_sessions.append(session_data.dict())

        return APIResponse(
            success=True,
            message="Sessions retrieved successfully",
            data={
                "sessions": formatted_sessions,
                "total_sessions": len(formatted_sessions),
                "max_sessions": settings.MAX_SESSIONS_PER_USER
            }
        )

    except Exception as e:
        logger.error(f"Get sessions error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve sessions"
        )


@router.delete("/sessions/{session_id}", response_model=APIResponse)
async def logout_specific_session(
    session_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Logout from specific session"""
    try:
        session_manager = SessionManager(db)
        current_session_id = getattr(current_user, '_session_id', None)

        # Don't allow users to logout their current session via this endpoint
        if session_id == current_session_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Use /auth/logout endpoint to logout current session"
            )

        success = session_manager.invalidate_user_session(current_user.id, session_id)
        if not success:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Session not found"
            )

        logger.info(f"Specific session logged out: {session_id}")

        return APIResponse(success=True, message="Session logged out successfully")

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Logout specific session error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to logout session"
        )