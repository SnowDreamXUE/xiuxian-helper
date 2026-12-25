from __future__ import annotations

import asyncio
import logging
import re
from datetime import datetime, timezone

import botpy
from botpy.message import GroupMessage

from app.application.message_router import MessageRouter
from app.application.realm_request_service import RealmRequestManager
from app.config import AppConfig, load_config
from app.infrastructure.qq.interfaces import InboundMessage
from app.infrastructure.qq.message_capture import MessageCapture
from app.infrastructure.persistence.database import create_engine, create_schema, create_session_factory
from app.infrastructure.persistence.repositories import BotIdentityBindingRepository
from app.logging_config import configure_logging

logger = logging.getLogger(__name__)
_MENTION_RE = re.compile(r"<@!?[^>]+>\s*")
_MENTION_ID_RE = re.compile(r"<@!?([^>]+)>")


def _message_time(message: GroupMessage) -> datetime:
    timestamp = getattr(message, "timestamp", None)
    if isinstance(timestamp, datetime):
        return timestamp
    return datetime.now(timezone.utc)


class XiuxianBotClient(botpy.Client):
    def __init__(self, config: AppConfig) -> None:
        intents = botpy.Intents(public_messages=True)
        super().__init__(intents=intents, bot_log=False)
        self.config = config
        self.request_manager = RealmRequestManager(
            timeout_seconds=config.realm.request_timeout_seconds,
            captcha_timeout_seconds=config.realm.captcha_wait_timeout_seconds,
        )
        self.db_engine = create_engine(config.database)
        self.db_session_factory = create_session_factory(self.db_engine)
        self.router = MessageRouter(
            self.request_manager,
            BotIdentityBindingRepository(self.db_session_factory),
        )
        self.message_capture = MessageCapture(config.capture_dir, config.capture_messages)

    async def on_ready(self) -> None:
        # botpy 1.2.1 exposes the public group message intent but does not
        # register the GROUP_MESSAGE_CREATE parser. Register the SDK's own
        # GroupMessage model so unmentioned game-bot replies reach the router.
        self._connection.parser["group_message_create"] = self._parse_group_message_create
        logger.info("QQ 机器人已连接，robot=%s", getattr(self.robot, "id", "unknown"))

    def _parse_group_message_create(self, payload: dict) -> None:
        message = GroupMessage(self.api, payload.get("id"), payload.get("d", {}))
        self._connection.dispatch("group_message_create", message)

    async def on_group_at_message_create(self, message: GroupMessage) -> None:
        await self._handle_group_message(message, is_at_assistant=True)

    async def on_group_message_create(self, message: GroupMessage) -> None:
        await self._handle_group_message(message, is_at_assistant=False)

    async def _handle_group_message(self, message: GroupMessage, is_at_assistant: bool) -> None:
        content = (message.content or "").strip()
        normalized_content = _MENTION_RE.sub("", content).strip()
        sender = getattr(getattr(message, "author", None), "member_openid", None) or "unknown"
        mentioned_users = tuple(_MENTION_ID_RE.findall(content))
        command_like = _MENTION_RE.sub("", content).strip()
        has_mention = bool(_MENTION_ID_RE.search(content))
        is_command_mention = has_mention and command_like in {
            "秘域结算",
            "秘域统计",
            "日常",
            "师徒状态",
            "师徒提醒",
            "帮助",
            "help",
        }
        inbound = InboundMessage(
            platform="qq",
            scene_type="group",
            group_openid=message.group_openid,
            user_openid=sender,
            sender_openid=sender,
            message_key=str(message.id),
            content=normalized_content,
            is_at_assistant=is_at_assistant or is_command_mention,
            reply_to_message_key=getattr(getattr(message, "message_reference", None), "message_id", None),
            mentioned_user_openids=mentioned_users,
        )
        self.message_capture.write(
            event_type="group_at_message_create" if is_at_assistant else "group_message_create",
            message=message,
            content=content,
            sender_openid=sender,
        )
        logger.debug(
            "收到群消息 at_assistant=%s group=%s sender=%s message=%s raw_content=%r",
            is_at_assistant,
            inbound.group_openid,
            inbound.sender_openid,
            inbound.message_key,
            content,
        )
        result = await self.router.handle(inbound, _message_time(message))
        if result.request_match is not None:
            logger.debug(
                "秘域消息匹配结果 matched=%s reason=%s request=%s",
                result.request_match.request is not None,
                result.request_match.reason,
                result.request_match.request.request_key if result.request_match.request else None,
            )
        if result.parse_result is not None:
            logger.info(
                "秘域结算解析完成 status=%s sections=%s rewards=%s",
                result.parse_result.parse_status,
                len(result.parse_result.sections),
                sum(len(section.rewards) for section in result.parse_result.sections),
            )
        if result.sender_identity_learned:
            logger.info(
                "已自动识别小小修仙群内身份 group=%s sender=%s",
                inbound.group_openid,
                inbound.sender_openid,
            )
        if result.reply:
            await message.reply(content=result.reply)


def run_bot(config_path: str = "config.toml") -> None:
    config = load_config(config_path)
    configure_logging(config)
    if not config.qq.app_id or not config.qq.app_secret:
        raise RuntimeError("config.toml 缺少 QQ app_id 或 app_secret")
    client = XiuxianBotClient(config)
    try:
        client.loop.run_until_complete(create_schema(client.db_engine))
        client.run(config.qq.app_id, config.qq.app_secret)
    except Exception:
        logger.exception("QQ Bot 登录或运行失败，已隐藏认证凭证")
        raise
    finally:
        if not client.loop.is_closed():
            client.loop.run_until_complete(client.db_engine.dispose())
