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
    assistant_bot_openid: str = ""
    xiaoxiao_group_member_openids: dict[str, str] | None = None


@dataclass(frozen=True)
class RealmConfig:
    request_timeout_seconds: int = 600
    captcha_wait_timeout_seconds: int = 600


@dataclass(frozen=True)
class ReminderConfig:
    enabled: bool = True
    before_minutes: int = 5
    scan_interval_seconds: int = 15
    retry_limit: int = 3


@dataclass(frozen=True)
class AppConfig:
    timezone: str
    log_level: str
    log_dir: str
    database: DatabaseConfig
    qq: QQConfig
    realm: RealmConfig
    reminder: ReminderConfig
    capture_messages: bool = True
    capture_dir: str = "capture"


def _env_or_empty(name: str) -> str:
    return os.getenv(name, "").strip()


def load_config(path: str | Path = "config.toml") -> AppConfig:
    config_path = Path(path)
    raw = {}
    if config_path.exists():
        with config_path.open("rb") as file:
            raw = tomllib.load(file)

    app = raw.get("app", {})
    db = raw.get("database", {})
    qq = raw.get("qq", {})
    realm = raw.get("realm", {})
    reminder = raw.get("reminder", {})
    capture = raw.get("capture", {})

    configured_password = db.get("password", "")
    db_password = str(configured_password) if configured_password else _env_or_empty(db.get("password_env", "XIUXIAN_DB_PASSWORD"))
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
            assistant_bot_openid=str(qq.get("assistant_bot_openid", "")) or _env_or_empty(qq.get("assistant_bot_openid_env", "QQBOT_ASSISTANT_OPENID")),
            xiaoxiao_group_member_openids={
                str(group_id): str(member_id)
                for group_id, member_id in qq.get("xiaoxiao_group_member_openids", {}).items()
            },
        ),
        realm=RealmConfig(
            request_timeout_seconds=int(realm.get("request_timeout_seconds", 600)),
            captcha_wait_timeout_seconds=int(realm.get("captcha_wait_timeout_seconds", 600)),
        ),
        reminder=ReminderConfig(
            enabled=bool(reminder.get("enabled", True)),
            before_minutes=int(reminder.get("before_minutes", 5)),
            scan_interval_seconds=int(reminder.get("scan_interval_seconds", 15)),
            retry_limit=int(reminder.get("retry_limit", 3)),
        ),
        capture_messages=bool(capture.get("enabled", True)),
        capture_dir=str(capture.get("dir", "capture")),
    )
