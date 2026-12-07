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

    try:
        await aiosmtplib.send(
            msg,
            hostname=settings.SMTP_HOST,
            port=settings.SMTP_PORT,
            username=settings.SMTP_USERNAME or None,
            password=settings.SMTP_PASSWORD or None,
            start_tls=settings.SMTP_START_TLS,
            use_tls=settings.SMTP_USE_TLS,
        )
        logger.info(f"Sent {otp_type} OTP email to {to_email}")
    except Exception as e:
        logger.warning(f"Could not deliver OTP email via SMTP ({settings.SMTP_HOST}:{settings.SMTP_PORT}): {e}")

async def send_welcome_email(to_email: str, full_name: str, role: str = "USER"):
    role_label = "Quản trị viên" if role == "ADMIN" else "Người dùng cá nhân"
    msg = EmailMessage()
    msg["From"] = settings.MAIL_FROM
    msg["To"] = to_email
    msg["Subject"] = "[FINPULSE] Tài khoản của bạn đã sẵn sàng"
    msg.set_content(
        f"""Xin chào {full_name},

Tài khoản FINPULSE ({role_label}) gắn với địa chỉ {to_email} đã được kích hoạt trên hệ thống.

Bạn có thể truy cập ứng dụng và nhập địa chỉ email này để nhận mã OTP đăng nhập một lần mà không cần mật khẩu.

Trân trọng,
Đội ngũ FINPULSE Platform
"""
    )
    try:
        await aiosmtplib.send(
            msg,
            hostname=settings.SMTP_HOST,
            port=settings.SMTP_PORT,
            username=settings.SMTP_USERNAME or None,
            password=settings.SMTP_PASSWORD or None,
            start_tls=settings.SMTP_START_TLS,
            use_tls=settings.SMTP_USE_TLS,
        )
        logger.info(f"Sent welcome email to {to_email}")
    except Exception as e:
        logger.warning(f"Could not deliver welcome email via SMTP: {e}")
