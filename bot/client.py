from __future__ import annotations

import logging

import botpy
from botpy.message import GroupMessage

from bot.handlers.group_message import handle_group_message
from bot.persistence.database import create_engine, create_session_factory
from bot.persistence.repositories import GroupRepository, RealmSettlementRepository
from bot.services.message_router import MessageRouter
from bot.services.realm_request import RealmRequestManager
from config.loader import AppConfig

logger = logging.getLogger(__name__)


class XiuxianBotClient(botpy.Client):
    def __init__(self, config: AppConfig) -> None:
        intents = botpy.Intents(public_messages=True)
        super().__init__(intents=intents, bot_log=False)
        self.config = config
        self.request_manager = RealmRequestManager(
            timeout_seconds=config.realm.request_timeout_seconds,
        )
        self.db_engine = create_engine(config.database)
        self.db_session_factory = create_session_factory(self.db_engine)
        self.router = MessageRouter(
            self.request_manager,
            group_repository=GroupRepository(self.db_session_factory),
            receipt_repository=RealmSettlementRepository(self.db_session_factory),
        )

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
        await handle_group_message(self.router, message, is_at_assistant=True)

    async def on_group_message_create(self, message: GroupMessage) -> None:
        await handle_group_message(self.router, message, is_at_assistant=False)
