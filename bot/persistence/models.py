from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import BigInteger, DateTime, ForeignKey, JSON, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Group(Base):
    __tablename__ = "groups"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    platform: Mapped[str] = mapped_column(String(32), nullable=False, default="qq")
    group_openid: Mapped[str] = mapped_column(String(128), nullable=False)
    group_name: Mapped[str | None] = mapped_column(String(128))
    enabled: Mapped[bool] = mapped_column(default=True)
    xiaoxiao_sender_openid: Mapped[str | None] = mapped_column(String(128))
    identity_verified_by_user_openid: Mapped[str | None] = mapped_column(String(128))
    identity_verified_at: Mapped[datetime | None] = mapped_column(DateTime)
    identity_source_message_key: Mapped[str | None] = mapped_column(String(255))

    __table_args__ = (
        UniqueConstraint("platform", "group_openid", name="uq_group_platform_openid"),
    )


class RealmSettlement(Base):
    __tablename__ = "realm_settlements"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    source_message_id: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    group_openid: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    user_openid: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    user_qq_name: Mapped[str | None] = mapped_column(String(128))
    received_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    realm_name: Mapped[str | None] = mapped_column(String(128))
    spirit_stone_gain: Mapped[int] = mapped_column(BigInteger, default=0)
    spirit_stone_loss: Mapped[int] = mapped_column(BigInteger, default=0)
    cultivation_gain: Mapped[int] = mapped_column(BigInteger, default=0)
    cultivation_loss: Mapped[int] = mapped_column(BigInteger, default=0)
    rewards_json: Mapped[list[dict[str, Any]] | None] = mapped_column(JSON)
    entry_text: Mapped[str | None] = mapped_column(Text)
    segment_1_text: Mapped[str | None] = mapped_column(Text)
    segment_2_text: Mapped[str | None] = mapped_column(Text)
    segment_3_text: Mapped[str | None] = mapped_column(Text)
    leave_text: Mapped[str | None] = mapped_column(Text)
    final_text: Mapped[str | None] = mapped_column(Text)


class RealmBossDefeat(Base):
    __tablename__ = "realm_boss_defeats"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    settlement_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("realm_settlements.id", ondelete="CASCADE"),
        index=True,
    )
    source_message_id: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    group_openid: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    user_openid: Mapped[str | None] = mapped_column(String(128), index=True)
    user_qq_name: Mapped[str | None] = mapped_column(String(128))
    boss_name: Mapped[str] = mapped_column(String(255), nullable=False)
    cultivation_gain: Mapped[int | None] = mapped_column(BigInteger)
    defeated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
    exploration_sequence: Mapped[int | None] = mapped_column(BigInteger)
    interval_since_previous: Mapped[int | None] = mapped_column(BigInteger)
    average_interval: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
