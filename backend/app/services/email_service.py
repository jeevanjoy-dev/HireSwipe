
import os
import resend
from dotenv import load_dotenv

load_dotenv()


def send_otp_email(
    recipient_email: str,
    otp: str,
    purpose: str = "registration"
) -> None:
    """Send OTP through Resend with demo email redirection."""

    api_key = os.getenv("RESEND_API_KEY")
    sender_email = os.getenv("RESEND_FROM_EMAIL")
    demo_recipient = os.getenv("DEMO_OTP_RECIPIENT")

    if not api_key or not sender_email:
        raise RuntimeError("Resend credentials are not configured.")

    # Redirect only demo accounts to your personal Gmail.
    actual_recipient = recipient_email

    if recipient_email.lower().endswith("@example.com"):
        if not demo_recipient:
            raise RuntimeError("Demo OTP recipient is not configured.")

        actual_recipient = demo_recipient

    email_templates = {
        "login": (
            "HireSwipe - Login OTP",
            "Your HireSwipe login verification code",
            "Use this OTP to securely log in to your account."
        ),
        "company_verification": (
            "HireSwipe - Company Email Verification",
            "Verify your company's official email",
            "Use this OTP to verify your company's business email "
            "for HireSwipe employer verification."
        ),
        "registration": (
            "HireSwipe - Registration OTP",
            "Welcome to HireSwipe!",
            "Use this OTP to verify your email address."
        )
    }

    subject, heading, description = email_templates.get(
        purpose,
        email_templates["registration"]
    )

    email_body = f"""
Hello,

{heading}

{description}

Your OTP is:

{otp}

This OTP expires in 5 minutes.

If you did not request this code, please ignore this email.

Regards,
HireSwipe Team
"""

    try:
        resend.api_key = api_key

        resend.Emails.send({
            "from": f"HireSwipe Admin <{sender_email}>",
            "to": [actual_recipient],
            "subject": subject,
            "text": email_body
        })

    except Exception as exc:
        raise RuntimeError(
            f"Failed to send OTP email: {exc}"
        ) from exc
