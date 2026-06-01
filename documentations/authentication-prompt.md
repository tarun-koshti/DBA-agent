Please set up a FastAPI application for this project and implement a robust user authentication system using SQLAlchemy (targeting a MySQL database), Passlib with Bcrypt for password hashing, and PyJWT for stateless JSON Web Tokens.

### Core Connection Rules:
- Connection String: Use SQLAlchemy to connect to the MySQL instance using the `MYSQL_URL` environment variable.
- CRITICAL DATABASE SPECIFICATION: The connection string and operations must explicitly target and utilize the `user_data` database schema to register and query users.
- Implement a `get_db()` dependency function that yields a database session and safely closes it using a try/finally block. Ensure `Base.metadata.create_all(bind=engine)` runs on application startup to auto-generate the table inside the `user_data` database if it doesn't exist.

### Security Configurations:
- Implement password hashing using `CryptContext(schemes=["bcrypt"], deprecated="auto")`.
- Generate stateless JWT tokens signed with a `JWT_SECRET` and `JWT_ALGORITHM` (defaulting to HS256) read from environment variables. Tokens must include the user's `id` and `role` in the payload and expire after 24 hours.

### 1. Database Schema Definition
Create a SQLAlchemy model named `User` mapping to a `users` table within the `user_data` database with these fields:
- `id`: Integer, Primary Key, Auto-increment.
- `name`: String(255), Not Null.
- `email`: String(255), Unique index, Not Null.
- `password_hash`: String(255), Not Null.
- `role`: String(50), Default string value 'dba_operator'.
- `is_active`: Boolean, Default False (Users cannot log in while False).
- `created_at`: DateTime, Default to current timestamp.

### 2. Pydantic Models for Input/Output Validation
Define the following Pydantic schemas:
- `UserSignup`: Requires name, email, password.
- `UserVerifyOTP`: Requires email, otp (string).
- `UserLogin`: Requires email, password.
- `TokenResponse`: Returns access_token, token_type ("bearer"), and user details (id, name, email, role).

### 3. API Endpoints to Implement
Implement the following endpoints under an APIRouter prefixed with `/api/auth`:

1. `POST /signup`:
   - Checks if the email already exists in the `user_data.users` table. If it does, raise an HTTP 400 Exception ("Email already registered").
   - Hashes the plain text password.
   - Saves the user to the database with `is_active=False`.
   - Returns a success message: "Signup successful. Please verify your account using your OTP."

2. `POST /verify-otp`:
   - Receives the user's email and a string `otp`.
   - HARDCODED CHECK: Verify if the incoming `otp` equals exactly "123456". If it does not match, raise an HTTP 400 Exception ("Invalid OTP code").
   - Fetch the user from the `user_data` database using the email. If the user does not exist, raise an HTTP 404 Exception ("User not found").
   - Update that user's record setting `is_active=True` and commit the transaction.
   - Return a success message: "Account successfully activated. You can now log in."

3. `POST /login`:
   - Fetches the user from the `user_data` database by email. If missing or if the hashed password verification fails, raise an HTTP 401 Exception ("Invalid email or password").
   - Check the user's `is_active` status. If `is_active` is False, raise an HTTP 403 Exception ("Account not verified. Please verify your OTP first.").
   - If valid and active, generate a signed JWT token containing the user's `id` and `role`.
   - Return the `TokenResponse` schema matching our frontend requirements.

### 4. JWT Security Dependency
Write a reusable security dependency function named `get_current_user(token: str = Depends(OAuth2PasswordBearer(tokenUrl="/api/auth/login")))`. 
- This function must decode the incoming Bearer token, validate its expiration, extract the user payload, and verify that the user still exists in the `user_data` database.
- If the token is invalid or expired, raise an HTTP 401 Unauthorized exception.
- Returning this validated user object will allow us to protect our future chat endpoints.