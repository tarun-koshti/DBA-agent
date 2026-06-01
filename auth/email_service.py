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
