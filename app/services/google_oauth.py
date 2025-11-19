import httpx
from app.config import settings
from app.utils.auth import TokenUtils
from fastapi import HTTPException, status
from urllib.parse import urlencode
from typing import Dict, Any
import logging

logger = logging.getLogger(__name__)


class GoogleOAuthService:
    """Service class for Google OAuth operations"""

    GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
    GOOGLE_USERINFO_URL = "https://www.googleapis.com/oauth2/v2/userinfo"
    GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/auth"

    @staticmethod
    def generate_auth_url(state: str = None) -> str:
        """Generate Google OAuth authorization URL"""
        if not settings.GOOGLE_CLIENT_ID or not settings.GOOGLE_CLIENT_SECRET:
            raise HTTPException(
                status_code=status.HTTP_501_NOT_IMPLEMENTED,
                detail="Google OAuth not configured"
            )

        if not state:
            state = TokenUtils.generate_state()

        params = {
            "client_id": settings.GOOGLE_CLIENT_ID,
            "response_type": "code",
            "redirect_uri": settings.GOOGLE_REDIRECT_URI,
            "scope": "openid email profile",
            "state": state,
            "access_type": "offline",
            "prompt": "consent"
        }

        auth_url = f"{GoogleOAuthService.GOOGLE_AUTH_URL}?{urlencode(params)}"
        logger.info("Generated Google auth URL")
        return auth_url

    @staticmethod
    async def exchange_code_for_tokens(code: str) -> Dict[str, Any]:
        """Exchange authorization code for access token"""
        data = {
            "client_id": settings.GOOGLE_CLIENT_ID,
            "client_secret": settings.GOOGLE_CLIENT_SECRET,
            "code": code,
            "grant_type": "authorization_code",
            "redirect_uri": settings.GOOGLE_REDIRECT_URI,
        }

        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    GoogleOAuthService.GOOGLE_TOKEN_URL,
                    data=data,
                    timeout=30
                )
                response.raise_for_status()
                return response.json()
        except httpx.HTTPError as e:
            logger.error(f"Failed to exchange code for tokens: {str(e)}")
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Failed to exchange authorization code"
            )

    @staticmethod
    async def get_user_info(access_token: str) -> Dict[str, Any]:
        """Get user information from Google"""
        headers = {"Authorization": f"Bearer {access_token}"}

        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    GoogleOAuthService.GOOGLE_USERINFO_URL,
                    headers=headers,
                    timeout=30
                )
                response.raise_for_status()
                user_data = response.json()

                if "email" not in user_data:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="Failed to retrieve user email"
                    )

                return user_data
        except httpx.HTTPError as e:
            logger.error(f"Failed to get user info: {str(e)}")
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Failed to retrieve user information"
            )