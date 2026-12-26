from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from enum import StrEnum


class RealmRequestStatus(StrEnum):
    WAITING_RESULT = "waiting_result"
    COMPLETED = "completed"
    EXPIRED = "expired"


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
    content: str = ""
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


@dataclass(slots=True, frozen=True)
class BossBattle:
    boss_name: str


@dataclass(slots=True, frozen=True)
class BossDefeatSummary:
    boss_name: str
    cultivation_gain: int
    defeated_at: datetime
    interval_since_previous: int | None
    average_interval: Decimal | None


@dataclass(slots=True)
class PendingRealmRequest:
    request_key: str
    group_openid: str
    user_openid: str
    user_qq_name: str | None
    command_message_key: str
    requested_at: datetime
    expires_at: datetime
    status: RealmRequestStatus = RealmRequestStatus.WAITING_RESULT
    matched_source_message_key: str | None = None
    match_confidence: str | None = None
    failure_reason: str | None = None
