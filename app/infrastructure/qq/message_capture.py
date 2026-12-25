from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from threading import Lock
from typing import Any


class MessageCapture:
    """Write complete inbound group messages to local JSONL test fixtures."""

    def __init__(self, directory: str | Path, enabled: bool = True) -> None:
        self.directory = Path(directory)
        self.enabled = enabled
        self._lock = Lock()

    def write(self, *, event_type: str, message: Any, content: str, sender_openid: str) -> None:
        if not self.enabled:
            return
        received_at = datetime.now().astimezone()
        self.directory.mkdir(parents=True, exist_ok=True)
        record = {
            "event_type": event_type,
            "received_at": received_at.isoformat(),
            "message_id": str(getattr(message, "id", "")),
            "group_openid": getattr(message, "group_openid", None),
            "sender_openid": sender_openid,
            "timestamp": str(getattr(message, "timestamp", "")),
            "mentions": [getattr(item, "id", None) for item in getattr(message, "mentions", [])],
            "attachments": [
                {
                    "id": getattr(item, "id", None),
                    "filename": getattr(item, "filename", None),
                    "content_type": getattr(item, "content_type", None),
                    "url": getattr(item, "url", None),
                }
                for item in getattr(message, "attachments", [])
            ],
            "message_reference": getattr(
                getattr(message, "message_reference", None), "message_id", None
            ),
            "seq": getattr(message, "seq", None),
            "seq_in_channel": getattr(message, "seq_in_channel", None),
            "content": content,
        }
        path = self.directory / f"qq-group-{received_at:%Y%m%d}.jsonl"
        with self._lock, path.open("a", encoding="utf-8") as file:
            file.write(json.dumps(record, ensure_ascii=False) + "\n")
