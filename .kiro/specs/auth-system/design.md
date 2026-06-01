# Design Document: Auth System

## Overview

This feature adds a FastAPI-based user authentication system to the existing DBA agent project. The system provides user signup with email uniqueness enforcement, a hardcoded OTP verification flow to activate accounts, and JWT-based login with role-embedded tokens. The authentication layer connects to the existing MySQL instance via SQLAlchemy, targeting a dedicated `user_data` database schema, and exposes a reusable security dependency for protecting future endpoints.

The design introduces a modular `auth/` package with clear separation between database models, Pydantic schemas, route handlers, and security dependencies. A new `main.py` at the project root serves as the FastAPI application entry point, mounting the auth router under `/api/auth`.

## Architecture

```mermaid
graph TD
    Client[HTTP Client] --> FastAPI[FastAPI App - main.py]
    FastAPI --> AuthRouter[Auth Router /api/auth]
    AuthRouter --> Signup[POST /signup]
    AuthRouter --> VerifyOTP[POST /verify-otp]
    AuthRouter --> Login[POST /login]
    
    Signup --> DB[(MySQL - user_data.users)]
    VerifyOTP --> DB
    Login --> DB
    Login --> JWT[JWT Token Generation]
    
    FastAPI --> ProtectedRoutes[Future Protected Routes]
    ProtectedRoutes --> GetCurrentUser[get_current_user Dependency]
    GetCurrentUser --> JWT
    GetCurrentUser --> DB
    
    subgraph "auth/ package"
        Models[models.py - SQLAlchemy]
        Schemas[schemas.py - Pydantic]
        Routes[routes.py - Endpoints]
        Deps[dependencies.py - Security]
    end
    
    AuthRouter --> Routes
    Routes --> Models
    Routes --> Schemas
    Routes --> Deps
```

## Sequence Diagrams

### Signup Flow

```mermaid
sequenceDiagram
    participant C as Client
    participant R as POST /signup
    participant DB as MySQL user_data.users

    C->>R: {name, email, password}
    R->>DB: SELECT user WHERE email = ?
    alt Email exists
        DB-->>R: User found
        R-->>C: 400 "Email already registered"
    else Email available
        DB-->>R: None
        R->>R: Hash password (bcrypt)
        R->>DB: INSERT user (is_active=False)
        DB-->>R: OK
        R-->>C: 200 "Signup successful. Please verify your account using your OTP."
    end
```

### OTP Verification Flow

```mermaid
sequenceDiagram
    participant C as Client
    participant R as POST /verify-otp
    participant DB as MySQL user_data.users

    C->>R: {email, otp}
    R->>R: Check otp == "123456"
    alt OTP invalid
        R-->>C: 400 "Invalid OTP code"
    else OTP valid
        R->>DB: SELECT user WHERE email = ?
        alt User not found
            DB-->>R: None
            R-->>C: 404 "User not found"
        else User found
            DB-->>R: User record
            R->>DB: UPDATE user SET is_active=True
            DB-->>R: OK
            R-->>C: 200 "Account successfully activated. You can now log in."
        end
    end
```

### Login Flow

```mermaid
sequenceDiagram
    participant C as Client
    participant R as POST /login
    participant DB as MySQL user_data.users
    participant JWT as JWT Module

    C->>R: {email, password}
    R->>DB: SELECT user WHERE email = ?
    alt User not found or password mismatch
        DB-->>R: None / User
        R->>R: Verify password hash
        R-->>C: 401 "Invalid email or password"
    else Valid credentials
        DB-->>R: User record
        R->>R: Verify password hash ✓
        alt Account not active
            R-->>C: 403 "Account not verified. Please verify your OTP first."
        else Account active
            R->>JWT: Create token (id, role, exp=24h)
            JWT-->>R: Signed token
            R-->>C: 200 TokenResponse {access_token, token_type, user details}
        end
    end
```

## Components and Interfaces

### Component 1: Database Layer (`auth/models.py`)

**Purpose**: Define the SQLAlchemy ORM model and database engine configuration targeting the `user_data` schema.

```python
from sqlalchemy import create_engine, Column, Integer, String, Boolean, DateTime
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from datetime import datetime
import os

MYSQL_URL = os.getenv("MYSQL_URL") + "user_data"

engine = create_engine(MYSQL_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

class User(Base):
    __tablename__ = "users"
    
    id: int            # Integer, Primary Key, Auto-increment
    name: str          # String(255), Not Null
    email: str         # String(255), Unique index, Not Null
    password_hash: str # String(255), Not Null
    role: str          # String(50), Default 'dba_operator'
    is_active: bool    # Boolean, Default False
    created_at: datetime  # DateTime, Default current timestamp
```

**Responsibilities**:
- Define the `User` table schema within `user_data` database
- Provide engine and session factory for database operations
- Auto-create tables on application startup via `Base.metadata.create_all(bind=engine)`

### Component 2: Pydantic Schemas (`auth/schemas.py`)

**Purpose**: Define request/response validation models for the API endpoints.

```python
from pydantic import BaseModel, EmailStr

class UserSignup(BaseModel):
    name: str
    email: EmailStr
    password: str

class UserVerifyOTP(BaseModel):
    email: EmailStr
    otp: str

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class TokenResponse(BaseModel):
    access_token: str
    token_type: str  # Always "bearer"
    id: int
    name: str
    email: str
    role: str
```

**Responsibilities**:
- Validate incoming request payloads
- Enforce email format validation
- Define the token response structure matching frontend expectations

### Component 3: Security Dependencies (`auth/dependencies.py`)

**Purpose**: Provide password hashing, JWT token creation/validation, and the `get_current_user` dependency.

```python
from passlib.context import CryptContext
from fastapi.security import OAuth2PasswordBearer
from fastapi import Depends, HTTPException, status
from datetime import datetime, timedelta
import jwt
import os

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")

JWT_SECRET = os.getenv("JWT_SECRET")
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")

def hash_password(password: str) -> str: ...
def verify_password(plain: str, hashed: str) -> bool: ...
def create_access_token(user_id: int, role: str) -> str: ...
def get_current_user(token: str = Depends(oauth2_scheme)) -> User: ...
```

**Responsibilities**:
- Hash and verify passwords using bcrypt
- Create JWT tokens with `id`, `role`, and 24-hour expiration
- Decode and validate incoming Bearer tokens
- Raise HTTP 401 for invalid/expired tokens
- Provide `get_current_user` as a reusable FastAPI dependency

### Component 4: Route Handlers (`auth/routes.py`)

**Purpose**: Implement the three authentication endpoints under `/api/auth`.

```python
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

router = APIRouter(prefix="/api/auth", tags=["auth"])

@router.post("/signup")
def signup(data: UserSignup, db: Session = Depends(get_db)) -> dict: ...

@router.post("/verify-otp")
def verify_otp(data: UserVerifyOTP, db: Session = Depends(get_db)) -> dict: ...

@router.post("/login")
def login(data: UserLogin, db: Session = Depends(get_db)) -> TokenResponse: ...
```

**Responsibilities**:
- Enforce email uniqueness on signup
- Hash passwords before storage
- Validate hardcoded OTP ("123456") and activate accounts
- Authenticate users and return JWT tokens
- Return appropriate HTTP error codes for each failure case

### Component 5: Application Entry Point (`main.py`)

**Purpose**: Create the FastAPI application, mount routers, and trigger table creation on startup.

```python
from fastapi import FastAPI
from auth.models import Base, engine
from auth.routes import router as auth_router

app = FastAPI(title="DBA Agent API")

# Auto-create tables on startup
Base.metadata.create_all(bind=engine)

app.include_router(auth_router)
```

**Responsibilities**:
- Initialize the FastAPI application
- Ensure database tables exist on startup
- Mount the auth router

## Data Models

### User Table (`user_data.users`)

| Field | Type | Constraints |
|-------|------|-------------|
| id | Integer | Primary Key, Auto-increment |
| name | String(255) | Not Null |
| email | String(255) | Unique Index, Not Null |
| password_hash | String(255) | Not Null |
| role | String(50) | Default 'dba_operator' |
| is_active | Boolean | Default False |
| created_at | DateTime | Default current timestamp |

**Validation Rules**:
- Email must be unique across all records
- Password is never stored in plain text (always hashed)
- Role defaults to 'dba_operator' if not specified
- New users start with `is_active=False` until OTP verification

### JWT Token Payload

```python
{
    "id": int,        # User's database ID
    "role": str,      # User's role (e.g., "dba_operator")
    "exp": datetime   # Expiration time (current time + 24 hours)
}
```

## Key Functions with Formal Specifications

### Function 1: `hash_password(password: str) -> str`

```python
def hash_password(password: str) -> str:
    return pwd_context.hash(password)
```

**Preconditions:**
- `password` is a non-empty string

**Postconditions:**
- Returns a bcrypt hash string (starts with `$2b$`)
- The returned hash is not equal to the input password
- `verify_password(password, returned_hash)` returns True

### Function 2: `verify_password(plain: str, hashed: str) -> bool`

```python
def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)
```

**Preconditions:**
- `plain` is a non-empty string
- `hashed` is a valid bcrypt hash string

**Postconditions:**
- Returns True if and only if `plain` was the original input to produce `hashed`
- No side effects

### Function 3: `create_access_token(user_id: int, role: str) -> str`

```python
def create_access_token(user_id: int, role: str) -> str:
    expire = datetime.utcnow() + timedelta(hours=24)
    payload = {"id": user_id, "role": role, "exp": expire}
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)
```

**Preconditions:**
- `user_id` is a positive integer
- `role` is a non-empty string
- `JWT_SECRET` environment variable is set and non-empty

**Postconditions:**
- Returns a valid JWT string
- Decoding the token with the same secret yields `{"id": user_id, "role": role, "exp": ...}`
- The `exp` claim is approximately 24 hours from creation time

**Loop Invariants:** N/A

### Function 4: `get_current_user(token: str) -> User`

```python
def get_current_user(token: str = Depends(oauth2_scheme)) -> User:
    # Decode token, validate expiration, fetch user from DB
    ...
```

**Preconditions:**
- `token` is a string (may be valid or invalid JWT)

**Postconditions:**
- If token is valid and not expired and user exists: returns User object
- If token is invalid or expired: raises HTTPException(401)
- If user no longer exists in database: raises HTTPException(401)

## Example Usage

```python
# Signup a new user
import httpx

# 1. Register
response = httpx.post("http://localhost:8000/api/auth/signup", json={
    "name": "Alice",
    "email": "alice@example.com",
    "password": "securepass123"
})
# {"message": "Signup successful. Please verify your account using your OTP."}

# 2. Verify OTP
response = httpx.post("http://localhost:8000/api/auth/verify-otp", json={
    "email": "alice@example.com",
    "otp": "123456"
})
# {"message": "Account successfully activated. You can now log in."}

# 3. Login
response = httpx.post("http://localhost:8000/api/auth/login", json={
    "email": "alice@example.com",
    "password": "securepass123"
})
# {
#     "access_token": "eyJhbGciOiJIUzI1NiIs...",
#     "token_type": "bearer",
#     "id": 1,
#     "name": "Alice",
#     "email": "alice@example.com",
#     "role": "dba_operator"
# }

# 4. Access protected endpoint (future)
headers = {"Authorization": f"Bearer {response.json()['access_token']}"}
httpx.get("http://localhost:8000/api/protected", headers=headers)
```

## Error Handling

### Error Scenario 1: Duplicate Email on Signup

**Condition**: User attempts to register with an email that already exists in `user_data.users`
**Response**: HTTP 400 with message "Email already registered"
**Recovery**: User must use a different email address

### Error Scenario 2: Invalid OTP

**Condition**: User provides an OTP that does not equal "123456"
**Response**: HTTP 400 with message "Invalid OTP code"
**Recovery**: User must retry with the correct OTP

### Error Scenario 3: User Not Found on OTP Verification

**Condition**: Email provided in verify-otp does not match any user record
**Response**: HTTP 404 with message "User not found"
**Recovery**: User must sign up first

### Error Scenario 4: Invalid Credentials on Login

**Condition**: Email not found or password hash verification fails
**Response**: HTTP 401 with message "Invalid email or password"
**Recovery**: User must provide correct credentials

### Error Scenario 5: Unverified Account Login Attempt

**Condition**: User credentials are valid but `is_active` is False
**Response**: HTTP 403 with message "Account not verified. Please verify your OTP first."
**Recovery**: User must complete OTP verification

### Error Scenario 6: Invalid/Expired JWT Token

**Condition**: Bearer token is malformed, expired, or user no longer exists
**Response**: HTTP 401 Unauthorized
**Recovery**: User must log in again to obtain a fresh token

## Testing Strategy

### Unit Testing Approach

- Test password hashing produces valid bcrypt hashes
- Test password verification with correct and incorrect passwords
- Test JWT token creation contains expected claims
- Test JWT token decoding with valid and invalid tokens
- Test each endpoint with mocked database sessions
- Test error cases (duplicate email, wrong OTP, inactive account)

### Property-Based Testing Approach

**Property Test Library**: hypothesis (Python)

- Round-trip property: hash then verify always succeeds for any password
- JWT round-trip: encode then decode preserves payload data
- Whitespace/empty password rejection in validation

### Integration Testing Approach

- Full signup → verify → login flow against test database
- Verify database state changes after each operation
- Test concurrent signup with same email

## Security Considerations

- Passwords are never stored in plain text; bcrypt with automatic salt is used
- JWT tokens are stateless and signed with a server-side secret
- Token expiration (24 hours) limits the window of token theft exploitation
- `OAuth2PasswordBearer` enforces Bearer token format on protected routes
- Database sessions are properly closed via `try/finally` in `get_db()`
- The OTP is hardcoded ("123456") as a placeholder — in production this should use a real OTP service

## Dependencies

**New packages to add to requirements.txt**:
- `fastapi` — Web framework for building the API
- `uvicorn[standard]` — ASGI server to run FastAPI
- `passlib[bcrypt]` — Password hashing with bcrypt scheme
- `pyjwt` — JWT token encoding/decoding
- `python-multipart` — Required by FastAPI for form data parsing
- `pydantic[email]` — Email validation in Pydantic schemas (EmailStr)

**Existing packages used**:
- `sqlalchemy` — ORM for database models and queries
- `pymysql` — MySQL driver for SQLAlchemy
- `python-dotenv` — Environment variable loading
- `cryptography` — Required by pymysql for secure connections

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system — essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

### Property 1: Password hash round-trip

*For any* non-empty password string, hashing it and then verifying the original password against the hash SHALL return True.

**Validates: Requirement 5.3**

### Property 2: Password hash non-identity

*For any* non-empty password string, the hash output SHALL never equal the original plain text password.

**Validates: Requirement 5.2**

### Property 3: JWT token round-trip

*For any* valid user ID (positive integer) and non-empty role string, creating a JWT token and then decoding it with the same secret SHALL yield the original user ID and role.

**Validates: Requirement 4.1**

### Property 4: Wrong password rejection

*For any* two distinct non-empty password strings A and B, hashing A and then verifying B against that hash SHALL return False.

**Validates: Requirement 5.4**

### Property 5: Signup email uniqueness enforcement

*For any* valid user data, attempting to sign up twice with the same email SHALL result in the second attempt being rejected with HTTP 400.

**Validates: Requirements 1.2, 6.3**

### Property 6: Inactive account login rejection

*For any* user that has signed up but not verified OTP, attempting to login with correct credentials SHALL result in HTTP 403.

**Validates: Requirement 3.3**

### Property 7: Invalid OTP rejection

*For any* string that is not equal to "123456", submitting it as an OTP code SHALL result in rejection with HTTP 400.

**Validates: Requirement 2.2**

### Property 8: Invalid token rejection

*For any* string that is not a valid JWT token signed with the correct secret, the get_current_user dependency SHALL raise HTTP 401 Unauthorized.

**Validates: Requirement 4.5**
