from __future__ import annotations

import logging
from pathlib import Path

from bot.client import XiuxianBotClient
from bot.logging_config import configure_logging
from bot.persistence.database import create_schema
from config.loader import load_config

logger = logging.getLogger(__name__)


def run_bot(config_path: str | Path | None = None) -> None:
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
