from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
from datetime import datetime

from app.application.realm_request_service import RealmRequestManager
from app.parsers.captcha import is_captcha_message, is_realm_result_message
from app.parsers.realm import parse_realm_message


def replay(path: Path) -> int:
    if path.suffix.lower() == ".md":
        return replay_markdown(path)
    return replay_jsonl(path)


def replay_jsonl(path: Path) -> int:
    mention_pattern = re.compile(r"<@!?([^>]+)>")
    mention_remove_pattern = re.compile(r"<@!?[^>]+>\s*")
    requests = RealmRequestManager()
    total = 0
    commands = 0
    parsed = 0
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        total += 1
        record = json.loads(line)
        raw_content = str(record.get("content", ""))
        content = mention_remove_pattern.sub("", raw_content).strip()
        command = " ".join(content.replace("\u3000", " ").split())
        group = str(record.get("group_openid", ""))
        sender = str(record.get("sender_openid", "unknown"))
        is_command = bool(mention_pattern.search(raw_content)) and command in {
            "秘域结算", "秘域统计", "师徒状态", "师徒提醒", "帮助", "help"
        }
        if is_command and command in {"秘域结算", "秘域统计"}:
            request = requests.create(
                group_openid=group,
                user_openid=sender,
                command_message_key=str(record.get("message_id", line_number)),
                now=datetime.now().astimezone(),
            )
            commands += 1
            print(f"[{line_number}] command request={request.request_key}")
            continue
        if is_captcha_message(content) or is_realm_result_message(content):
            match = requests.match_pending_request(
                group_openid=group,
                message_key=str(record.get("message_id", line_number)),
                now=datetime.now().astimezone(),
                mentioned_user_openids=tuple(mention_pattern.findall(raw_content)),
            )
            if match.request is None:
                continue
            if is_captcha_message(content):
                requests.mark_captcha(match.request, datetime.now().astimezone())
                continue
            result = parse_realm_message(content)
            requests.mark_completed(match.request, partial=result.parse_status != "success")
            parsed += 1
            print(
                f"[{line_number}] matched=True realm={result.realm_name or 'unknown'} "
                f"status={result.parse_status} sections={len(result.sections)} "
                f"rewards={sum(len(section.rewards) for section in result.sections)}"
            )
    print(f"read={total} commands={commands} parsed={parsed}")
    return 0


def replay_markdown(path: Path) -> int:
    """Replay 小小修仙群聊天记录中的完整秘域消息段落."""
    blocks = [block.strip() for block in path.read_text(encoding="utf-8").split("\n\n")]
    total = 0
    matched = 0
    for line_number, content in enumerate(blocks, 1):
        if "🧭秘域探险" not in content:
            continue
        total += 1
        result = parse_realm_message(content)
        matched += 1
        print(
            f"[{line_number}] realm={result.realm_name or 'unknown'} "
            f"status={result.parse_status} sections={len(result.sections)} "
            f"rewards={sum(len(section.rewards) for section in result.sections)}"
        )
    print(f"read={total} matched={matched}")
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description="Replay captured QQ group messages")
    parser.add_argument("path", type=Path)
    args = parser.parse_args()
    raise SystemExit(replay(args.path))


if __name__ == "__main__":
    main()
