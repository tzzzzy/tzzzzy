from __future__ import annotations

from backend.notifier.dispatcher import NotificationDispatcher, NotificationSettings


def base_settings() -> NotificationSettings:
    return NotificationSettings(
        email_enabled=True,
        smtp_host="smtp.example.com",
        smtp_port=25,
        smtp_username=None,
        smtp_password=None,
        smtp_sender="bot@example.com",
        email_to="user@example.com",
        smtp_use_tls=False,
        wecom_enabled=True,
        wecom_webhook="https://wecom.example.com/hook",
        wecom_single_recipient="alice",
    )


def test_dispatch_sent_for_email_and_wecom() -> None:
    email_calls: list[tuple[str, str]] = []
    wecom_calls: list[str] = []

    dispatcher = NotificationDispatcher(
        settings=base_settings(),
        email_sender=lambda subject, text: email_calls.append((subject, text)),
        wecom_sender=lambda text: wecom_calls.append(text),
    )

    results = dispatcher.dispatch("2026-03-20 今日筛选到 3 条信号")

    assert len(results) == 2
    assert {row.channel for row in results} == {"email", "wecom"}
    assert all(row.status == "sent" for row in results)
    assert len(email_calls) == 1
    assert len(wecom_calls) == 1


def test_dispatch_reports_failed_channel() -> None:
    def fail_email(_: str, __: str) -> None:
        raise RuntimeError("smtp down")

    dispatcher = NotificationDispatcher(
        settings=base_settings(),
        email_sender=fail_email,
        wecom_sender=lambda _: None,
    )

    results = dispatcher.dispatch("2026-03-20 今日无信号")
    email_result = next(row for row in results if row.channel == "email")
    assert email_result.status == "failed"
    assert "smtp down" in email_result.message


def test_dispatch_skipped_when_no_channel_configured() -> None:
    settings = NotificationSettings(
        email_enabled=False,
        smtp_host=None,
        smtp_port=25,
        smtp_username=None,
        smtp_password=None,
        smtp_sender=None,
        email_to=None,
        smtp_use_tls=False,
        wecom_enabled=False,
        wecom_webhook=None,
        wecom_single_recipient=None,
    )
    dispatcher = NotificationDispatcher(settings=settings)

    results = dispatcher.dispatch("hello")
    assert len(results) == 1
    assert results[0].channel == "none"
    assert results[0].status == "skipped"
