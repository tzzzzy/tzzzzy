from __future__ import annotations

import os
import smtplib
from dataclasses import dataclass
from email.message import EmailMessage
from typing import Callable

import httpx

from .service import NotificationConfig, plan_channels


@dataclass
class NotificationSettings:
    email_enabled: bool
    smtp_host: str | None
    smtp_port: int
    smtp_username: str | None
    smtp_password: str | None
    smtp_sender: str | None
    email_to: str | None
    smtp_use_tls: bool
    wecom_enabled: bool
    wecom_webhook: str | None
    wecom_single_recipient: str | None

    @classmethod
    def from_env(cls) -> "NotificationSettings":
        return cls(
            email_enabled=os.getenv("NOTIFY_EMAIL_ENABLED", "true").lower() == "true",
            smtp_host=os.getenv("SMTP_HOST"),
            smtp_port=int(os.getenv("SMTP_PORT", "25")),
            smtp_username=os.getenv("SMTP_USERNAME"),
            smtp_password=os.getenv("SMTP_PASSWORD"),
            smtp_sender=os.getenv("SMTP_SENDER"),
            email_to=os.getenv("EMAIL_TO"),
            smtp_use_tls=os.getenv("SMTP_USE_TLS", "false").lower() == "true",
            wecom_enabled=os.getenv("NOTIFY_WECOM_ENABLED", "false").lower() == "true",
            wecom_webhook=os.getenv("WECOM_WEBHOOK"),
            wecom_single_recipient=os.getenv("WECOM_RECIPIENT"),
        )


@dataclass
class NotificationResult:
    channel: str
    status: str
    message: str


class NotificationDispatcher:
    def __init__(
        self,
        settings: NotificationSettings,
        email_sender: Callable[[str, str], None] | None = None,
        wecom_sender: Callable[[str], None] | None = None,
    ) -> None:
        self.settings = settings
        self.email_sender = email_sender or self._send_email
        self.wecom_sender = wecom_sender or self._send_wecom

    def dispatch(self, text: str) -> list[NotificationResult]:
        config = NotificationConfig(
            email_enabled=self.settings.email_enabled and bool(self.settings.smtp_host and self.settings.email_to),
            wecom_enabled=self.settings.wecom_enabled and bool(self.settings.wecom_webhook),
            wecom_single_recipient=self.settings.wecom_single_recipient,
        )
        channels = plan_channels(config)
        if not channels:
            return [NotificationResult(channel="none", status="skipped", message="no configured channel")]

        results: list[NotificationResult] = []
        for channel in channels:
            try:
                if channel == "email":
                    self.email_sender("筛选结果通知", text)
                elif channel == "wecom":
                    self.wecom_sender(text)
                results.append(NotificationResult(channel=channel, status="sent", message="ok"))
            except Exception as error:  # noqa: BLE001
                results.append(NotificationResult(channel=channel, status="failed", message=str(error)))

        return results

    def _send_email(self, subject: str, text: str) -> None:
        if not self.settings.smtp_host or not self.settings.email_to or not self.settings.smtp_sender:
            raise RuntimeError("incomplete smtp settings")

        message = EmailMessage()
        message["Subject"] = subject
        message["From"] = self.settings.smtp_sender
        message["To"] = self.settings.email_to
        message.set_content(text)

        with smtplib.SMTP(self.settings.smtp_host, self.settings.smtp_port, timeout=10) as smtp:
            if self.settings.smtp_use_tls:
                smtp.starttls()
            if self.settings.smtp_username and self.settings.smtp_password:
                smtp.login(self.settings.smtp_username, self.settings.smtp_password)
            smtp.send_message(message)

    def _send_wecom(self, text: str) -> None:
        if not self.settings.wecom_webhook:
            raise RuntimeError("wecom webhook not set")

        content = text
        if self.settings.wecom_single_recipient:
            content = f"[{self.settings.wecom_single_recipient}] {text}"

        response = httpx.post(
            self.settings.wecom_webhook,
            json={
                "msgtype": "text",
                "text": {"content": content},
            },
            timeout=10,
        )
        response.raise_for_status()
