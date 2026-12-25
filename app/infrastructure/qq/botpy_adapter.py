from __future__ import annotations

from app.infrastructure.qq.interfaces import InboundMessage, MessageSender


class BotpyAdapter(MessageSender):
    """botpy 适配器接口。

    这里不把 botpy 的事件类型传入业务层。接入 QQ 平台事件时，先转换为
    InboundMessage，再调用 MessageRouter。具体 botpy 事件回调按当前平台
    控制台的事件订阅结果实现。
    """

    async def send_passive_reply(self, message: InboundMessage, content: str) -> None:
        raise NotImplementedError("请在 QQ 事件订阅确认后实现 botpy 被动回复")

    async def send_group_message(self, group_openid: str, content: str) -> None:
        raise NotImplementedError("请在 QQ 主动群消息接口确认后实现 botpy 群消息发送")
