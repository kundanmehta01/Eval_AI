"""
OTP Service — Gmail SMTP based email OTP for login.
Stores OTPs in memory (process-local dict). Suitable for single-process deployments.
"""
import logging
import random
import smtplib
import string
from datetime import datetime, timedelta, timezone
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Optional

from app.core.config import get_settings

logger = logging.getLogger(__name__)

# In-memory store: email -> {otp, expires_at}
_otp_store: dict[str, dict] = {}

OTP_EXPIRE_MINUTES = 10


def generate_otp(email: str) -> str:
    """Generate a 6-digit OTP, store it, and return it."""
    otp = "".join(random.choices(string.digits, k=6))
    _otp_store[email.lower()] = {
        "otp": otp,
        "expires_at": datetime.now(timezone.utc) + timedelta(minutes=OTP_EXPIRE_MINUTES),
    }
    # Always log to console so you can use it even if email fails
    logger.info(f"\n{'='*50}\n  OTP for {email}: {otp}\n  (expires in {OTP_EXPIRE_MINUTES} min)\n{'='*50}")
    return otp


def verify_otp(email: str, code: str) -> bool:
    """Verify OTP. Returns True if valid, False otherwise. Clears on success."""
    entry = _otp_store.get(email.lower())
    if not entry:
        return False
    if datetime.now(timezone.utc) > entry["expires_at"]:
        _otp_store.pop(email.lower(), None)
        return False
    if entry["otp"] != code.strip():
        return False
    # Valid — consume it
    _otp_store.pop(email.lower(), None)
    return True


def send_otp_email(email: str, otp: str) -> None:
    """Send OTP via Gmail SMTP. Raises on failure."""
    settings = get_settings()

    if not settings.gmail_user or not settings.gmail_app_password:
        logger.error("Gmail credentials not configured. Set GMAIL_USER and GMAIL_APP_PASSWORD in .env")
        raise RuntimeError("Email service not configured.")

    msg = MIMEMultipart("alternative")
    msg["Subject"] = f"Your AI Paper Evaluator login code: {otp}"
    msg["From"] = f"AI Paper Evaluator <{settings.gmail_user}>"
    msg["To"] = email

    html = f"""
    <html>
      <body style="font-family: 'Inter', Arial, sans-serif; background: #f8fafc; margin: 0; padding: 0;">
        <div style="max-width: 480px; margin: 40px auto; background: white; border-radius: 16px;
                    border: 1px solid #e2e8f0; overflow: hidden; box-shadow: 0 4px 24px rgba(0,0,0,0.06);">
          <div style="background: linear-gradient(135deg, #044b48, #0a7a75); padding: 32px 40px;">
            <h1 style="color: white; margin: 0; font-size: 22px; font-weight: 700; letter-spacing: -0.5px;">
              AI Paper Evaluator
            </h1>
            <p style="color: rgba(255,255,255,0.75); margin: 6px 0 0; font-size: 13px;">Secure Login Code</p>
          </div>
          <div style="padding: 40px;">
            <p style="color: #475569; margin: 0 0 24px; font-size: 15px; line-height: 1.6;">
              Use the code below to sign in to your account. This code expires in <strong>10 minutes</strong>.
            </p>
            <div style="text-align: center; margin: 32px 0;">
              <span style="display: inline-block; background: #f1f5f9; border: 2px dashed #cbd5e1;
                           border-radius: 12px; padding: 18px 40px; font-size: 42px;
                           font-weight: 800; letter-spacing: 12px; color: #044b48; font-family: monospace;">
                {otp}
              </span>
            </div>
            <p style="color: #94a3b8; font-size: 13px; margin: 0; line-height: 1.6; text-align: center;">
              If you didn't request this code, you can safely ignore this email.
            </p>
          </div>
          <div style="border-top: 1px solid #f1f5f9; padding: 20px 40px; text-align: center;">
            <p style="color: #cbd5e1; font-size: 12px; margin: 0;">
              AI Paper Evaluator &mdash; Automated Exam Evaluation System
            </p>
          </div>
        </div>
      </body>
    </html>
    """

    msg.attach(MIMEText(html, "html"))
    # Add plain text fallback — reduces spam score significantly
    plain = f"""Your AI Paper Evaluator login code: {otp}

This code expires in 10 minutes.

If you didn't request this, ignore this email."""
    msg.attach(MIMEText(plain, "plain"))

    try:
        # Try STARTTLS on port 587 first (more widely supported)
        with smtplib.SMTP("smtp.gmail.com", 587) as server:
            server.ehlo()
            server.starttls()
            server.ehlo()
            server.login(settings.gmail_user, settings.gmail_app_password)
            server.sendmail(settings.gmail_user, email, msg.as_string())
        logger.info(f"OTP email sent to {email} via STARTTLS:587")
    except smtplib.SMTPAuthenticationError as e:
        logger.error(f"Gmail SMTP auth failed for {settings.gmail_user}: {e}")
        raise RuntimeError(
            "Gmail authentication failed. "
            "Make sure GMAIL_APP_PASSWORD is a valid App Password "
            "(Google Account → Security → 2-Step Verification → App Passwords). "
            "Do NOT use your regular Gmail password."
        )
    except smtplib.SMTPException as e:
        logger.error(f"SMTP error sending to {email}: {e}")
        raise RuntimeError(f"SMTP error: {e}")
    except OSError as e:
        logger.error(f"Network error connecting to Gmail SMTP: {e}")
        raise RuntimeError(f"Network error: could not connect to smtp.gmail.com. Check your internet connection.")
