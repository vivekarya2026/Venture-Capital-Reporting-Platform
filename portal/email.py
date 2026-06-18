"""Magic-link email delivery via Resend."""
from __future__ import annotations

import resend

from .config import settings

resend.api_key = settings.resend_api_key


async def send_magic_link(to_email: str, magic_link_url: str, investor_name: str) -> None:
    """Send a magic-link email to the investor. Raises on delivery failure."""
    resend.Emails.send({
        "from": settings.email_from,
        "to": to_email,
        "subject": "Your K Street Capital Statement — Sign In Link",
        "html": _build_email_html(investor_name, magic_link_url),
    })


def _build_email_html(name: str, url: str) -> str:
    return f"""
<!DOCTYPE html>
<html>
<body style="font-family: Georgia, serif; max-width: 480px; margin: 0 auto; padding: 32px; color: #1a1a1a;">
  <p style="font-size: 22px; font-weight: bold; color: #0a2342; letter-spacing: 0.05em; text-transform: uppercase;">
    K Street Capital
  </p>
  <hr style="border: 1px solid #0a2342; margin: 16px 0;">

  <p>Hello {name},</p>
  <p>Click the link below to access your investor statement. This link expires in 15 minutes and can only be used once.</p>

  <p style="text-align: center; margin: 32px 0;">
    <a href="{url}"
       style="background: #0a2342; color: white; padding: 14px 28px; text-decoration: none;
              border-radius: 4px; font-size: 15px; letter-spacing: 0.03em;">
      View My Statement
    </a>
  </p>

  <p style="font-size: 12px; color: #888;">
    If you didn't request this, you can safely ignore this email.
    Do not forward this link — it is tied to your account.
  </p>
  <p style="font-size: 11px; color: #aaa;">
    This communication is confidential and intended solely for the named recipient.
    It does not constitute an offer to sell or solicitation to buy any security.
  </p>
</body>
</html>
"""
