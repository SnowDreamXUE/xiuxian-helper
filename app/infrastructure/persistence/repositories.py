from __future__ import annotations

from datetime import datetime

from sqlalchemy import select, update
from sqlalchemy.dialects.mysql import insert as mysql_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.models import PendingRealmRequest as PendingRealmRequestValue
from app.infrastructure.persistence.models import BotIdentityBinding, PendingRealmRequest, ProcessedEvent


ACTIVE_REQUEST_STATUSES = ("waiting_result", "captcha_detected", "waiting_after_captcha")


class PendingRealmRequestRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_active(self, group_openid: str, user_openid: str) -> PendingRealmRequest | None:
        statement = (
            select(PendingRealmRequest)
            .where(PendingRealmRequest.group_openid == group_openid)
            .where(PendingRealmRequest.user_openid == user_openid)
            .where(PendingRealmRequest.status.in_(ACTIVE_REQUEST_STATUSES))
            .order_by(PendingRealmRequest.id.desc())
            .limit(1)
        )
        return await self.session.scalar(statement)

    async def create(
        self,
        group_openid: str,
        user_openid: str,
        request_message_key: str,
        requested_at: datetime,
        expires_at: datetime,
    ) -> PendingRealmRequest:
        existing = await self.get_active(group_openid, user_openid)
        if existing:
            return existing
        request = PendingRealmRequest(
            group_openid=group_openid,
            user_openid=user_openid,
            request_message_key=request_message_key,
            status="waiting_result",
            requested_at=requested_at,
            expires_at=expires_at,
        )
        self.session.add(request)
        await self.session.flush()
        return request

    async def mark_captcha(self, request_id: int, detected_at: datetime, expires_at: datetime) -> None:
        await self.session.execute(
            update(PendingRealmRequest)
            .where(PendingRealmRequest.id == request_id)
            .values(status="captcha_detected", captcha_detected_at=detected_at, expires_at=expires_at)
        )

    async def mark_completed(
        self,
        request_id: int,
        completed_at: datetime,
        status: str = "completed",
        failure_reason: str | None = None,
    ) -> None:
        await self.session.execute(
            update(PendingRealmRequest)
            .where(PendingRealmRequest.id == request_id)
            .values(status=status, completed_at=completed_at, failure_reason=failure_reason)
        )


class ProcessedEventRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def claim(self, platform: str, event_key: str, event_type: str, received_at: datetime) -> bool:
        existing = await self.session.scalar(
            select(ProcessedEvent.id)
            .where(ProcessedEvent.platform == platform)
            .where(ProcessedEvent.event_key == event_key)
        )
        if existing is not None:
            return False
        self.session.add(
            ProcessedEvent(
                platform=platform,
                event_key=event_key,
                event_type=event_type,
                received_at=received_at,
                result_status="claimed",
            )
        )
        await self.session.flush()
        return True


class BotIdentityBindingRepository:
    def __init__(self, session_factory) -> None:
        self.session_factory = session_factory

    async def get_sender_member_openid(self, group_openid: str, bot_key: str) -> str | None:
        async with self.session_factory() as session:
            statement = (
                select(BotIdentityBinding.sender_member_openid)
                .where(BotIdentityBinding.platform == "qq")
                .where(BotIdentityBinding.bot_key == bot_key)
                .where(BotIdentityBinding.group_openid == group_openid)
            )
            return await session.scalar(statement)

    async def bind(
        self,
        group_openid: str,
        bot_key: str,
        sender_member_openid: str,
        verified_by_user_openid: str,
        verified_at: datetime,
        source_message_key: str,
    ) -> None:
        statement = mysql_insert(BotIdentityBinding).values(
            platform="qq",
            bot_key=bot_key,
            group_openid=group_openid,
            sender_member_openid=sender_member_openid,
            verified_by_user_openid=verified_by_user_openid,
            verified_at=verified_at.replace(tzinfo=None),
            source_message_key=source_message_key,
        )
        statement = statement.on_duplicate_key_update(
            sender_member_openid=statement.inserted.sender_member_openid,
            verified_by_user_openid=statement.inserted.verified_by_user_openid,
            verified_at=statement.inserted.verified_at,
            source_message_key=statement.inserted.source_message_key,
        )
        async with self.session_factory() as session:
            async with session.begin():
                await session.execute(statement)
