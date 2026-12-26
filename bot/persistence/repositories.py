from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.mysql import insert as mysql_insert

from bot.models.realm import BossBattle, BossDefeatSummary
from bot.parsers.boss import boss_cultivation_gain
from bot.persistence.models import Group, RealmBossDefeat, RealmSettlement


def _database_time(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value
    return value.astimezone(timezone.utc).replace(tzinfo=None)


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
        request_started_at: datetime | None = None,
        request_timeout: timedelta = timedelta(minutes=10),
    ) -> BossDefeatSummary | None:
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
            received_at=_database_time(received_at),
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
                if result.rowcount != 1:
                    return None

                settlement_id = result.lastrowid
                window_start = _database_time((request_started_at or received_at) - request_timeout)
                settlement_time = _database_time(received_at)
                pending_battles = (
                    await session.scalars(
                        select(RealmBossDefeat)
                        .where(RealmBossDefeat.group_openid == group_openid)
                        .where(RealmBossDefeat.settlement_id.is_(None))
                        .where(RealmBossDefeat.defeated_at >= window_start)
                        .where(RealmBossDefeat.defeated_at <= settlement_time)
                        .order_by(RealmBossDefeat.defeated_at.desc())
                    )
                ).all()
                matches = []
                for battle in pending_battles:
                    reward = boss_cultivation_gain(parsed, battle.boss_name)
                    if reward is not None:
                        boss_name, cultivation_gain = reward
                        matches.append((battle, boss_name, cultivation_gain))
                if len(matches) != 1:
                    return None

                battle, boss_name, cultivation_gain = matches[0]
                exploration_sequence = await session.scalar(
                    select(func.count())
                    .select_from(RealmSettlement)
                    .where(RealmSettlement.group_openid == group_openid)
                    .where(RealmSettlement.user_openid == user_openid)
                    .where(RealmSettlement.id <= settlement_id)
                )
                previous_defeats = (
                    await session.scalars(
                        select(RealmBossDefeat)
                        .where(RealmBossDefeat.group_openid == group_openid)
                        .where(RealmBossDefeat.user_openid == user_openid)
                        .where(RealmBossDefeat.settlement_id.is_not(None))
                        .order_by(RealmBossDefeat.exploration_sequence)
                    )
                ).all()
                interval = (
                    exploration_sequence - previous_defeats[-1].exploration_sequence
                    if previous_defeats
                    else None
                )
                intervals = [
                    defeat.interval_since_previous
                    for defeat in previous_defeats
                    if defeat.interval_since_previous is not None
                ]
                if interval is not None:
                    intervals.append(interval)
                average_interval = (
                    Decimal(sum(intervals)) / Decimal(len(intervals))
                    if len(previous_defeats) >= 2 and intervals
                    else None
                )

                battle.settlement_id = settlement_id
                battle.user_openid = user_openid
                battle.user_qq_name = user_qq_name
                battle.boss_name = boss_name
                battle.cultivation_gain = cultivation_gain
                battle.exploration_sequence = exploration_sequence
                battle.interval_since_previous = interval
                battle.average_interval = average_interval
                return BossDefeatSummary(
                    boss_name=battle.boss_name,
                    cultivation_gain=cultivation_gain,
                    defeated_at=battle.defeated_at.replace(tzinfo=timezone.utc),
                    interval_since_previous=interval,
                    average_interval=average_interval,
                )

    async def record_boss_battle(
        self,
        source_message_id: str,
        group_openid: str,
        battle: BossBattle,
        defeated_at: datetime,
        pending_timeout: timedelta,
    ) -> None:
        statement = mysql_insert(RealmBossDefeat).values(
            source_message_id=source_message_id,
            group_openid=group_openid,
            boss_name=battle.boss_name,
            defeated_at=_database_time(defeated_at),
        )
        statement = statement.prefix_with("IGNORE")
        async with self.session_factory() as session:
            async with session.begin():
                await session.execute(
                    delete(RealmBossDefeat)
                    .where(RealmBossDefeat.settlement_id.is_(None))
                    .where(RealmBossDefeat.defeated_at < _database_time(defeated_at - pending_timeout))
                )
                await session.execute(statement)
