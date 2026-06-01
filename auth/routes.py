# auth/routes.py
# FastAPI route handlers for authentication endpoints.
# Implements POST /signup, POST /verify-otp, and POST /login under /api/auth prefix.

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

import secrets
from datetime import datetime, timedelta

from auth.models import User, Employee, get_db
from auth.schemas import UserSignup, UserVerifyOTP, UserLogin, TokenResponse, ForgotPasswordRequest, ResetPasswordRequest
from auth.dependencies import hash_password, verify_password, create_access_token
from auth.email_service import send_transactional_email

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/signup")
def signup(data: UserSignup, db: Session = Depends(get_db)):
    """Register a new user account.

    - Checks email uniqueness against the database
    - Hashes the password before storage
    - Creates user with is_active=False and default role "dba_operator"
    - Returns a success message prompting OTP verification
    """
    # Verify Employee Allowlist status
    employee = db.query(Employee).filter(Employee.email == data.email).first()
    if not employee or employee.is_active == 0:
        raise HTTPException(status_code=403, detail="This email is not authorized or active within our organization. Please contact your administrator to allow access.")

    # Check if email already exists
    existing_user = db.query(User).filter(User.email == data.email).first()
    if existing_user:
        raise HTTPException(status_code=400, detail="Email already registered")

    # Hash the password
    hashed = hash_password(data.password)

    # Generate random 6-digit OTP and expiry
    otp = "".join(str(secrets.randbelow(10)) for _ in range(6))
    expiry = datetime.utcnow() + timedelta(minutes=10)

    # Create new user with inactive status and default role
    user = User(
        name=data.name,
        email=data.email,
        password_hash=hashed,
        is_active=False,
        otp_code=otp,
        otp_expires_at=expiry
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    # Send verification email
    subject = "Your DBA Copilot Verification Code"
    html_content = f"Welcome to Autonomous DBA Copilot<br><br>Your verification security pin is: <b>{otp}</b>. This code expires in 10 minutes."
    send_transactional_email(user.email, subject, html_content)

    return {"message": "Signup successful. Please verify your account using your OTP."}


@router.post("/verify-otp")
def verify_otp(data: UserVerifyOTP, db: Session = Depends(get_db)):
    """Verify a user's account using OTP code.

    - Validates the OTP matches the hardcoded value "123456"
    - Looks up the user by email
    - Sets is_active=True to activate the account
    - Returns a success message confirming activation
    """
    # Look up user by email
    user = db.query(User).filter(User.email == data.email).first()
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")

    # Validate OTP code exists and matches
    if not user.otp_code or user.otp_code != data.otp:
        raise HTTPException(status_code=400, detail="Invalid OTP code")

    # Validate expiry
    if user.otp_expires_at is None or datetime.utcnow() > user.otp_expires_at:
        raise HTTPException(status_code=400, detail="OTP code has expired")

    # Activate the user account and clear OTP fields
    user.is_active = True
    user.otp_code = None
    user.otp_expires_at = None
    db.commit()

    return {"message": "Account successfully activated. You can now log in."}


@router.post("/login")
def login(data: UserLogin, db: Session = Depends(get_db)):
    """Authenticate a user and return a JWT token.

    - Looks up user by email
    - Verifies password hash matches
    - Checks account is active (OTP verified)
    - Returns JWT token with user details
    """
    # Verify Employee Allowlist status
    employee = db.query(Employee).filter(Employee.email == data.email).first()
    if not employee or employee.is_active == 0:
        raise HTTPException(status_code=403, detail="This email is not authorized or active within our organization. Please contact your administrator to allow access.")

    # Look up user by email
    user = db.query(User).filter(User.email == data.email).first()

    # Verify credentials
    if user is None or verify_password(data.password, user.password_hash) is False:
        raise HTTPException(status_code=401, detail="Invalid email or password")

    # Check if account is verified
    if user.is_active is False:
        raise HTTPException(status_code=403, detail="Account not verified. Please verify your OTP first.")

    # Generate JWT token
    token, expires_in = create_access_token(user.id, user.role)

    return TokenResponse(
        access_token=token,
        token_type="bearer",
        expires_in=expires_in,
        id=user.id,
        name=user.name,
        email=user.email,
        role=user.role,
    )


@router.post("/forgot-password")
def forgot_password(data: ForgotPasswordRequest, db: Session = Depends(get_db)):
    """Request a password reset link."""
    user = db.query(User).filter(User.email == data.email).first()
    
    # Generic success to prevent email enumeration
    success_response = {"message": "If the email exists, a password reset link has been sent."}
    
    if not user:
        return success_response

    # Generate secure reset token and expiry
    reset_token = secrets.token_urlsafe(32)
    user.reset_token = reset_token
    user.reset_token_expires_at = datetime.utcnow() + timedelta(minutes=15)
    db.commit()

    # Send reset email
    subject = "Reset Your DBA Copilot Password"
    html_content = f"<h3>Password Reset Request</h3><p>You requested a password reset. Click the link below or copy the token to reset your password. This link expires in 15 minutes.</p><p><a href='http://localhost:3000/reset-password?token={reset_token}'>Reset Password</a></p><p>Token: <code>{reset_token}</code></p>"
    
    send_transactional_email(user.email, subject, html_content)
    
    return success_response


@router.post("/reset-password")
def reset_password(data: ResetPasswordRequest, db: Session = Depends(get_db)):
    """Execute password reset using secure token."""
    user = db.query(User).filter(User.reset_token == data.token).first()
    
    if not user:
        raise HTTPException(status_code=400, detail="Invalid or expired password reset token.")
        
    if user.reset_token_expires_at is None or datetime.utcnow() > user.reset_token_expires_at:
        raise HTTPException(status_code=400, detail="Invalid or expired password reset token.")

    # Hash new password
    hashed = hash_password(data.new_password)
    user.password_hash = hashed
    
    # Clear reset token fields
    user.reset_token = None
    user.reset_token_expires_at = None
    db.commit()

    return {"message": "Password has been successfully updated. You can now log in."}
