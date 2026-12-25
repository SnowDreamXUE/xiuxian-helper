from __future__ import annotations

import logging
import re
from contextlib import contextmanager
from contextvars import ContextVar
from logging.handlers import TimedRotatingFileHandler
from pathlib import Path
from typing import Iterator


_GROUP_CONTEXT: ContextVar[str | None] = ContextVar("group_openid", default=None)
_SAFE_PATH_PART = re.compile(r"[^A-Za-z0-9_.-]+")


def _group_directory_name(group_openid: object) -> str:
    value = str(group_openid or "unknown").strip()
    value = _SAFE_PATH_PART.sub("_", value).strip("._")
    return value or "unknown"


@contextmanager
def group_logging_context(group_openid: str | None) -> Iterator[None]:
    token = _GROUP_CONTEXT.set(group_openid)
    try:
        yield
    finally:
        _GROUP_CONTEXT.reset(token)


class _GroupContextFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        if not getattr(record, "group_openid", None):
            record.group_openid = _GROUP_CONTEXT.get()
        return True


class _GroupRoutingHandler(logging.Handler):
    def __init__(self, log_dir: Path, formatter: logging.Formatter) -> None:
        super().__init__()
        self.log_dir = log_dir
        self.formatter = formatter
        self._handlers: dict[str, TimedRotatingFileHandler] = {}

    def _handler_for(self, group_openid: object) -> TimedRotatingFileHandler:
        directory_name = _group_directory_name(group_openid)
        handler = self._handlers.get(directory_name)
        if handler is not None:
            return handler
        directory = self.log_dir / directory_name if directory_name != "unknown" else self.log_dir
        directory.mkdir(parents=True, exist_ok=True)
        handler = TimedRotatingFileHandler(
            directory / "xiuxian-helper.log",
            when="midnight",
            interval=1,
            backupCount=30,
            encoding="utf-8",
        )
        handler.setFormatter(self.formatter)
        self._handlers[directory_name] = handler
        return handler

    def emit(self, record: logging.LogRecord) -> None:
        try:
            with self.lock:
                self._handler_for(getattr(record, "group_openid", None)).emit(record)
        except Exception:
            self.handleError(record)

    def close(self) -> None:
        with self.lock:
            for handler in self._handlers.values():
                handler.close()
            self._handlers.clear()
        super().close()


def configure_logging(config) -> None:
    log_dir = Path(config.log_dir)
    log_dir.mkdir(parents=True, exist_ok=True)
    formatter = logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s")
    file_handler = _GroupRoutingHandler(log_dir, formatter)
    file_handler.addFilter(_GroupContextFilter())
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.ERROR)
    console_handler.setFormatter(formatter)
    console_handler.addFilter(_GroupContextFilter())
    root_logger = logging.getLogger()
    root_logger.handlers.clear()
    root_logger.setLevel(getattr(logging, config.log_level.upper(), logging.DEBUG))
    root_logger.addHandler(file_handler)
    root_logger.addHandler(console_handler)
