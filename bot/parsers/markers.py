from __future__ import annotations


def is_realm_result_message(content: str) -> bool:
    markers = ("此行探毕", "🧭秘域探险", "【离开】")
    return any(marker in content for marker in markers)


def is_daily_status_message(content: str) -> bool:
    return "今日日常清单" in content and "当前状态" in content
