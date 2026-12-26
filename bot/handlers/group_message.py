from __future__ import annotations

import logging
import re
from datetime import datetime, timezone
from typing import TYPE_CHECKING

from bot.logging_config import group_logging_context
from bot.platform.qq.interfaces import InboundMessage
from bot.services.message_router import MessageRouter

if TYPE_CHECKING:
    from botpy.message import GroupMessage

logger = logging.getLogger(__name__)
_MENTION_RE = re.compile(r"<@!?[^>]+>\s*")
_MENTION_ID_RE = re.compile(r"<@!?([^>]+)>")


async def handle_group_message(
    router: MessageRouter, message: GroupMessage, *, is_at_assistant: bool
) -> None:
    with group_logging_context(getattr(message, "group_openid", None)):
        content = (message.content or "").strip()
        normalized_content = _MENTION_RE.sub("", content).strip()
        sender = getattr(getattr(message, "author", None), "member_openid", None) or "unknown"
        user_qq_name = (
            getattr(message, "member_nick", None)
            or getattr(getattr(message, "member", None), "nick", None)
        )
        raw_timestamp = getattr(message, "timestamp", None)
        if isinstance(raw_timestamp, datetime):
            occurred_at = raw_timestamp
        elif isinstance(raw_timestamp, str):
            try:
                occurred_at = datetime.fromisoformat(raw_timestamp.replace("Z", "+00:00"))
            except ValueError:
                occurred_at = None
        else:
            occurred_at = None
        mentioned_users = tuple(_MENTION_ID_RE.findall(content))
        is_realm_command = normalized_content == "秘域结算"
        is_command_mention = bool(mentioned_users) and normalized_content in {"日常", "帮助", "help"}
        inbound = InboundMessage(
            platform="qq",
            scene_type="group",
            group_openid=message.group_openid,
            user_openid=sender,
            sender_openid=sender,
            message_key=str(message.id),
            content=normalized_content,
            is_at_assistant=is_at_assistant or is_realm_command or is_command_mention,
            reply_to_message_key=getattr(getattr(message, "message_reference", None), "message_id", None),
            mentioned_user_openids=mentioned_users,
            user_qq_name=user_qq_name,
            occurred_at=occurred_at,
        )
        logger.debug(
            "收到群消息 at_assistant=%s group=%s sender=%s message=%s raw_content=%r",
            is_at_assistant,
            inbound.group_openid,
            inbound.sender_openid,
            inbound.message_key,
            content,
        )
        logger.debug("群消息是否包含昵称 member_nick_present=%s", bool(user_qq_name))
        result = await router.handle(inbound, datetime.now(timezone.utc))
        if result.request_match is not None:
            logger.debug(
                "秘域消息匹配结果 matched=%s reason=%s request=%s",
                result.request_match.request is not None,
                result.request_match.reason,
                result.request_match.request.request_key if result.request_match.request else None,
            )
        if result.sender_identity_learned:
            logger.info(
                "已自动识别小小修仙群内身份 group=%s sender=%s",
                inbound.group_openid,
                inbound.sender_openid,
            )
        if result.reply_markdown:
            await message.reply(msg_type=2, markdown={"content": result.reply_markdown})
        elif result.reply:
            await message.reply(content=result.reply)
