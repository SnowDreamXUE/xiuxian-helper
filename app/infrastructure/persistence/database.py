from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker, create_async_engine
from app.config import DatabaseConfig
from app.infrastructure.persistence.models import Base


def create_engine(config: DatabaseConfig) -> AsyncEngine:
    return create_async_engine(
        config.async_url,
        pool_pre_ping=True,
        pool_size=config.pool_size,
        max_overflow=config.max_overflow,
        connect_args={"connect_timeout": 5},
    )


def create_session_factory(engine: AsyncEngine):
    return async_sessionmaker(engine, expire_on_commit=False)


async def create_schema(engine: AsyncEngine) -> None:
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
