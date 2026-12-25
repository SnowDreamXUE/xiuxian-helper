from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
import re

_DURATION_RE = re.compile(
    r"(?:(?P<days>\d+)天)?\s*"
    r"(?:(?P<hours>\d+)小时)?\s*"
    r"(?:(?P<minutes>\d+)分钟)?\s*"
    r"(?:(?P<seconds>\d+)秒)?\s*后可传功"
)


@dataclass(slots=True)
class ParsedApprentice:
    name: str
    status: str
    intimacy: int | None
    activity_text: str | None
    can_transfer_at: datetime | None


@dataclass(slots=True)
class ApprenticeshipParseResult:
    character_name: str | None
    master_name: str | None
    apprentices: list[ParsedApprentice]
    parse_status: str


def parse_transfer_time(status: str, received_at: datetime) -> datetime | None:
    if "可传功" not in status:
        return None
    if status.strip() == "可传功":
        return received_at
    match = _DURATION_RE.search(status)
    if not match:
        return None
    duration = timedelta(
        days=int(match.group("days") or 0),
        hours=int(match.group("hours") or 0),
        minutes=int(match.group("minutes") or 0),
        seconds=int(match.group("seconds") or 0),
    )
    return received_at + duration


def reminder_time(can_transfer_at: datetime, before_minutes: int = 5) -> datetime:
    return can_transfer_at - timedelta(minutes=before_minutes)


def parse_apprentice_line(line: str, received_at: datetime) -> ParsedApprentice | None:
    line = line.strip()
    if not line or line.startswith("徒弟列表") or line.startswith("亲密度"):
        return None
    match = re.match(r"^(?P<name>.+?)\s+(?P<status>可传功|(?:\d+天)?(?:\d+小时)?(?:\d+分钟)?(?:\d+秒)?后可传功)", line)
    if not match:
        return None
    name = match.group("name").strip()
    status = match.group("status").strip()
    intimacy_match = re.search(r"亲密度\s*(\d+)", line)
    return ParsedApprentice(
        name=name,
        status=status,
        intimacy=int(intimacy_match.group(1)) if intimacy_match else None,
        activity_text=None,
        can_transfer_at=parse_transfer_time(status, received_at),
    )


def parse_apprenticeship_message(content: str, received_at: datetime) -> ApprenticeshipParseResult:
    lines = [line.strip() for line in content.splitlines() if line.strip()]
    character_name = None
    master_name = None
    apprentices: list[ParsedApprentice] = []
    for index, line in enumerate(lines):
        if line.endswith("的师徒状态"):
            character_name = line.removesuffix("的师徒状态").strip()
        elif line.startswith("师父："):
            master_name = line.removeprefix("师父：").strip()
        elif "徒弟列表" not in line:
            parsed = parse_apprentice_line(line, received_at)
            if parsed:
                apprentices.append(parsed)
    status = "success" if character_name and apprentices else "partial"
    return ApprenticeshipParseResult(character_name, master_name, apprentices, status)
