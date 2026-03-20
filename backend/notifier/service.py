from __future__ import annotations

from dataclasses import dataclass


@dataclass
class SignalSummary:
    trade_date: str
    signal_count: int


@dataclass
class NotificationConfig:
    email_enabled: bool = True
    wecom_enabled: bool = False
    wecom_single_recipient: str | None = None


def build_notification_text(summary: SignalSummary) -> str:
    if summary.signal_count == 0:
        return f"{summary.trade_date} 今日无信号"
    return f"{summary.trade_date} 今日筛选到 {summary.signal_count} 条信号"


def plan_channels(config: NotificationConfig) -> list[str]:
    channels: list[str] = []
    if config.email_enabled:
        channels.append("email")

    if config.wecom_enabled and config.wecom_single_recipient:
        channels.append("wecom")

    return channels
