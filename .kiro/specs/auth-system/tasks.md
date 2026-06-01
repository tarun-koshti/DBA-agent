# Implementation Plan: Auth System

## Overview

Implement a FastAPI-based authentication system as a modular `auth/` package with signup, OTP verification, and JWT login endpoints. The implementation connects to the existing MySQL instance targeting the `user_data` database, uses bcrypt for password hashing, and provides a reusable `get_current_user` dependency for protecting future routes.

## Tasks

- [x] 1. Set up project structure and dependencies
  - [x] 1.1 Add new dependencies to requirements.txt
    - Add fastapi, uvicorn[standard], passlib[bcrypt], pyjwt, python-multipart, pydantic[email]
    - Add httpx and hypothesis as dev/test dependencies
    - _Requirements: 7.2_

  - [x] 1.2 Create the auth/ package structure
    - Create `auth/__init__.py`, `auth/models.py`, `auth/schemas.py`, `auth/routes.py`, `auth/dependencies.py`
    - _Requirements: 7.2_

  - [x] 1.3 Add JWT_SECRET and JWT_ALGORITHM to .env
    - Add `JWT_SECRET=your_jwt_secret_key_here` and `JWT_ALGORITHM=HS256` to the .env file
    - _Requirements: 4.3_

- [x] 2. Implement database layer (auth/models.py)
  - [x] 2.1 Create SQLAlchemy User model and database engine
    - Define the User model with all fields (id, name, email, password_hash, role, is_active, created_at)
    - Configure engine using MYSQL_URL + "user_data"
    - Create SessionLocal factory and Base declarative base
    - Implement `get_db()` dependency with try/finally session management
    - _Requirements: 6.1, 6.3, 6.4, 6.5_

- [x] 3. Implement Pydantic schemas (auth/schemas.py)
  - [x] 3.1 Create request and response validation models
    - Define UserSignup (name, email as EmailStr, password)
    - Define UserVerifyOTP (email as EmailStr, otp)
    - Define UserLogin (email as EmailStr, password)
    - Define TokenResponse (access_token, token_type, id, name, email, role)
    - _Requirements: 1.4, 3.1_

- [x] 4. Implement security dependencies (auth/dependencies.py)
  - [x] 4.1 Implement password hashing and verification functions
    - Create CryptContext with bcrypt scheme
    - Implement `hash_password(password: str) -> str`
    - Implement `verify_password(plain: str, hashed: str) -> bool`
    - _Requirements: 5.1, 5.2, 5.3_

  - [x]* 4.2 Write property tests for password hashing
    - **Property 1: Password hash round-trip**
    - **Property 2: Password hash non-identity**
    - **Property 4: Wrong password rejection**
    - **Validates: Requirements 5.2, 5.3, 5.4**

  - [x] 4.3 Implement JWT token creation and validation
    - Implement `create_access_token(user_id: int, role: str) -> str` with 24h expiration
    - Implement `get_current_user` dependency using OAuth2PasswordBearer
    - Load JWT_SECRET and JWT_ALGORITHM from environment variables
    - _Requirements: 4.1, 4.2, 4.3, 4.4, 4.5, 4.6_

  - [x]* 4.4 Write property tests for JWT token management
    - **Property 3: JWT token round-trip**
    - **Property 8: Invalid token rejection**
    - **Validates: Requirements 4.1, 4.5**

- [x] 5. Checkpoint - Verify core security functions
  - Ensure all tests pass, ask the user if questions arise.

- [x] 6. Implement route handlers (auth/routes.py)
  - [x] 6.1 Implement POST /signup endpoint
    - Check email uniqueness against database
    - Hash password before storage
    - Create user with is_active=False and default role "dba_operator"
    - Return success message
    - _Requirements: 1.1, 1.2, 1.3, 1.5_

  - [x] 6.2 Implement POST /verify-otp endpoint
    - Validate OTP equals "123456" (hardcoded)
    - Look up user by email, return 404 if not found
    - Set is_active=True and commit
    - Return success message
    - _Requirements: 2.1, 2.2, 2.3_

  - [x] 6.3 Implement POST /login endpoint
    - Look up user by email, verify password hash
    - Check is_active status, return 403 if inactive
    - Generate JWT token and return TokenResponse
    - _Requirements: 3.1, 3.2, 3.3_

  - [x]* 6.4 Write property tests for route handlers
    - **Property 5: Signup email uniqueness enforcement**
    - **Property 6: Inactive account login rejection**
    - **Property 7: Invalid OTP rejection**
    - **Validates: Requirements 1.2, 2.2, 3.3, 6.3**

- [x] 7. Create application entry point (main.py)
  - [x] 7.1 Create main.py with FastAPI app and router mounting
    - Initialize FastAPI application with title
    - Call Base.metadata.create_all(bind=engine) for auto table creation
    - Include auth_router
    - _Requirements: 6.2, 7.1, 7.3_

- [x] 8. Checkpoint - Full integration verification
  - Ensure all tests pass, ask the user if questions arise.

- [x]* 9. Write integration tests for the full auth flow
  - [x]* 9.1 Write integration test for signup → verify-otp → login flow
    - Test complete happy path with TestClient
    - Verify database state after each step
    - _Requirements: 1.1, 2.1, 3.1_

  - [x]* 9.2 Write integration tests for error cases
    - Test duplicate email signup (400)
    - Test login with wrong password (401)
    - Test login with inactive account (403)
    - Test verify-otp with non-existent email (404)
    - _Requirements: 1.2, 2.3, 3.2, 3.3_

- [x] 10. Final checkpoint - Ensure all tests pass
  - Ensure all tests pass, ask the user if questions arise.

## Task Dependency Graph

```json
{
  "waves": [
    {
      "wave": 1,
      "tasks": ["1"],
      "description": "Set up project structure and dependencies"
    },
    {
      "wave": 2,
      "tasks": ["2", "3"],
      "description": "Implement database layer and Pydantic schemas"
    },
    {
      "wave": 3,
      "tasks": ["4"],
      "description": "Implement security dependencies (password hashing, JWT)"
    },
    {
      "wave": 4,
      "tasks": ["5"],
      "description": "Checkpoint - verify core security functions"
    },
    {
      "wave": 5,
      "tasks": ["6", "7"],
      "description": "Implement route handlers and application entry point"
    },
    {
      "wave": 6,
      "tasks": ["8"],
      "description": "Checkpoint - full integration verification"
    },
    {
      "wave": 7,
      "tasks": ["9"],
      "description": "Write integration tests"
    },
    {
      "wave": 8,
      "tasks": ["10"],
      "description": "Final checkpoint"
    }
  ]
}
```

## Notes

- Tasks marked with `*` are optional and can be skipped for faster MVP
- The implementation uses Python with FastAPI, SQLAlchemy, passlib, and PyJWT
- The OTP is hardcoded to "123456" as a placeholder for future real OTP integration
- Property tests use the `hypothesis` library for Python
- All endpoints are mounted under `/api/auth` prefix
- The `get_current_user` dependency is ready for use on future protected endpoints
