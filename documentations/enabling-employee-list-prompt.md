Let's convert our platform into a highly secure, organization-level system by implementing an Employee Allowlist verification layer during our authentication sequences.

### Database Schema Alignment (`auth/models.py`):

Ensure the `Employee` model reflects our exact database structure:

- `id`: INT, Primary Key, Auto-Increment.
- `email`: VARCHAR(255), Unique, Indexed, Non-Nullable.
- `created_at`: TIMESTAMP, defaults to current time.
- `updated_at`: TIMESTAMP, updates automatically on modification.
- `is_active`: TINYINT (mapped to a Python Boolean or Integer), where 1 indicates an active employee and 0 indicates inactive/revoked.

---

### Backend Refactoring Steps:

1. **Signup Workflow Enforcement (`auth/routes.py`):**
   - Modify the `POST /api/auth/signup` endpoint.
   - Before evaluating if the user exists in the main `User` registration table, query the `Employee` table by the incoming request email.
   - **Enforce the Status Check:**
     - If the email is missing from the table, **OR** if the record exists but `is_active == 0`, immediately halt execution. Raise an HTTP 403 Forbidden exception returning this exact error payload string:
       `"This email is not authorized or active within our organization. Please contact your administrator to allow access."`
   - **If the employee is found and is active (`is_active == 1`):** Proceed forward with our standard registration pipelines (validating duplicate users, generating the secure 6-digit OTP, creating the unverified User profile row, and dispatching the Resend verification email).

2. **Login Workflow Enforcement (`auth/routes.py`):**
   - Modify the `POST /api/auth/login` endpoint.
   - Apply the exact same security guardrail here during a login attempt. Query the `Employee` table via the incoming email string.
   - If the record is missing, **OR** if `is_active == 0`, instantly deny the request by raising an HTTP 403 Forbidden exception. This ensures that if an employee's status is toggled off by an administrator, they instantly lose full active platform access across the board.

Ensure all SQL statements execute smoothly and that your database transaction sessions commit cleanly.
