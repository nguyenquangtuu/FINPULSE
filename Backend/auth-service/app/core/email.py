import logging
from email.message import EmailMessage
import aiosmtplib
from app.core.config import settings

logger = logging.getLogger("auth-service.email")

async def send_otp_email(to_email: str, otp_code: str, otp_type: str = "LOGIN"):
    subject = "[FINPULSE] Mã xác thực đăng nhập" if otp_type == "LOGIN" else "[FINPULSE] Mã kích hoạt tài khoản"
    body = f"""Xin chào,

Mã OTP xác thực của bạn cho nền tảng FINPULSE là: {otp_code}

Mã có hiệu lực trong vòng 5 phút. Vui lòng không chia sẻ mã này với bất kỳ ai để bảo vệ an toàn tài khoản.

Trân trọng,
Đội ngũ FINPULSE Platform
"""
    msg = EmailMessage()
    msg["From"] = settings.MAIL_FROM
    msg["To"] = to_email
    msg["Subject"] = subject
    msg.set_content(body)

    await aiosmtplib.send(
        msg,
        hostname=settings.SMTP_HOST,
        port=settings.SMTP_PORT,
        username=settings.SMTP_USERNAME or None,
        password=settings.SMTP_PASSWORD or None,
        start_tls=settings.SMTP_START_TLS,
        use_tls=settings.SMTP_USE_TLS,
    )
    logger.info("Sent %s OTP email", otp_type)
