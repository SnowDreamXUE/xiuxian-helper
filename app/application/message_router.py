from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from app.application.realm_request_service import MatchResult, RealmRequestManager
from app.infrastructure.qq.interfaces import InboundMessage
from app.parsers.captcha import is_captcha_message, is_realm_result_message
from app.parsers.realm import parse_realm_message


@dataclass(slots=True)
class RouteResult:
    reply: str | None = None
    parse_result: object | None = None
    request_match: MatchResult | None = None


class MessageRouter:
    def __init__(self, request_manager: RealmRequestManager, xiaoxiao_members_by_group: dict[str, str]) -> None:
        self.request_manager = request_manager
        self.xiaoxiao_members_by_group = xiaoxiao_members_by_group

    async def handle(self, message: InboundMessage, now: datetime) -> RouteResult:
        expected_xiaoxiao_member = self.xiaoxiao_members_by_group.get(message.group_openid or "")
        if (
            expected_xiaoxiao_member == message.sender_openid
            and (is_captcha_message(message.content) or is_realm_result_message(message.content))
        ):
            return self._handle_realm_result(message, now)
        if not message.is_at_assistant:
            return RouteResult()
        command = " ".join(message.content.replace("\u3000", " ").split()).strip()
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
    lines = [f"秘域解析：{parsed.realm_name or '未知秘域'}", f"解析状态：{parsed.parse_status}"]
    for section in parsed.sections:
        lines.append(
            f"[{section.phase}] 灵石 +{section.spirit_stone_gain}/-{section.spirit_stone_loss}，"
            f"修为 +{section.cultivation_gain}/-{section.cultivation_loss}"
        )
        for reward in section.rewards:
            quality = f"（{reward.quality}）" if reward.quality else ""
            lines.append(f"  收获：{reward.name}{quality}")
    return "\n".join(lines)
