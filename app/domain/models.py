from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from enum import StrEnum


class RealmRequestStatus(StrEnum):
    REQUESTED = "requested"
    WAITING_RESULT = "waiting_result"
    CAPTCHA_DETECTED = "captcha_detected"
    WAITING_AFTER_CAPTCHA = "waiting_after_captcha"
    PARSING = "parsing"
    COMPLETED = "completed"
    PARTIAL = "partial"
    EXPIRED = "expired"
    CANCELLED = "cancelled"


class ReminderStatus(StrEnum):
    PENDING = "pending"
    DUE = "due"
    SENT = "sent"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass(slots=True)
class Reward:
    category: str
    name: str
    quality: str | None = None
    quantity: int = 1
    durability_change: int | None = None


@dataclass(slots=True)
class ParsedSection:
    source_kind: str
    phase: str
    section_index: int | None
    spirit_stone_gain: int = 0
    spirit_stone_loss: int = 0
    cultivation_gain: int = 0
    cultivation_loss: int = 0
    hp_loss_percent: Decimal | None = None
    mp_loss_percent: Decimal | None = None
    rewards: list[Reward] = field(default_factory=list)
    achievements: list[str] = field(default_factory=list)


@dataclass(slots=True)
class RealmParseResult:
    realm_name: str | None
    route_text: str | None
    sections: list[ParsedSection]
    parse_status: str
    errors: list[str] = field(default_factory=list)

    @property
    def settlement(self) -> ParsedSection | None:
        return next((section for section in self.sections if section.source_kind == "settlement"), None)


@dataclass(slots=True)
class PendingRealmRequest:
    request_key: str
    group_openid: str
    user_openid: str
    command_message_key: str
    requested_at: datetime
    expires_at: datetime
    status: RealmRequestStatus = RealmRequestStatus.REQUESTED
    captcha_detected_at: datetime | None = None
    matched_source_message_key: str | None = None
    match_confidence: str | None = None
    failure_reason: str | None = None
