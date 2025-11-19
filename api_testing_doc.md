## 📖 API Documentation

### Authentication Endpoints

#### 1. User Signup
**POST** `/auth/signup`

Start the registration process by providing an email. An OTP will be sent for verification.

```json
{
  "email": "user@example.com"
}
```

**Response:**
```json
{
  "success": true,
  "message": "OTP sent to email",
  "data": {
    "email": "user@example.com",
    "expires_in": "10 minutes"
  }
}
```

#### 2. Verify OTP & Complete Signup
**POST** `/auth/verify-otp`

Verify the OTP and complete user registration.

```json
{
  "email": "user@example.com",
  "otp": "123456",
  "password": "securepassword123"
}
```

**Response:**
```json
{
  "success": true,
  "message": "User created and logged in",
  "data": {
    "access_token": "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9...",
    "refresh_token": "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9...",
    "token_type": "bearer",
    "expires_in": 1800,
    "user": {
      "user_id": "uuid-here",
      "email": "user@example.com",
      "role": "user"
    }
  }
}
```

#### 3. User Login
**POST** `/auth/login`

Authenticate with email and password.

```json
{
  "email": "user@example.com",
  "password": "securepassword123"
}
```

**Response (without 2FA):**
```json
{
  "success": true,
  "message": "Login successful",
  "data": {
    "access_token": "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9...",
    "refresh_token": "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9...",
    "token_type": "bearer",
    "expires_in": 1800,
    "user": {
      "user_id": "uuid-here",
      "email": "user@example.com",
      "role": "user"
    }
  }
}
```

**Response (with 2FA enabled):**
```json
{
  "success": true,
  "message": "2FA required",
  "data": {
    "requires_2fa": true,
    "email": "user@example.com"
  }
}
```

#### 4. Verify 2FA
**POST** `/auth/verify-2fa`

Complete login when 2FA is enabled.

```json
{
  "email": "user@example.com",
  "otp": "123456"
}
```

#### 5. Refresh Token
**POST** `/auth/refresh`

Get a new access token using refresh token.

```json
{
  "refresh_token": "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9..."
}
```

#### 6. Forgot Password
**POST** `/auth/forgot-password`

Request password reset OTP.

```json
{
  "email": "user@example.com"
}
```

#### 7. Reset Password
**POST** `/auth/reset-password`

Reset password using OTP.

```json
{
  "email": "user@example.com",
  "otp": "123456",
  "new_password": "newsecurepassword123"
}
```

#### 8. Enable 2FA
**POST** `/auth/enable-2fa`

**Headers:** `Authorization: Bearer <access_token>`

```json
{
  "password": "currentpassword"
}
```

#### 9. Disable 2FA
**POST** `/auth/disable-2fa`

**Headers:** `Authorization: Bearer <access_token>`

```json
{
  "password": "currentpassword"
}
```

### Google OAuth Endpoints

#### 10. Get Google Auth URL
**GET** `/auth/google/url`

Get Google OAuth authorization URL.

**Response:**
```json
{
  "success": true,
  "message": "Google auth URL generated",
  "data": {
    "auth_url": "https://accounts.google.com/o/oauth2/auth?..."
  }
}
```

#### 11. Google OAuth Callback
**GET** `/auth/google/callback?code=<auth_code>&state=<state>`

Handle Google OAuth callback after user authorization.

### Session Management Endpoints

#### 12. Logout Current Session
**POST** `/auth/logout`

**Headers:** `Authorization: Bearer <access_token>`

```json
{
  "success": true,
  "message": "Logged out successfully"
}
```

#### 13. Logout All Sessions
**POST** `/auth/logout-all`

**Headers:** `Authorization: Bearer <access_token>`

```json
{
  "success": true,
  "message": "Logged out from 3 sessions successfully"
}
```

#### 14. Get User Sessions
**GET** `/auth/sessions`

**Headers:** `Authorization: Bearer <access_token>`

**Response:**
```json
{
  "success": true,
  "message": "Sessions retrieved successfully",
  "data": {
    "sessions": [
      {
        "session_id": "session-uuid",
        "device_info": "Chrome/Windows",
        "ip_address": "192.168.1.1",
        "is_active": true,
        "created_at": "2025-01-01T00:00:00Z",
        "last_active": "2025-01-01T12:00:00Z",
        "is_current": true
      }
    ],
    "total_sessions": 1,
    "max_sessions": 5
  }
}
```

#### 15. Logout Specific Session
**DELETE** `/auth/sessions/{session_id}`

**Headers:** `Authorization: Bearer <access_token>`

### User Management Endpoints

#### 16. Get User Profile
**GET** `/users/profile`

**Headers:** `Authorization: Bearer <access_token>`

**Response:**
```json
{
  "success": true,
  "message": "User profile retrieved",
  "data": {
    "profile": {
      "user_id": "uuid-here",
      "username": "johndoe",
      "name": "John Doe",
      "email": "john@example.com",
      "picture": "https://...",
      "provider": "email",
      "role": "user",
      "bio": "Software developer",
      "location": "New York",
      "website": "https://johndoe.com",
      "phone": "+1234567890",
      "date_of_birth": "1990-01-01T00:00:00Z",
      "is_profile_complete": true,
      "is_profile_public": true,
      "created_at": "2025-01-01T00:00:00Z",
      "last_login": "2025-01-01T12:00:00Z",
      "interests": ["programming", "music"],
      "creator_bio": null,
      "creator_category": null,
      "creator_experience_years": null,
      "creator_portfolio_url": null,
      "creator_approved_at": null
    }
  }
}
```

#### 17. Update User Profile
**PATCH** `/users/profile`

**Headers:** `Authorization: Bearer <access_token>`

```json
{
  "name": "John Doe Updated",
  "bio": "Senior Software Developer",
  "location": "San Francisco",
  "website": "https://johndoe.dev",
  "interests": ["programming", "ai", "music"]
}
```

#### 18. Get Profile Completion Status
**GET** `/users/profile-completion`

**Headers:** `Authorization: Bearer <access_token>`

**Response:**
```json
{
  "success": true,
  "message": "Profile completion status retrieved",
  "data": {
    "completion": {
      "is_complete": true,
      "completion_percentage": 85,
      "missing_fields": [],
      "required_fields": ["name", "bio", "location"],
      "optional_fields": ["website", "phone", "date_of_birth"]
    }
  }
}
```

#### 19. Get Users List
**GET** `/users?skip=0&limit=50&search=john&role=creator`

**Query Parameters:**
- `skip`: Number of users to skip (pagination)
- `limit`: Number of users to return (max 100)
- `search`: Search by name, username, or email
- `role`: Filter by user role (user, creator, admin)

#### 20. Get User by ID
**GET** `/users/{user_id}`

**Headers (optional):** `Authorization: Bearer <access_token>`

Returns full profile if requesting own profile, public profile otherwise.

#### 21. Get Public User Profile
**GET** `/users/{user_id}/public`

Get public profile without authentication (if profile is public).

### Creator Application Endpoints

#### 22. Apply for Creator Status
**POST** `/users/creator/apply`

**Headers:** `Authorization: Bearer <access_token>`

```json
{
  "bio": "I am a content creator with 5 years of experience in digital marketing and video production. I specialize in creating educational content about technology and entrepreneurship.",
  "category": "Technology",
  "experience_years": 5,
  "portfolio_url": "https://myportfolio.com",
  "why_creator": "I want to become a creator to share my knowledge and help others learn about technology while building a sustainable creative business."
}
```

#### 23. Get My Creator Applications
**GET** `/users/creator/application`

**Headers:** `Authorization: Bearer <access_token>`

**Response:**
```json
{
  "success": true,
  "message": "Creator applications retrieved",
  "data": {
    "applications": [
      {
        "id": "application-uuid",
        "user_id": "user-uuid",
        "bio": "I am a content creator...",
        "category": "Technology",
        "experience_years": 5,
        "portfolio_url": "https://myportfolio.com",
        "why_creator": "I want to become a creator...",
        "status": "pending",
        "applied_at": "2025-01-01T00:00:00Z",
        "reviewed_at": null,
        "reviewed_by": null,
        "review_notes": null
      }
    ],
    "total": 1
  }
}
```

#### 24. Check Creator Eligibility
**GET** `/users/creator/eligibility`

**Headers:** `Authorization: Bearer <access_token>`

**Response:**
```json
{
  "success": true,
  "message": "Creator eligibility checked",
  "data": {
    "eligible": true,
    "message": "Eligible to apply",
    "profile_complete": true,
    "current_role": "user"
  }
}
```

### Creator Dashboard

#### 25. Get Creator Dashboard
**GET** `/creators/dashboard`

**Headers:** `Authorization: Bearer <access_token>` (Creator or Admin role required)

**Response:**
```json
{
  "success": true,
  "message": "Creator dashboard data retrieved",
  "data": {
    "dashboard": {
      "user_id": "uuid-here",
      "name": "John Doe",
      "username": "johndoe",
      "creator_since": "2025-01-01T00:00:00Z",
      "category": "Technology",
      "experience_years": 5,
      "bio": "Content creator specializing in tech",
      "portfolio_url": "https://portfolio.com",
      "profile_complete": true,
      "is_profile_public": true
    }
  }
}
```

### Admin Endpoints

#### 26. Get System Statistics
**GET** `/admin/stats`

**Headers:** `Authorization: Bearer <access_token>` (Admin role required)

**Response:**
```json
{
  "system_info": {
    "database_type": "PostgreSQL",
    "authentication_method": "JWT + Database",
    "2fa_enabled": true,
    "max_sessions_per_user": 5
  },
  "user_stats": {
    "total_users": 1250,
    "regular_users": 1180,
    "creators": 65,
    "admins": 5,
    "email_users": 1100,
    "google_users": 150,
    "users_with_2fa": 350,
    "completed_profiles": 980,
    "public_profiles": 890,
    "recent_registrations_7d": 45
  },
  "session_stats": {
    "total_sessions": 2340,
    "active_sessions": 1890,
    "inactive_sessions": 450
  },
  "token_stats": {
    "total_refresh_tokens": 3210,
    "active_refresh_tokens": 1890,
    "revoked_refresh_tokens": 1320
  },
  "application_stats": {
    "total_applications": 85,
    "pending_applications": 12,
    "approved_applications": 65,
    "rejected_applications": 8
  }
}
```

#### 27. Get Creator Applications (Admin)
**GET** `/admin/applications?status=pending&skip=0&limit=50`

**Headers:** `Authorization: Bearer <access_token>` (Admin role required)

**Query Parameters:**
- `status`: Filter by application status (pending, approved, rejected)
- `skip`: Pagination offset
- `limit`: Number of applications to return

#### 28. Get Specific Creator Application
**GET** `/admin/applications/{application_id}`

**Headers:** `Authorization: Bearer <access_token>` (Admin role required)

#### 29. Review Creator Application
**PUT** `/admin/applications/{application_id}/review`

**Headers:** `Authorization: Bearer <access_token>` (Admin role required)

```json
{
  "status": "approved",
  "review_notes": "Excellent portfolio and clear demonstration of expertise in technology content creation."
}
```

#### 30. Get All Users (Admin)
**GET** `/admin/users?role=creator&skip=0&limit=50&search=john`

**Headers:** `Authorization: Bearer <access_token>` (Admin role required)

#### 31. Update User Role
**PUT** `/admin/users/{user_id}/role`

**Headers:** `Authorization: Bearer <access_token>` (Admin role required)

```json
{
  "new_role": "creator"
}
```

#### 32. Delete User (Admin)
**DELETE** `/admin/users/{user_id}`

**Headers:** `Authorization: Bearer <access_token>` (Admin role required)

#### 33. Cleanup Expired Data
**POST** `/admin/cleanup`

**Headers:** `Authorization: Bearer <access_token>` (Admin role required)

Cleans up expired sessions, tokens, and OTPs.

#### 34. Get Admin Dashboard
**GET** `/admin/dashboard`

**Headers:** `Authorization: Bearer <access_token>` (Admin role required)

## 🔐 Authentication Flow

### Standard Email/Password Flow
1. **Signup**: `POST /auth/signup` → Email OTP sent
2. **Verify**: `POST /auth/verify-otp` → User created, tokens issued
3. **Login**: `POST /auth/login` → Tokens issued (or 2FA required)
4. **2FA**: `POST /auth/verify-2fa` (if enabled) → Tokens issued
5. **Refresh**: `POST /auth/refresh` → New access token

### Google OAuth Flow
1. **Get URL**: `GET /auth/google/url` → Authorization URL
2. **Redirect**: User authorizes on Google
3. **Callback**: `GET /auth/google/callback` → Tokens issued

### Token Usage
Include the access token in the Authorization header:
```
Authorization: Bearer eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9...
```