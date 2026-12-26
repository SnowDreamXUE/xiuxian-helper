from __future__ import annotations

import argparse
import asyncio
import logging

from bot.logging_config import configure_logging
from bot.persistence.database import create_engine, create_schema
from config.loader import load_config


async def initialize_database() -> None:
    config = load_config()
    configure_logging(config)
    engine = create_engine(config.database)
    try:
        await create_schema(engine)
        logging.info("数据库结构已初始化，MySQL 地址 %s:%s", config.database.host, config.database.port)
    finally:
        await engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(description="小小修仙 QQ 机器人助手")
    parser.add_argument("--bot", action="store_true", help="启动 QQ 机器人")
    args = parser.parse_args()
    if args.bot:
        from bot.runtime import run_bot

        run_bot()
    else:
        asyncio.run(initialize_database())


if __name__ == "__main__":
    main()
