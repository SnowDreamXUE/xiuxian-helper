from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol


@dataclass(slots=True, frozen=True)
class InboundMessage:
    platform: str
    scene_type: str
    group_openid: str | None
    user_openid: str
    sender_openid: str
    message_key: str
    content: str
    is_at_assistant: bool
    reply_to_message_key: str | None = None
    mentioned_user_openids: tuple[str, ...] = ()
    user_qq_name: str | None = None
    occurred_at: datetime | None = None


class MessageSender(Protocol):
    async def send_passive_reply(self, message: InboundMessage, content: str) -> None: ...
    async def send_group_message(self, group_openid: str, content: str) -> None: ...
