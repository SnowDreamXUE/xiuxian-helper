from __future__ import annotations

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.dialects.mysql import insert as mysql_insert

from app.infrastructure.persistence.models import Group, RealmSettlement


class GroupRepository:
    def __init__(self, session_factory) -> None:
        self.session_factory = session_factory

    async def get_xiaoxiao_sender_openid(self, group_openid: str) -> str | None:
        async with self.session_factory() as session:
            statement = (
                select(Group.xiaoxiao_sender_openid)
                .where(Group.platform == "qq")
                .where(Group.group_openid == group_openid)
                .where(Group.enabled.is_(True))
            )
            return await session.scalar(statement)

    async def bind_xiaoxiao(
        self,
        group_openid: str,
        sender_openid: str,
        verified_by_user_openid: str,
        verified_at: datetime,
        source_message_key: str,
    ) -> None:
        statement = mysql_insert(Group).values(
            platform="qq",
            group_openid=group_openid,
            xiaoxiao_sender_openid=sender_openid,
            identity_verified_by_user_openid=verified_by_user_openid,
            identity_verified_at=verified_at.replace(tzinfo=None),
            identity_source_message_key=source_message_key,
        )
        statement = statement.on_duplicate_key_update(
            xiaoxiao_sender_openid=statement.inserted.xiaoxiao_sender_openid,
            identity_verified_by_user_openid=statement.inserted.identity_verified_by_user_openid,
            identity_verified_at=statement.inserted.identity_verified_at,
            identity_source_message_key=statement.inserted.identity_source_message_key,
        )
        async with self.session_factory() as session:
            async with session.begin():
                await session.execute(statement)


class RealmSettlementRepository:
    def __init__(self, session_factory) -> None:
        self.session_factory = session_factory

    async def record(
        self,
        source_message_id: str,
        group_openid: str,
        user_openid: str,
        user_qq_name: str | None,
        received_at: datetime,
        parsed,
    ) -> bool:
        by_phase = {section.phase: section for section in parsed.sections}
        rewards = [
            {
                "category": reward.category,
                "name": reward.name,
                "quality": reward.quality,
                "quantity": reward.quantity,
            }
            for section in parsed.sections
            for reward in section.rewards
        ]
        spirit_stone_gain = sum(section.spirit_stone_gain for section in parsed.sections)
        spirit_stone_loss = sum(section.spirit_stone_loss for section in parsed.sections)
        cultivation_gain = sum(section.cultivation_gain for section in parsed.sections)
        cultivation_loss = sum(section.cultivation_loss for section in parsed.sections)
        statement = mysql_insert(RealmSettlement).values(
            source_message_id=source_message_id,
            group_openid=group_openid,
            user_openid=user_openid,
            user_qq_name=user_qq_name,
            received_at=received_at.replace(tzinfo=None),
            realm_name=parsed.realm_name,
            spirit_stone_gain=spirit_stone_gain,
            spirit_stone_loss=spirit_stone_loss,
            cultivation_gain=cultivation_gain,
            cultivation_loss=cultivation_loss,
            rewards_json=rewards,
            entry_text=by_phase.get("进入").content if by_phase.get("进入") else None,
            segment_1_text=by_phase.get("一").content if by_phase.get("一") else None,
            segment_2_text=by_phase.get("二").content if by_phase.get("二") else None,
            segment_3_text=by_phase.get("三").content if by_phase.get("三") else None,
            leave_text=by_phase.get("离开").content if by_phase.get("离开") else None,
            final_text=parsed.settlement.content if parsed.settlement else None,
        )
        statement = statement.prefix_with("IGNORE")
        async with self.session_factory() as session:
            async with session.begin():
                result = await session.execute(statement)
                return result.rowcount == 1
