"""Gmail SMTP mailer with HTML, plain-text, and attachment support."""

from __future__ import annotations

import mimetypes
import smtplib
from dataclasses import dataclass
from email.message import EmailMessage


@dataclass(frozen=True)
class EmailAttachment:
    filename: str
    content: bytes


class GmailMailer:
    """Sends emails via Gmail SMTP (tries SSL 465, falls back to STARTTLS 587)."""

    def __init__(self, gmail_user: str, app_password: str, timeout: int = 12) -> None:
        self.gmail_user = gmail_user
        self.app_password = app_password.replace(" ", "")
        self.timeout = timeout

    def send(
        self,
        to_email: str,
        subject: str,
        html_body: str,
        plain_text: str,
        attachments: list[EmailAttachment] | None = None,
    ) -> None:
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = f"iTa'leEM Notifier <{self.gmail_user}>"
        msg["To"] = to_email

        msg.set_content(plain_text)
        msg.add_alternative(html_body, subtype="html")

        for att in attachments or []:
            ctype, _ = mimetypes.guess_type(att.filename)
            if ctype and "/" in ctype:
                maintype, subtype = ctype.split("/", 1)
            else:
                maintype, subtype = "application", "octet-stream"
            msg.add_attachment(
                att.content,
                maintype=maintype,
                subtype=subtype,
                filename=att.filename,
            )

        try:
            with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=self.timeout) as smtp:
                smtp.login(self.gmail_user, self.app_password)
                smtp.send_message(msg)
        except (TimeoutError, OSError):
            with smtplib.SMTP("smtp.gmail.com", 587, timeout=self.timeout) as smtp:
                smtp.ehlo()
                smtp.starttls()
                smtp.ehlo()
                smtp.login(self.gmail_user, self.app_password)
                smtp.send_message(msg)
