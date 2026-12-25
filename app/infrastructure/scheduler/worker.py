from __future__ import annotations

import asyncio
import logging

from app.infrastructure.qq.interfaces import MessageSender

logger = logging.getLogger(__name__)


class ReminderWorker:
    """提醒扫描器骨架。数据库查询和原子状态更新在下一步接入。"""

    def __init__(self, sender: MessageSender, interval_seconds: int = 15) -> None:
        self.sender = sender
        self.interval_seconds = interval_seconds
        self._stopped = False

    async def run(self) -> None:
        while not self._stopped:
            await self.scan_once()
            await asyncio.sleep(self.interval_seconds)

    async def scan_once(self) -> None:
        logger.debug("提醒扫描器运行一次，等待数据库提醒仓储接入")

    def stop(self) -> None:
        self._stopped = True
