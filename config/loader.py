from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
import tomllib


@dataclass(frozen=True)
class DatabaseConfig:
    host: str = "127.0.0.1"
    port: int = 3007
    name: str = "xiuxian_helper"
    user: str = "xiuxian"
    password: str = ""
    pool_size: int = 5
    max_overflow: int = 10

    @property
    def async_url(self) -> str:
        from urllib.parse import quote_plus
        password = quote_plus(self.password)
        return (
            f"mysql+asyncmy://{quote_plus(self.user)}:{password}"
            f"@{self.host}:{self.port}/{self.name}?charset=utf8mb4"
        )


@dataclass(frozen=True)
class QQConfig:
    app_id: str = ""
    app_secret: str = ""


@dataclass(frozen=True)
class RealmConfig:
    request_timeout_seconds: int = 600


@dataclass(frozen=True)
class WebConfig:
    enabled: bool = False
    bind_host: str = "127.0.0.1"
    port: int = 8080


@dataclass(frozen=True)
class AppConfig:
    timezone: str
    log_level: str
    log_dir: str
    database: DatabaseConfig
    qq: QQConfig
    realm: RealmConfig
    web: WebConfig


def _env_or_empty(name: str) -> str:
    return os.getenv(name, "").strip()


def load_config(path: str | Path | None = None) -> AppConfig:
    config_path = (
        Path(path)
        if path is not None
        else Path(__file__).resolve().parent.parent / "config.toml"
    )
    raw = {}
    if config_path.exists():
        with config_path.open("rb") as file:
            raw = tomllib.load(file)

    app = raw.get("app", {})
    db = raw.get("database", {})
    qq = raw.get("qq", {})
    realm = raw.get("realm", {})
    web = raw.get("web", {})

    db_password = str(db.get("password", ""))
    return AppConfig(
        timezone=app.get("timezone", "Asia/Shanghai"),
        log_level=app.get("log_level", "INFO"),
        log_dir=app.get("log_dir", "log"),
        database=DatabaseConfig(
            host=db.get("host", "127.0.0.1"),
            port=int(db.get("port", 3007)),
            name=db.get("name", "xiuxian_helper"),
            user=db.get("user", "xiuxian"),
            password=db_password,
            pool_size=int(db.get("pool_size", 5)),
            max_overflow=int(db.get("max_overflow", 10)),
        ),
        qq=QQConfig(
            app_id=str(qq.get("app_id", "")) or _env_or_empty(qq.get("app_id_env", "QQBOT_APP_ID")),
            app_secret=str(qq.get("app_secret", "")) or _env_or_empty(qq.get("app_secret_env", "QQBOT_APP_SECRET")),
        ),
        realm=RealmConfig(
            request_timeout_seconds=int(realm.get("request_timeout_seconds", 600)),
        ),
        web=WebConfig(
            enabled=bool(web.get("enabled", False)),
            bind_host=str(web.get("bind_host", "127.0.0.1")),
            port=int(web.get("port", 8080)),
        ),
    )
