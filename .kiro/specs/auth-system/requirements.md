# Requirements Document

## Introduction

This document defines the requirements for a FastAPI-based user authentication system integrated into the DBA Agent project. The system provides user registration with email uniqueness enforcement, a hardcoded OTP verification flow to activate accounts, and JWT-based login with role-embedded tokens. The authentication layer connects to the existing MySQL instance via SQLAlchemy, targeting a dedicated `user_data` database schema.

## Glossary

- **Auth_System**: The FastAPI-based authentication module providing signup, OTP verification, and login endpoints
- **User**: A registered entity in the `user_data.users` table with credentials and activation status
- **OTP**: One-Time Password — a hardcoded verification code ("123456") used to activate accounts
- **JWT**: JSON Web Token — a stateless signed token containing user identity and role claims
- **Password_Hash**: A bcrypt-hashed representation of the user's plain text password
- **Token_Payload**: The decoded JWT content containing user `id`, `role`, and `exp` (expiration) claims
- **get_current_user**: A reusable FastAPI dependency that validates Bearer tokens and returns the authenticated user

## Requirements

### Requirement 1: User Registration

**User Story:** As a new user, I want to register an account with my name, email, and password, so that I can gain access to the DBA Agent system.

#### Acceptance Criteria

1. WHEN a user submits valid signup data (name, email, password), THE Auth_System SHALL create a new user record with `is_active=False` and return a success message
2. WHEN a user submits a signup request with an email that already exists in the database, THE Auth_System SHALL reject the request with HTTP 400 and message "Email already registered"
3. THE Auth_System SHALL hash the user's password using bcrypt before storing it in the database
4. THE Auth_System SHALL validate that the email field conforms to a valid email format
5. THE Auth_System SHALL assign the default role "dba_operator" to newly registered users

### Requirement 2: OTP Verification

**User Story:** As a registered user, I want to verify my account using an OTP code, so that my account becomes active and I can log in.

#### Acceptance Criteria

1. WHEN a user submits the correct OTP code ("123456") with a valid registered email, THE Auth_System SHALL set the user's `is_active` field to True and return a success message
2. WHEN a user submits an incorrect OTP code, THE Auth_System SHALL reject the request with HTTP 400 and message "Invalid OTP code"
3. WHEN a user submits an OTP verification request with an email that does not exist in the database, THE Auth_System SHALL reject the request with HTTP 404 and message "User not found"

### Requirement 3: User Login

**User Story:** As a verified user, I want to log in with my email and password, so that I can receive an access token for authenticated API calls.

#### Acceptance Criteria

1. WHEN a user submits valid credentials (email and password) for an active account, THE Auth_System SHALL return a TokenResponse containing access_token, token_type, id, name, email, and role
2. WHEN a user submits an email that does not exist or a password that does not match, THE Auth_System SHALL reject the request with HTTP 401 and message "Invalid email or password"
3. WHEN a user submits valid credentials but the account has `is_active=False`, THE Auth_System SHALL reject the request with HTTP 403 and message "Account not verified. Please verify your OTP first."

### Requirement 4: JWT Token Management

**User Story:** As a developer, I want JWT tokens to contain user identity and role information with a defined expiration, so that I can implement stateless authentication for protected endpoints.

#### Acceptance Criteria

1. THE Auth_System SHALL create JWT tokens containing the user's `id` and `role` in the payload
2. THE Auth_System SHALL set JWT token expiration to 24 hours from creation time
3. THE Auth_System SHALL sign JWT tokens using the `JWT_SECRET` environment variable with the HS256 algorithm
4. WHEN a valid non-expired JWT token is presented, THE get_current_user dependency SHALL decode it and return the corresponding User object
5. WHEN an invalid or expired JWT token is presented, THE get_current_user dependency SHALL raise HTTP 401 Unauthorized
6. WHEN a JWT token references a user that no longer exists in the database, THE get_current_user dependency SHALL raise HTTP 401 Unauthorized

### Requirement 5: Password Security

**User Story:** As a security-conscious developer, I want passwords to be securely hashed and verified, so that user credentials are protected even if the database is compromised.

#### Acceptance Criteria

1. THE Auth_System SHALL hash passwords using bcrypt via the passlib CryptContext
2. FOR ALL non-empty password strings, THE Auth_System SHALL produce a hash that is not equal to the original plain text
3. FOR ALL password and hash pairs produced by the system, verifying the original password against its hash SHALL return True
4. FOR ALL distinct passwords A and B, verifying password B against the hash of password A SHALL return False

### Requirement 6: Database Schema and Connectivity

**User Story:** As a developer, I want the authentication system to use a well-defined database schema with proper session management, so that data integrity is maintained.

#### Acceptance Criteria

1. THE Auth_System SHALL connect to MySQL using the `MYSQL_URL` environment variable targeting the `user_data` database
2. THE Auth_System SHALL auto-create the `users` table on application startup if it does not exist
3. THE Auth_System SHALL enforce a unique index on the `email` column in the `users` table
4. THE Auth_System SHALL use a `get_db()` dependency that yields a database session and closes it via try/finally
5. THE Auth_System SHALL store user records with fields: id (auto-increment PK), name, email, password_hash, role, is_active, and created_at

### Requirement 7: API Structure and Application Setup

**User Story:** As a developer, I want a modular authentication package with a clear entry point, so that the auth system is maintainable and extensible.

#### Acceptance Criteria

1. THE Auth_System SHALL expose all authentication endpoints under the `/api/auth` route prefix
2. THE Auth_System SHALL be structured as an `auth/` package with separate modules for models, schemas, routes, and dependencies
3. THE Auth_System SHALL provide a `main.py` entry point that creates the FastAPI application and mounts the auth router
4. THE Auth_System SHALL provide a reusable `get_current_user` dependency for protecting future endpoints via OAuth2PasswordBearer
