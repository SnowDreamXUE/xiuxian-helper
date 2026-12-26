from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from bot.parsers.boss import parse_boss_battle
from bot.parsers.markers import is_daily_status_message, is_realm_result_message
from bot.parsers.realm import parse_realm_message
from bot.platform.qq.interfaces import InboundMessage
from bot.services.realm_request import MatchResult, RealmRequestManager


@dataclass(slots=True)
class RouteResult:
    reply: str | None = None
    reply_markdown: str | None = None
    request_match: MatchResult | None = None
    sender_identity_learned: bool = False


class MessageRouter:
    def __init__(
        self,
        request_manager: RealmRequestManager,
        group_repository=None,
        receipt_repository=None,
        timezone_name: str = "Asia/Shanghai",
    ) -> None:
        self.request_manager = request_manager
        self.group_repository = group_repository
        self.receipt_repository = receipt_repository
        self.display_timezone = ZoneInfo(timezone_name)
        self.xiaoxiao_members_by_group: dict[str, str] = {}
        self.pending_identity_bindings: dict[tuple[str, str], datetime] = {}

    async def handle(self, message: InboundMessage, now: datetime) -> RouteResult:
        if is_daily_status_message(message.content):
            return await self._handle_identity_binding(message, now)

        boss_battle = parse_boss_battle(message.content)
        if boss_battle is not None and message.group_openid:
            expected_sender = await self._expected_xiaoxiao_sender(message.group_openid)
            if expected_sender != message.sender_openid:
                return RouteResult()
            if self.receipt_repository is not None:
                await self.receipt_repository.record_boss_battle(
                    source_message_id=message.message_key,
                    group_openid=message.group_openid,
                    battle=boss_battle,
                    defeated_at=message.occurred_at or now,
                    pending_timeout=self.request_manager.timeout,
                )
            return RouteResult()

        if is_realm_result_message(message.content):
            group_openid = message.group_openid or ""
            expected_sender = await self._expected_xiaoxiao_sender(group_openid)
            if not expected_sender:
                return RouteResult()
            if expected_sender and expected_sender != message.sender_openid:
                return RouteResult()
            result = await self._handle_realm_result(message, now)
            return result
        if not message.is_at_assistant:
            return RouteResult()
        command = " ".join(message.content.replace("\u3000", " ").split()).strip()
        if command == "日常" and message.group_openid:
            self.pending_identity_bindings[(message.group_openid, message.user_openid)] = now
            return RouteResult(reply="已开始识别小小修仙，请等待它回复带有日常清单的消息。")
        if command == "秘域结算" and message.group_openid:
            request = self.request_manager.create(
                group_openid=message.group_openid,
                user_openid=message.user_openid,
                user_qq_name=(message.user_qq_name or None),
                command_message_key=message.message_key,
                now=now,
            )
            if request.command_message_key != message.message_key:
                return RouteResult(reply="你已有一条秘域结算请求正在等待处理。")
            return RouteResult()
        if command in {"帮助", "help"}:
            return RouteResult(reply="支持命令：秘域结算。首次使用请发送“日常”识别小小修仙。")
        return RouteResult(reply="无法识别命令，请发送“帮助”查看支持的命令。")

    async def _expected_xiaoxiao_sender(self, group_openid: str) -> str | None:
        expected_sender = self.xiaoxiao_members_by_group.get(group_openid)
        if expected_sender is None and self.group_repository is not None:
            expected_sender = await self.group_repository.get_xiaoxiao_sender_openid(group_openid)
            if expected_sender:
                self.xiaoxiao_members_by_group[group_openid] = expected_sender
        return expected_sender

    async def _handle_identity_binding(self, message: InboundMessage, now: datetime) -> RouteResult:
        if not message.group_openid or not self.group_repository:
            return RouteResult()
        pending = [
            (key, requested_at)
            for key, requested_at in self.pending_identity_bindings.items()
            if key[0] == message.group_openid
            and key[1] in message.mentioned_user_openids
            and now - requested_at <= timedelta(minutes=10)
        ]
        if len(pending) != 1:
            return RouteResult()
        key, _ = pending[0]
        if message.sender_openid == key[1]:
            return RouteResult()
        await self.group_repository.bind_xiaoxiao(
            group_openid=message.group_openid,
            sender_openid=message.sender_openid,
            verified_by_user_openid=key[1],
            verified_at=now,
            source_message_key=message.message_key,
        )
        self.xiaoxiao_members_by_group[message.group_openid] = message.sender_openid
        del self.pending_identity_bindings[key]
        return RouteResult(
            reply="已识别并绑定小小修仙在本群的身份。",
            sender_identity_learned=True,
        )

    async def _handle_realm_result(self, message: InboundMessage, now: datetime) -> RouteResult:
        if not message.group_openid or not is_realm_result_message(message.content):
            return RouteResult()
        match = self.request_manager.match_pending_request(
            group_openid=message.group_openid,
            message_key=message.message_key,
            now=now,
            mentioned_user_openids=message.mentioned_user_openids,
        )
        if match.request is None:
            return RouteResult(request_match=match)
        if match.request.user_openid == message.sender_openid:
            return RouteResult()
        parsed = parse_realm_message(message.content)
        if parsed.parse_status != "success":
            return RouteResult(reply="未识别到完整秘域结算，请等待小小修仙发送“此行探毕”消息。", request_match=match)
        boss_defeat = None
        if self.receipt_repository is not None:
            boss_defeat = await self.receipt_repository.record(
                source_message_id=message.message_key,
                group_openid=message.group_openid,
                user_openid=match.request.user_openid,
                user_qq_name=match.request.user_qq_name,
                received_at=message.occurred_at or now,
                parsed=parsed,
                request_started_at=match.request.requested_at,
                request_timeout=self.request_manager.timeout,
            )
        self.request_manager.mark_completed(match.request)
        formatted = format_realm_result(parsed, boss_defeat, self.display_timezone)
        return RouteResult(
            reply=formatted,
            reply_markdown=format_realm_result_markdown(formatted),
            request_match=match,
        )


def format_realm_result(parsed, boss_defeat=None, display_timezone=None) -> str:
    rewards = [reward for section in parsed.sections for reward in section.rewards]
    reward_text = "、".join(
        f"{reward.name}{f'（{reward.quality}）' if reward.quality else ''}"
        for reward in rewards
    ) or "无"
    spirit_stone_net = sum(section.spirit_stone_gain - section.spirit_stone_loss for section in parsed.sections)
    cultivation_net = sum(section.cultivation_gain - section.cultivation_loss for section in parsed.sections)

    def format_amount(amount: int) -> str:
        amount = abs(amount)
        units = ((10**16, "京"), (10**12, "兆"), (10**8, "亿"), (10**4, "万"))
        for divisor, unit in units:
            if abs(amount) >= divisor:
                value = Decimal(amount) / divisor
                compact = f"{value:.2f}".rstrip("0").rstrip(".")
                return f"{amount}（{compact}{unit}）"
        return str(amount)

    spirit_stone_label = "获得灵石" if spirit_stone_net >= 0 else "损失灵石"
    cultivation_label = "获得修为" if cultivation_net >= 0 else "损失修为"
    lines = [
        "秘域收获",
        f"{spirit_stone_label}：{format_amount(spirit_stone_net)}",
        f"{cultivation_label}：{format_amount(cultivation_net)}",
    ]
    if boss_defeat is not None:
        defeated_at = boss_defeat.defeated_at
        if display_timezone is not None:
            defeated_at = defeated_at.astimezone(display_timezone)
        lines.append(f"BOSS：{boss_defeat.boss_name}")
        lines.append(f"BOSS修为：{format_amount(boss_defeat.cultivation_gain)}（已计入修为总数）")
        lines.append(f"击败时间：{defeated_at:%Y-%m-%d %H:%M:%S}")
        if boss_defeat.interval_since_previous is not None:
            lines.append(f"距上次BOSS：{boss_defeat.interval_since_previous}次秘域探索")
        if boss_defeat.average_interval is not None:
            average = f"{boss_defeat.average_interval:.2f}".rstrip("0").rstrip(".")
            lines.append(f"平均：每{average}次秘域探索击败一次BOSS")
    lines.append(f"道具：{reward_text}")
    return "\n".join(lines)


def format_realm_result_markdown(formatted: str) -> str:
    lines = formatted.splitlines()
    if not lines:
        return formatted
    markdown_lines = [f"## {lines[0]}", ""]
    for line in lines[1:]:
        label, separator, value = line.partition("：")
        if separator:
            markdown_lines.append(f"- **{label}**：{value}")
        else:
            markdown_lines.append(f"- {line}")
    return "\n".join(markdown_lines)
