from __future__ import annotations

import re

_CAPTCHA_PATTERNS = (
    re.compile(r"验证码"),
    re.compile(r"请完成验证"),
    re.compile(r"滑块验证"),
    re.compile(r"安全验证"),
)


def is_captcha_message(content: str) -> bool:
    return any(pattern.search(content) for pattern in _CAPTCHA_PATTERNS)


def is_realm_result_message(content: str) -> bool:
    markers = ("此行探毕", "🧭秘域探险", "【离开】")
    return any(marker in content for marker in markers)


def is_daily_status_message(content: str) -> bool:
    return "今日日常清单" in content and "当前状态" in content
