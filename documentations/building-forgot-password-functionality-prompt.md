Let's implement a secure, production-grade Forgot/Reset Password workflow in our authentication module. We will reuse our decoupled email service utility to send short-lived secure reset tokens.

### Backend Refactoring Steps:

1. **Database Schema Update (`auth/models.py`):**
   - Update the User database model to include `reset_token` (String, nullable) and `reset_token_expires_at` (DateTime, nullable).

2. **Create Request/Response Schemas (`auth/schemas.py`):**
   - Create a Pydantic schema for requesting a password reset:
     ```python
     class ForgotPasswordRequest(BaseModel):
         email: EmailStr
     ```
   - Create a Pydantic schema for executing the password reset:
     ```python
     class ResetPasswordRequest(BaseModel):
         token: str
         new_password: str
     ```

3. **Implement Forgot Password Route (`auth/routes.py`):**
   - Create an endpoint `POST /api/auth/forgot-password` that accepts `ForgotPasswordRequest`.
   - Look up the user by email. To prevent user enumeration attacks, if the email does not exist, return a generic HTTP 200 success response (e.g., `{"message": "If the email exists, a password reset link has been sent."}`).
   - If the user exists, generate a secure, unique URL token using Python's native `secrets.token_urlsafe(32)`.
   - Save this token string and an expiration timestamp set to 15 minutes into the future (`datetime.utcnow() + timedelta(minutes=15)`) to the user's record in the database.
   - Use our `send_transactional_email` utility to send an email to the user:
     - **Subject:** "Reset Your DBA Copilot Password"
     - **HTML Content:** Construct a reset link pointing to our Next.js UI path.
       "<h3>Password Reset Request</h3><p>You requested a password reset. Click the link below or copy the token to reset your password. This link expires in 15 minutes.</p><p><a href='http://localhost:3000/reset-password?token=[TOKEN]'>Reset Password</a></p><p>Token: <code>[TOKEN]</code></p>"

4. **Implement Reset Password Execution Route (`auth/routes.py`):**
   - Create an endpoint `POST /api/auth/reset-password` that accepts `ResetPasswordRequest`.
   - Look up the user record where the stored `reset_token` exactly matches the incoming request token.
   - If no user is found, or if the current server time `datetime.utcnow()` has passed `reset_token_expires_at`, return an HTTP 400 Bad Request error stating "Invalid or expired password reset token."
   - If valid, hash the incoming `new_password` using our existing backend hashing utility (e.g., `pwd_context.hash()` or whatever bcrypt helper is currently in `auth/dependencies.py`).
   - Update the user's hashed password field, completely clear the `reset_token` and `reset_token_expires_at` fields back to `None`, and commit the transaction safely.
   - Return a success message: `{"message": "Password has been successfully updated. You can now log in."}`.

Ensure all database alterations are securely committed and edge cases are handled cleanly without crashing the API process.
