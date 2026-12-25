from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from app.application.realm_request_service import MatchResult, RealmRequestManager
from app.infrastructure.qq.interfaces import InboundMessage
from app.parsers.captcha import is_captcha_message, is_daily_status_message, is_realm_result_message
from app.parsers.realm import parse_realm_message


@dataclass(slots=True)
class RouteResult:
    reply: str | None = None
    parse_result: object | None = None
    request_match: MatchResult | None = None
    sender_identity_learned: bool = False


class MessageRouter:
    def __init__(self, request_manager: RealmRequestManager, identity_repository=None) -> None:
        self.request_manager = request_manager
        self.identity_repository = identity_repository
        self.xiaoxiao_members_by_group: dict[str, str] = {}
        self.pending_identity_bindings: dict[tuple[str, str], datetime] = {}

    async def handle(self, message: InboundMessage, now: datetime) -> RouteResult:
        if is_daily_status_message(message.content):
            return await self._handle_identity_binding(message, now)
        if is_captcha_message(message.content) or is_realm_result_message(message.content):
            group_openid = message.group_openid or ""
            expected_sender = self.xiaoxiao_members_by_group.get(group_openid)
            if expected_sender is None and self.identity_repository is not None:
                expected_sender = await self.identity_repository.get_sender_member_openid(
                    group_openid, "xiaoxiao"
                )
                if expected_sender:
                    self.xiaoxiao_members_by_group[group_openid] = expected_sender
            if not expected_sender:
                return RouteResult()
            if expected_sender and expected_sender != message.sender_openid:
                return RouteResult()
            result = self._handle_realm_result(message, now)
            return result
        if not message.is_at_assistant:
            return RouteResult()
        command = " ".join(message.content.replace("\u3000", " ").split()).strip()
        if command == "日常" and message.group_openid:
            self.pending_identity_bindings[(message.group_openid, message.user_openid)] = now
            return RouteResult(reply="已开始识别小小修仙，请等待它回复带有日常清单的消息。")
        if command in {"秘域结算", "秘域统计"} and message.group_openid:
            request = self.request_manager.create(
                group_openid=message.group_openid,
                user_openid=message.user_openid,
                command_message_key=message.message_key,
                now=now,
            )
            if request.command_message_key != message.message_key:
                return RouteResult(reply="你已有一条秘域结算请求正在等待处理。")
            return RouteResult(reply="已记录秘域结算请求，请完成小小修仙的验证并等待结算消息。")
        if command in {"师徒提醒", "师徒状态"}:
            return RouteResult(reply="师徒状态解析接口已预留，下一步接入群消息解析。")
        if command in {"帮助", "help"}:
            return RouteResult(reply="支持命令：秘域结算、秘域统计、师徒状态、师徒提醒。")
        return RouteResult(reply="无法识别命令，请发送“帮助”查看支持的命令。")

    async def _handle_identity_binding(self, message: InboundMessage, now: datetime) -> RouteResult:
        if not message.group_openid or not self.identity_repository:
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
        await self.identity_repository.bind(
            group_openid=message.group_openid,
            bot_key="xiaoxiao",
            sender_member_openid=message.sender_openid,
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

    def _handle_realm_result(self, message: InboundMessage, now: datetime) -> RouteResult:
        if not message.group_openid or not (is_captcha_message(message.content) or is_realm_result_message(message.content)):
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
        if is_captcha_message(message.content):
            self.request_manager.mark_captcha(match.request, now)
            return RouteResult(reply="检测到小小修仙验证码，请先完成验证。验证成功后我会继续解析秘域结算。", request_match=match)
        parsed = parse_realm_message(message.content)
        self.request_manager.mark_completed(match.request, partial=parsed.parse_status != "success")
        reply = format_realm_result(parsed)
        return RouteResult(reply=reply, parse_result=parsed, request_match=match)


def format_realm_result(parsed) -> str:
    if parsed.parse_status == "failed":
        return "未识别到有效秘域结算，请确认小小修仙已经返回完整结算。"
    spirit_stone_gain = sum(section.spirit_stone_gain for section in parsed.sections)
    spirit_stone_loss = sum(section.spirit_stone_loss for section in parsed.sections)
    cultivation_gain = sum(section.cultivation_gain for section in parsed.sections)
    cultivation_loss = sum(section.cultivation_loss for section in parsed.sections)
    rewards = [reward for section in parsed.sections for reward in section.rewards]
    reward_text = "、".join(
        f"{reward.name}{f'（{reward.quality}）' if reward.quality else ''}"
        for reward in rewards
    ) or "无"
    lines = [
        "秘域收获",
        f"灵石：+{spirit_stone_gain}/-{spirit_stone_loss}",
        f"修为：+{cultivation_gain}/-{cultivation_loss}",
        f"道具：{reward_text}",
    ]
    return "\n".join(lines)
