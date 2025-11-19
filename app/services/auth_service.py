from sqlalchemy.orm import Session
from app.managers.user_manager import UserManager
from app.managers.session_manager import SessionManager
from app.managers.token_manager import TokenManager
from app.managers.otp_manager import OTPManager
from app.services.email_service import EmailService
from app.services.google_oauth import GoogleOAuthService
from app.schemas.auth import (
    SignupRequest, VerifyOTPRequest, LoginRequest,
    ForgotPasswordRequest, ResetPasswordRequest,
    Enable2FARequest, Verify2FARequest, Disable2FARequest,
    RefreshTokenRequest, APIResponse, AuthProvider
)
from app.config import settings
from fastapi import HTTPException, status, BackgroundTasks, Request
from typing import Dict, Any
from datetime import datetime
import logging
import jwt

logger = logging.getLogger(__name__)


class AuthService:
    """Service class that orchestrates authentication operations"""

    def __init__(self, db: Session):
        self.db = db
        self.user_manager = UserManager(db)
        self.session_manager = SessionManager(db)
        self.token_manager = TokenManager(db)
        self.otp_manager = OTPManager(db)

    async def signup(self, request: SignupRequest, background_tasks: BackgroundTasks) -> APIResponse:
        """Handle user signup with OTP verification"""
        try:
            # Check if user already exists
            if self.user_manager.get_by_email(request.email):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="User already exists"
                )

            # ⚙️ If in DEBUG mode, skip OTP and create user directly
            if settings.DEBUG:
                pw_len = len(request.password.encode("utf-8")) if getattr(request, "password", None) else 0
                logger.info(f"[DEBUG signup] password provided: {bool(getattr(request, 'password', None))}, encoded_length={pw_len}")

                user = self.user_manager.create_user(
                    email=request.email,
                    password=request.password,
                    provider=AuthProvider.EMAIL
                )

                session = self.session_manager.create_session(user_id=user.id)
                token_payload = {
                    "sub": user.email,
                    "user_id": user.id,
                    "email": user.email
                }
                access_token = self.token_manager.create_access_token(token_payload, session.session_id)
                refresh_token = self.token_manager.create_refresh_token(user.id, session.session_id)

                return APIResponse(
                    success=True,
                    message="Signup successful (OTP skipped in DEBUG mode)",
                    data={
                        "access_token": access_token,
                        "refresh_token": refresh_token,
                        "token_type": "bearer",
                        "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
                        "user": {
                            "user_id": user.id,
                            "email": user.email,
                            "role": user.role,
                            "two_fa_enabled": user.two_fa_enabled,
                        }
                    }
                )


            otp, otp_code = self.otp_manager.create_otp(
                email=request.email,
                otp_type="signup",
            )

            # Send verification email
            background_tasks.add_task(
                EmailService.send_otp_email,
                request.email,
                otp_code,
                "signup"
            )

            if settings.DEBUG:
                logger.info(f"DEBUG - OTP for {request.email}: {otp_code}")

            return APIResponse(
                success=True,
                message=f"OTP sent to your email: {request.email}",
                data={
                    "email": request.email,
                    "expires_in_minutes": settings.OTP_EXPIRY_MINUTES
                }
            )

        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Signup error: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Signup failed"
            )

    async def verify_otp(self, request: VerifyOTPRequest, req: Request) -> APIResponse:
        """Verify OTP and create user account"""
        try:
            # Verify OTP
            is_valid, otp, additional_data = self.otp_manager.verify_otp(
                email=request.email,
                otp_code=request.otp,
                otp_type="signup"
            )

            # Get signup data
            provider = AuthProvider(additional_data.get("provider", "email"))
            # stored_password = additional_data.get("password")

            # Verify password matches
            # if stored_password != request.password:
            #     raise HTTPException(
            #         status_code=status.HTTP_400_BAD_REQUEST,
            #         detail="Password mismatch"
            #     )

            # Create user
            user = self.user_manager.create_user(
                email=request.email,
                password=request.password,
                provider=provider
            )

            # Create session
            user_agent = req.headers.get("user-agent")
            ip_address = req.client.host if req.client else None
            session = self.session_manager.create_session(
                user_id=user.id,
                user_agent=user_agent,
                ip_address=ip_address
            )

            # Generate tokens
            token_payload = {
                "sub": user.email,
                "user_id": user.id,
                "email": user.email
            }

            access_token = self.token_manager.create_access_token(
                token_payload,
                session.session_id
            )
            refresh_token = self.token_manager.create_refresh_token(
                user.id,
                session.session_id
            )

            # Update user login time
            self.user_manager.update_last_login(user)

            logger.info(f"User verified and created: {user.id}")

            return APIResponse(
                success=True,
                message="User created and verified successfully",
                data={
                    "access_token": access_token,
                    "refresh_token": refresh_token,
                    "token_type": "bearer",
                    "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
                    "user": {
                        "user_id": user.id,
                        "email": user.email,
                        "role": user.role,
                        "two_fa_enabled": user.two_fa_enabled,
                    }
                }
            )

        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"OTP verification error: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Verification failed"
            )

    async def login(self, request: LoginRequest, background_tasks: BackgroundTasks, req: Request) -> APIResponse:
        """Handle user login with optional 2FA"""
        try:
            user = self.user_manager.get_by_email(request.email)
            if not user:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid credentials"
                )

            # Check if account is email-based
            if user.provider != "email" or not user.hashed_password:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Please use social login for this account"
                )

            # Verify password
            if not self.user_manager.verify_password(user, request.password):
                # Increment login attempts
                self.user_manager.increment_login_attempts(user)
                if user.login_attempts >= 4:  # Will be 5 after increment
                    raise HTTPException(
                        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                        detail="Account locked due to too many failed attempts"
                    )
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid credentials"
                )

            # Reset login attempts on successful password verification
            self.user_manager.reset_login_attempts(user)

            # Check if 2FA is enabled
            if settings.ENABLE_2FA and user.two_fa_enabled:
                # Create OTP for 2FA
                additional_data = {
                    "user_id": user.id,
                    "user_agent": req.headers.get("user-agent"),
                    "ip_address": req.client.host if req.client else None
                }

                otp, otp_code = self.otp_manager.create_otp(
                    email=request.email,
                    otp_type="2fa",
                    user_id=user.id,
                    additional_data=additional_data
                )

                # Send 2FA email
                background_tasks.add_task(
                    EmailService.send_otp_email,
                    request.email,
                    otp_code,
                    "2fa"
                )

                if settings.DEBUG:
                    logger.info(f"DEBUG - 2FA OTP for {request.email}: {otp_code}")

                return APIResponse(
                    success=True,
                    message="2FA required. OTP sent to your email.",
                    data={
                        "requires_2fa": True,
                        "email": request.email,
                        "expires_in_minutes": settings.OTP_EXPIRY_MINUTES
                    }
                )

            # Regular login (no 2FA)
            return await self._complete_login(user, req)

        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Login error: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Login failed"
            )

    async def verify_2fa(self, request: Verify2FARequest) -> APIResponse:
        """Verify 2FA OTP and complete login"""
        try:
            # Verify 2FA OTP
            is_valid, otp, additional_data = self.otp_manager.verify_otp(
                email=request.email,
                otp_code=request.otp,
                otp_type="2fa"
            )

            # Get user
            user = self.user_manager.get_by_email(request.email)
            if not user:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="User not found"
                )

            # Create session
            session = self.session_manager.create_session(
                user_id=user.id,
                user_agent=additional_data.get("user_agent"),
                ip_address=additional_data.get("ip_address")
            )

            # Generate tokens
            token_payload = {
                "sub": user.email,
                "user_id": user.id,
                "email": user.email
            }

            access_token = self.token_manager.create_access_token(
                token_payload,
                session.session_id
            )
            refresh_token = self.token_manager.create_refresh_token(
                user.id,
                session.session_id
            )

            # Update last login
            self.user_manager.update_last_login(user)

            logger.info(f"2FA login completed: {user.id}")

            return APIResponse(
                success=True,
                message="2FA verification successful",
                data={
                    "access_token": access_token,
                    "refresh_token": refresh_token,
                    "token_type": "bearer",
                    "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
                    "user": {
                        "user_id": user.id,
                        "email": user.email,
                        "two_fa_enabled": user.two_fa_enabled,
                        "provider": user.provider
                    }
                }
            )

        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"2FA verification error: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="2FA verification failed"
            )

    async def _complete_login(self, user, req: Request) -> APIResponse:
        """Complete login process (create session and tokens)"""
        # Create session
        user_agent = req.headers.get("user-agent")
        ip_address = req.client.host if req.client else None
        session = self.session_manager.create_session(
            user_id=user.id,
            user_agent=user_agent,
            ip_address=ip_address
        )
        # Generate tokens
        token_payload = {
            "sub": user.email,
            "user_id": user.id,
            "email": user.email
        }

        access_token = self.token_manager.create_access_token(
            token_payload,
            session.session_id
        )
        refresh_token = self.token_manager.create_refresh_token(
            user.id,
            session.session_id
        )


        # Update last login
        self.user_manager.update_last_login(user)

        logger.info(f"User logged in: {user.id}")

        return APIResponse(
            success=True,
            message="Login successful",
            data={
                "access_token": access_token,
                "refresh_token": refresh_token,
                "token_type": "bearer",
                "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
                "user": {
                    "user_id": user.id,
                    "email": user.email,
                    "role": user.role,
                    "two_fa_enabled": user.two_fa_enabled
                }
            }
        )

    async def forgot_password(self, request: ForgotPasswordRequest, background_tasks: BackgroundTasks) -> APIResponse:
        """Send password reset OTP"""
        try:
            user = self.user_manager.get_by_email(request.email)

            # Always return success message for security
            success_response = APIResponse(
                success=True,
                message="If the email exists, a password reset code has been sent",
                data={"expires_in_minutes": settings.OTP_EXPIRY_MINUTES}
            )

            if not user or user.provider != "email":
                return success_response

            # Create reset OTP
            otp, otp_code = self.otp_manager.create_otp(
                email=request.email,
                otp_type="forgot_password",
                user_id=user.id
            )

            # Send reset email
            background_tasks.add_task(
                EmailService.send_otp_email,
                request.email,
                otp_code,
                "forgot_password"
            )

            if settings.DEBUG:
                logger.info(f"DEBUG - Reset OTP for {request.email}: {otp_code}")

            logger.info(f"Password reset requested for: {request.email}")
            return success_response

        except Exception as e:
            logger.error(f"Forgot password error: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Password reset request failed"
            )

    async def reset_password(self, request: ResetPasswordRequest) -> APIResponse:
        """Reset password using OTP"""
        try:
            # Verify reset OTP
            is_valid, otp, additional_data = self.otp_manager.verify_otp(
                email=request.email,
                otp_code=request.otp,
                otp_type="forgot_password"
            )

            # Get user
            user = self.user_manager.get_by_email(request.email)
            if not user:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="User not found"
                )

            # Update password
            self.user_manager.update_password(user, request.new_password)

            # Invalidate all user sessions for security
            self.session_manager.invalidate_all_user_sessions(user.id)

            logger.info(f"Password reset successful for user: {user.id}")

            return APIResponse(
                success=True,
                message="Password reset successful. Please login with your new password."
            )

        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Reset password error: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Password reset failed"
            )

    async def refresh_token(self, request: RefreshTokenRequest) -> APIResponse:
        """Refresh access token using refresh token"""
        try:
            refresh_token_obj, payload = self.token_manager.validate_refresh_token(
                request.refresh_token
            )


            user_id = payload.get("sub")
            session_id = payload.get("session_id")

            # Get user
            user = self.user_manager.get_by_id(user_id)
            if not user:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="User not found"
                )

            # Verify session is still active
            session = self.session_manager.get_session_by_user(user_id, session_id)
            if not session:
                self.token_manager.revoke_refresh_token(refresh_token_obj.token_id)
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Session expired"
                )

            self.session_manager.update_session_activity(session.session_id)

            # Generate new access token
            token_payload = {
                "sub": user.email,
                "user_id": user.id,
                "email": user.email,
                "name": user.name,
                "role": user.role.value
            }

            new_access_token = self.token_manager.create_access_token(
                token_payload,
                session.session_id
            )

            logger.info(f"Token refreshed for user: {user_id}")

            return APIResponse(
                success=True,
                message="Token refreshed successfully",
                data={
                    "access_token": new_access_token,
                    "token_type": "bearer",
                    "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
                }
            )

        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Token refresh error: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Token refresh failed"
            )

    async def google_login(self, code: str, req: Request) -> APIResponse:
        """Handle Google OAuth login"""
        try:
            # Exchange code for tokens
            token_data = await GoogleOAuthService.exchange_code_for_tokens(code)

            # Get user info
            user_info = await GoogleOAuthService.get_user_info(token_data["access_token"])

            # Check if user exists
            user = self.user_manager.get_by_google_id(user_info["id"])

            if not user:
                # Create new user
                user = self.user_manager.create_user(
                    email=user_info["email"],
                    provider=AuthProvider.GOOGLE,
                    google_id=user_info["id"],
                    name=user_info.get("name", ""),
                    picture=user_info.get("picture")
                )
            else:
                # Update existing user info
                self.user_manager.update_user(
                    user,
                    name=user_info.get("name", user.name),
                    picture=user_info.get("picture", user.picture)
                )

            # Complete login
            return await self._complete_login(user, req)

        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Google login error: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Google authentication failed"
            )