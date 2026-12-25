from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import BigInteger, DateTime, Integer, JSON, String, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    platform: Mapped[str] = mapped_column(String(32), nullable=False)
    user_openid: Mapped[str] = mapped_column(String(128), nullable=False)
    character_name: Mapped[str | None] = mapped_column(String(128))
    enabled: Mapped[bool] = mapped_column(default=True)
    first_seen_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    __table_args__ = (UniqueConstraint("platform", "user_openid", name="uq_user_platform_openid"),)


class Group(Base):
    __tablename__ = "groups"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    platform: Mapped[str] = mapped_column(String(32), nullable=False)
    group_openid: Mapped[str] = mapped_column(String(128), nullable=False)
    group_name: Mapped[str | None] = mapped_column(String(128))
    enabled: Mapped[bool] = mapped_column(default=True)
    allow_proactive_reminder: Mapped[bool] = mapped_column(default=True)
    __table_args__ = (UniqueConstraint("platform", "group_openid", name="uq_group_platform_openid"),)


class BotIdentityBinding(Base):
    __tablename__ = "bot_identity_bindings"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    platform: Mapped[str] = mapped_column(String(32), nullable=False, default="qq")
    bot_key: Mapped[str] = mapped_column(String(64), nullable=False)
    group_openid: Mapped[str] = mapped_column(String(128), nullable=False)
    sender_member_openid: Mapped[str] = mapped_column(String(128), nullable=False)
    verified_by_user_openid: Mapped[str] = mapped_column(String(128), nullable=False)
    verified_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    source_message_key: Mapped[str] = mapped_column(String(255), nullable=False)
    __table_args__ = (
        UniqueConstraint("platform", "bot_key", "group_openid", name="uq_bot_identity_group"),
    )


class ProcessedEvent(Base):
    __tablename__ = "processed_events"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    platform: Mapped[str] = mapped_column(String(32), nullable=False)
    event_key: Mapped[str] = mapped_column(String(255), nullable=False)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    received_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime)
    result_status: Mapped[str] = mapped_column(String(32), nullable=False)
    __table_args__ = (UniqueConstraint("platform", "event_key", name="uq_processed_event"),)


class RealmRun(Base):
    __tablename__ = "realm_runs"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_openid: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    group_openid: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    realm_name: Mapped[str | None] = mapped_column(String(128))
    route_text: Mapped[str | None] = mapped_column(Text)
    started_at: Mapped[datetime | None] = mapped_column(DateTime)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime)
    status: Mapped[str] = mapped_column(String(32), nullable=False)


class RealmSettlement(Base):
    __tablename__ = "realm_settlements"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    source_message_id: Mapped[str] = mapped_column(String(255), nullable=False)
    realm_run_id: Mapped[int] = mapped_column(BigInteger, nullable=False, index=True)
    user_openid: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    group_openid: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    realm_name: Mapped[str | None] = mapped_column(String(128))
    spirit_stone_gain: Mapped[int] = mapped_column(BigInteger, default=0)
    spirit_stone_loss: Mapped[int] = mapped_column(BigInteger, default=0)
    cultivation_gain: Mapped[int] = mapped_column(BigInteger, default=0)
    cultivation_loss: Mapped[int] = mapped_column(BigInteger, default=0)
    achievements_json: Mapped[list[Any] | None] = mapped_column(JSON)
    parse_status: Mapped[str] = mapped_column(String(32), nullable=False)
    parser_version: Mapped[str] = mapped_column(String(32), default="1")
    __table_args__ = (UniqueConstraint("source_message_id", name="uq_realm_settlement_source"),)


class RealmEvent(Base):
    __tablename__ = "realm_events"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    realm_run_id: Mapped[int] = mapped_column(BigInteger, nullable=False, index=True)
    event_index: Mapped[int | None] = mapped_column(Integer)
    phase: Mapped[str] = mapped_column(String(32), nullable=False)
    source_message_key: Mapped[str] = mapped_column(String(255), nullable=False)
    spirit_stone_gain: Mapped[int] = mapped_column(BigInteger, default=0)
    spirit_stone_loss: Mapped[int] = mapped_column(BigInteger, default=0)
    cultivation_gain: Mapped[int] = mapped_column(BigInteger, default=0)
    cultivation_loss: Mapped[int] = mapped_column(BigInteger, default=0)
    hp_loss_percent: Mapped[Decimal | None] = mapped_column(String(32))
    mp_loss_percent: Mapped[Decimal | None] = mapped_column(String(32))
    extracted_items_json: Mapped[list[Any] | None] = mapped_column(JSON)
    parse_status: Mapped[str] = mapped_column(String(32), nullable=False)


class RealmReward(Base):
    __tablename__ = "realm_rewards"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    realm_run_id: Mapped[int] = mapped_column(BigInteger, nullable=False, index=True)
    settlement_id: Mapped[int | None] = mapped_column(BigInteger)
    event_id: Mapped[int | None] = mapped_column(BigInteger)
    user_openid: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    reward_category: Mapped[str] = mapped_column(String(32), nullable=False)
    reward_name: Mapped[str] = mapped_column(String(128), nullable=False)
    quality: Mapped[str | None] = mapped_column(String(128))
    quantity: Mapped[int] = mapped_column(Integer, default=1)
    durability_change: Mapped[int | None] = mapped_column(Integer)
    source_kind: Mapped[str] = mapped_column(String(32), nullable=False)


class PendingRealmRequest(Base):
    __tablename__ = "pending_realm_requests"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_openid: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    group_openid: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    request_message_key: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    status: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    requested_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    captcha_detected_at: Mapped[datetime | None] = mapped_column(DateTime)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime)
    matched_source_message_key: Mapped[str | None] = mapped_column(String(255))
    match_confidence: Mapped[str | None] = mapped_column(String(64))
    failure_reason: Mapped[str | None] = mapped_column(Text)


class ApprenticeshipSnapshot(Base):
    __tablename__ = "apprenticeship_snapshots"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_openid: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    group_openid: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    character_name: Mapped[str | None] = mapped_column(String(128))
    master_name: Mapped[str | None] = mapped_column(String(128))
    master_status: Mapped[str | None] = mapped_column(String(64))
    qi_luck: Mapped[int | None] = mapped_column(Integer)
    sect_luck: Mapped[int | None] = mapped_column(Integer)
    apprentice_count: Mapped[int | None] = mapped_column(Integer)
    apprentice_limit: Mapped[int | None] = mapped_column(Integer)
    pending_reward: Mapped[str | None] = mapped_column(String(64))
    claimed_reward: Mapped[str | None] = mapped_column(String(64))
    reward_cap: Mapped[str | None] = mapped_column(String(64))
    master_reward_cooldown_seconds: Mapped[int | None] = mapped_column(Integer)
    snapshot_time: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    source_message_key: Mapped[str] = mapped_column(String(255), nullable=False)
    parser_version: Mapped[str] = mapped_column(String(32), default="1")


class Apprentice(Base):
    __tablename__ = "apprentices"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    snapshot_id: Mapped[int] = mapped_column(BigInteger, nullable=False, index=True)
    owner_user_openid: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    apprentice_name: Mapped[str] = mapped_column(String(128), nullable=False)
    transfer_status: Mapped[str] = mapped_column(String(32), nullable=False)
    intimacy: Mapped[int | None] = mapped_column(Integer)
    activity_text: Mapped[str | None] = mapped_column(String(64))
    can_transfer_at: Mapped[datetime | None] = mapped_column(DateTime)


class Reminder(Base):
    __tablename__ = "reminders"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    owner_user_openid: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    group_openid: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    apprentice_id: Mapped[int | None] = mapped_column(BigInteger)
    apprentice_name: Mapped[str] = mapped_column(String(128), nullable=False)
    can_transfer_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    remind_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    delivery_policy: Mapped[str] = mapped_column(String(64), nullable=False, default="proactive_group_message")
    last_attempt_at: Mapped[datetime | None] = mapped_column(DateTime)
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime)
    failure_reason: Mapped[str | None] = mapped_column(Text)
    source_snapshot_id: Mapped[int | None] = mapped_column(BigInteger)
    attempt_count: Mapped[int] = mapped_column(Integer, default=0)
