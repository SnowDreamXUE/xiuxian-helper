from __future__ import annotations

import re

from bot.models.realm import BossBattle, RealmParseResult
from bot.parsers.numbers import parse_amount

_PARTICIPANT_RE = re.compile(r"^\s*(?P<name>[^:：\n]+?)\s*[:：]\s*\d+\s*人\s*$", re.MULTILINE)
_CULTIVATION_RE = re.compile(r"获得修为\s*([+\-]?[\d,，.]+(?:万|亿|兆)?)")


def parse_boss_battle(content: str) -> BossBattle | None:
    if "参与队伍数" not in content or not re.search(r"道友\s*获胜[！!]", content):
        return None

    opponents = [
        match.group("name").strip()
        for match in _PARTICIPANT_RE.finditer(content)
        if match.group("name").strip() != "道友"
    ]
    if not opponents:
        return None
    return BossBattle(boss_name="、".join(dict.fromkeys(opponents)))


def boss_cultivation_gain(parsed: RealmParseResult, boss_names: str) -> tuple[str, int] | None:
    leave_section = next((section for section in parsed.sections if section.source_kind == "leave"), None)
    if leave_section is None:
        return None

    candidates = boss_names.split("、")
    for line in leave_section.content.splitlines():
        match = _CULTIVATION_RE.search(line)
        if match is None:
            continue
        matched_names = [name for name in candidates if name in line]
        if matched_names:
            boss_name = max(matched_names, key=len)
            return boss_name, parse_amount(match.group(1))
    return None
