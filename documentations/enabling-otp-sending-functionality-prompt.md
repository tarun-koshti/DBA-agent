Let's replace our hardcoded '123456' OTP verification workaround with a live production implementation using Resend. To make our code maintainable, we must completely decouple the email delivery platform by wrapping it in a standalone utility module.

### Dependencies:

1. Ensure `resend` is added to our backend project dependencies.
2. We will use the `RESEND_API_KEY` environment variable in our `.env` file.

### Step 1: Create the Email Utility Module

Create a new file named `auth/email_service.py` (or place it in a dedicated utilities path). Implement a reusable helper function:

```python
import os
import resend

def send_transactional_email(to_email: str, subject: str, html_content: str) -> bool:
    """
    Internal wrapper for sending email communications.
    Abstracts the Resend SDK so we can easily swap email providers later without changing route logic.
    """
    resend.api_key = os.getenv("RESEND_API_KEY")
    try:
        params = {
            "from": "onboarding@resend.dev",  # Default Resend sandbox sender
            "to": [to_email],
            "subject": subject,
            "html": html_content
        }
        response = resend.Emails.send(params)
        return True
    except Exception as e:
        # Log the error gracefully here
        print(f"Failed to deliver email via Resend service: {str(e)}")
        return False

```

### Step 2: Refactor the Authentication Engine

1. **Database Schema Update (`auth/models.py`):**

- Update the User database model to include `otp_code` (String, nullable) and `otp_expires_at` (DateTime, nullable).

2. **Signup Logic Overhaul (`auth/routes.py`):**

- In the `POST /api/auth/signup` endpoint, remove the static message.
- Autonomously generate a secure, random 6-digit numeric string OTP using Python's native `secrets` module.
- Set `otp_code` to this generated value and `otp_expires_at` to exactly 10 minutes into the future (`datetime.utcnow() + timedelta(minutes=10)`). Save these values to the user's record in the database.
- Import our decoupled `send_transactional_email` wrapper and call it to fire the verification code:
- **Subject:** "Your DBA Copilot Verification Code"
- **HTML Content:** "Welcome to Autonomous DBA CopilotYour verification security pin is: [GENERATED_OTP]. This code expires in 10 minutes."

3. **OTP Verification Overhaul (`auth/routes.py`):**

- Modify `POST /api/auth/verify-otp`.
- Instead of checking if the string equals '123456', look up the user by their email string.
- Verify that:

1. The incoming OTP matches the stored `otp_code`.
2. The current server time is less than `otp_expires_at`.

- If valid, toggle the user's active/verified status flag, clear the `otp_code` and `otp_expires_at` database fields to clean up, and return the successful activation token/response.
- If invalid or expired, return an explicit HTTP 400 Bad Request error specifying the exact failure reason.

Ensure all database sessions commit securely and any email delivery failures are handled gracefully without entirely crashing the signup sequence.
