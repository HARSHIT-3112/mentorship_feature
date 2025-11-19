# FastAPI Authentication Service

A comprehensive, production-ready authentication service built with FastAPI, featuring JWT tokens, session management, OAuth integration, role-based access control, and creator application system.

## 🌟 Features

- **JWT Authentication** with access and refresh tokens
- **Session Management** with Redis integration
- **Google OAuth** social authentication
- **Multi-factor Authentication (2FA)** with OTP
- **Role-based Access Control** (User, Creator, Admin)
- **Creator Application System** with admin approval workflow
- **Email Verification** with OTP
- **Password Reset** functionality
- **Profile Management** with completion tracking
- **Admin Dashboard** with comprehensive user management

## 🚀 Quick Start

### Prerequisites

- Python 3.8+
- SQLite (included)

### Installation

1. **Clone the repository**
```bash
git clone <your-repo>
cd fastapi-auth-service
```

2. **Install dependencies**
```bash
pip install fastapi uvicorn sqlalchemy passlib[bcrypt] python-jose[cryptography] python-multipart redis pydantic[email]
```

3. **Configure environment variables**
Create a `config.py` file with your settings:
```python
DATABASE_URL = "sqlite:///./test.db"
SECRET_KEY = "your-secret-key-here"
ACCESS_TOKEN_EXPIRE_MINUTES = 30
REFRESH_TOKEN_EXPIRE_DAYS = 7
REDIS_URL = "redis://localhost:6379"
GOOGLE_CLIENT_ID = "your-google-client-id"
GOOGLE_CLIENT_SECRET = "your-google-client-secret"
```

4. **Run the application**
```bash
uvicorn main:app --reload
```

The API will be available at `http://localhost:8000`
- API Documentation: `http://localhost:8000/docs`
- ReDoc Documentation: `http://localhost:8000/redoc`



## 🏗️ Database Schema

### Users Table
- `id`: Primary key (UUID)
- `email`: Unique email address
- `username`: Unique username (optional)
- `name`: Display name
- `hashed_password`: Bcrypt hashed password
- `provider`: Authentication provider (email/google)
- `google_id`: Google account ID
- `role`: User role (user/creator/admin)
- `is_verified`: Email verification status
- `two_fa_enabled`: 2FA status
- `is_profile_complete`: Profile completion status
- `creator_*`: Creator-specific fields

### Sessions Table
- `id`: Primary key
- `session_id`: Unique session identifier
- `user_id`: Foreign key to users
- `device_info`: Client device information
- `ip_address`: Client IP address
- `is_active`: Session active status

### Refresh Tokens Table
- `id`: Primary key
- `token_id`: Unique token identifier
- `user_id`: Foreign key to users
- `session_id`: Foreign key to sessions
- `expires_at`: Token expiration time
- `is_revoked`: Revocation status

### OTPs Table
- `id`: Primary key
- `user_id`: Foreign key to users (nullable)
- `email`: Target email address
- `otp_code`: 6-digit OTP code
- `otp_type`: Type (signup/2fa/forgot_password)
- `expires_at`: OTP expiration time

### Creator Applications Table
- `id`: Primary key
- `user_id`: Foreign key to users
- `bio`: Creator biography
- `category`: Creator category
- `experience_years`: Years of experience
- `portfolio_url`: Portfolio URL
- `why_creator`: Application reason
- `status`: Application status
- `reviewed_by`: Admin who reviewed

## ⚙️ Configuration

### Environment Variables
```python
# Database
DATABASE_URL = "sqlite:///./test.db"

# JWT Settings
SECRET_KEY = "your-super-secret-key-here"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30
REFRESH_TOKEN_EXPIRE_DAYS = 7

# OTP Settings
OTP_LENGTH = 6
OTP_EXPIRY_MINUTES = 10
MAX_OTP_ATTEMPTS = 3

# Session Settings
MAX_SESSIONS_PER_USER = 5

# Google OAuth
GOOGLE_CLIENT_ID = "your-google-client-id"
GOOGLE_CLIENT_SECRET = "your-google-client-secret"

# Application Settings
DEBUG = True
ENABLE_2FA = True
```

## 🔒 Security Features

- **JWT Tokens** with expiration
- **Refresh Token Rotation**
- **Session Management** with device tracking
- **Rate Limiting** on OTP attempts
- **Password Hashing** with bcrypt
- **CORS** configuration
- **Input Validation** with Pydantic
- **SQL Injection Protection** with SQLAlchemy ORM
- **Role-based Access Control**

## 🚨 Error Handling

### Common HTTP Status Codes
- `200`: Success
- `201`: Created
- `400`: Bad Request (validation errors)
- `401`: Unauthorized (invalid credentials)
- `403`: Forbidden (insufficient permissions)
- `404`: Not Found
- `409`: Conflict (duplicate data)
- `422`: Unprocessable Entity (validation errors)
- `429`: Too Many Requests (rate limiting)
- `500`: Internal Server Error

### Error Response Format
```json
{
  "detail": "Error message here"
}
```

## 🧪 Testing

### Using Postman/Insomnia
1. Import the endpoints from `/docs` (OpenAPI spec)
2. Set up environment variables for base URL and tokens
3. Test the complete authentication flow

### Example Test Flow
1. **Signup**: `POST /auth/signup`
2. **Verify OTP**: `POST /auth/verify-otp`
3. **Get Profile**: `GET /users/profile`
4. **Update Profile**: `PATCH /users/profile`
5. **Apply for Creator**: `POST /users/creator/apply`
6. **Admin Review**: `PUT /admin/applications/{id}/review`

## 📝 Development Notes

### User Roles & Permissions
- **User**: Basic account access, can apply for creator status
- **Creator**: Can access creator dashboard and features
- **Admin**: Full system access, can manage users and applications

### Session Management
- Maximum 5 sessions per user (configurable)
- Automatic cleanup of expired sessions
- Device and IP tracking for security

### Profile Completion
- Required fields: name, bio, location
- Optional fields: website, phone, date_of_birth
- Tracks completion percentage
- Required for creator applications