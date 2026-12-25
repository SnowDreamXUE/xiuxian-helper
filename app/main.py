from __future__ import annotations

import asyncio
import logging
import sys

from app.config import load_config
from app.infrastructure.persistence.database import create_engine, create_schema
from app.logging_config import configure_logging
from app.qq_runtime import run_bot


async def run() -> None:
    config = load_config()
    configure_logging(config)
    engine = create_engine(config.database)
    await create_schema(engine)
    logging.info("数据库结构已初始化，MySQL 地址 %s:%s", config.database.host, config.database.port)
    await engine.dispose()


if __name__ == "__main__":
    if "--bot" in sys.argv:
        run_bot()
    else:
        asyncio.run(run())
