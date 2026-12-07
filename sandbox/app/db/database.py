"""
SQLAlchemy async engine, session factory, and base model.
"""
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
import config


# ─── Async Engine (for FastAPI) ───────────────────────────────────────────────
async_engine = create_async_engine(
    config.DATABASE_URL,
    echo=False,
    pool_size=20,
    max_overflow=10,
    pool_pre_ping=True,
)

AsyncSessionLocal = async_sessionmaker(
    bind=async_engine,
    class_=AsyncSession,
    expire_on_commit=False,
)

# ─── Sync Engine (for Alembic migrations and scripts) ────────────────────────
sync_engine = create_engine(config.DATABASE_URL_SYNC, echo=False)
SyncSessionLocal = sessionmaker(bind=sync_engine)


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy ORM models."""
    pass


async def get_db() -> AsyncSession:
    """FastAPI dependency: yields an async DB session."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


async def init_db():
    """Create all tables (legacy + Trinetra vault). Called on application startup."""
    from app.db.models_vault import Base as VaultBase  # noqa: F401 — import triggers model registration
    from sqlalchemy import text
    async with async_engine.begin() as conn:
        # Create legacy tables (User, Target, Scan, etc.)
        await conn.run_sync(Base.metadata.create_all)
        # Create new Trinetra vault tables (Investigation, NewsArticle, SocialPost, etc.)
        await conn.run_sync(VaultBase.metadata.create_all)

        # Self-healing schema migrations for evolving columns
        schema_migrations = [
            "ALTER TABLE social_posts ADD COLUMN IF NOT EXISTS multimodal_context TEXT",
            "ALTER TABLE social_posts ADD COLUMN IF NOT EXISTS visual_analysis JSON",
            "ALTER TABLE social_posts ADD COLUMN IF NOT EXISTS ocr_text TEXT",
            "ALTER TABLE social_posts ADD COLUMN IF NOT EXISTS audio_transcript TEXT",
        ]
        for stmt in schema_migrations:
            await conn.execute(text(stmt))
