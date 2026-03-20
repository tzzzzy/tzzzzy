from __future__ import annotations

from backend.notifier.service import NotificationConfig, SignalSummary, build_notification_text, plan_channels


def test_build_notification_text_with_zero_signal() -> None:
    text = build_notification_text(SignalSummary(trade_date="2026-03-20", signal_count=0))
    assert text == "2026-03-20 今日无信号"


def test_build_notification_text_with_signals() -> None:
    text = build_notification_text(SignalSummary(trade_date="2026-03-20", signal_count=5))
    assert text == "2026-03-20 今日筛选到 5 条信号"


def test_plan_channels_requires_single_wecom_recipient() -> None:
    channels = plan_channels(NotificationConfig(email_enabled=True, wecom_enabled=True, wecom_single_recipient=None))
    assert channels == ["email"]

    channels2 = plan_channels(NotificationConfig(email_enabled=True, wecom_enabled=True, wecom_single_recipient="alice"))
    assert channels2 == ["email", "wecom"]
