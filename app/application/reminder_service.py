from __future__ import annotations

from datetime import datetime, timedelta

from app.domain.models import ReminderStatus
from app.parsers.apprenticeship import ParsedApprentice, reminder_time


def build_reminder_values(
    owner_user_openid: str,
    group_openid: str,
    apprentice: ParsedApprentice,
    before_minutes: int = 5,
) -> dict[str, object] | None:
    if apprentice.can_transfer_at is None:
        return None
    can_transfer_at = apprentice.can_transfer_at
    remind_at = reminder_time(can_transfer_at, before_minutes)
    now = datetime.now(can_transfer_at.tzinfo) if can_transfer_at.tzinfo else datetime.now()
    return {
        "owner_user_openid": owner_user_openid,
        "group_openid": group_openid,
        "apprentice_name": apprentice.name,
        "can_transfer_at": can_transfer_at,
        "remind_at": remind_at,
        "status": ReminderStatus.DUE.value if remind_at <= now else ReminderStatus.PENDING.value,
        "delivery_policy": "proactive_group_message",
    }


def reminder_message(apprentice_name: str, can_transfer_at: datetime, now: datetime) -> str:
    if can_transfer_at <= now:
        return f"师徒传功提醒\n{apprentice_name} 已可传功。"
    remaining = can_transfer_at - now
    minutes = max(1, int(remaining.total_seconds() // 60))
    return f"师徒传功提醒\n{apprentice_name} 将在约 {minutes} 分钟后可传功。"
