"""
Yuvorai — Database Connection
Provides async SQLAlchemy engine + session factory.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from config import settings
from database.models import Base

# ── Engine ────────────────────────────────────────────────────────────────────

engine = create_async_engine(
    settings.DATABASE_URL,
    echo=settings.APP_ENV == "development",
    pool_pre_ping=True,
)

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False,
)


# ── Init ──────────────────────────────────────────────────────────────────────

async def init_db() -> None:
    """Create all tables (if they don't exist) and seed default pods."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    await _seed_default_pods()


async def _seed_default_pods() -> None:
    """Create default Peer Pods on first run."""
    from database.models import Pod, PremiumPlan

    default_pods = [
        {"name": "AI Beginners 🤖",         "emoji": "🤖", "description": "Learn AI/ML together — zero to hero.", "tags": ["AI", "ML"]},
        {"name": "Placement Prep 🎯",        "emoji": "🎯", "description": "Crack campus placements together.", "tags": ["Placement", "DSA"]},
        {"name": "DSA Grind ⚡",             "emoji": "⚡", "description": "Daily LeetCode & problem-solving.", "tags": ["DSA", "Competitive"], "min_plan": PremiumPlan.GROWTH},
        {"name": "Startup Builders 🏗️",     "emoji": "🏗️", "description": "Build your first startup — find co-founders.", "tags": ["Startup", "Entrepreneurship"], "min_plan": PremiumPlan.GROWTH},
        {"name": "Hackathon Squad 🏆",       "emoji": "🏆", "description": "Form teams & win hackathons.", "tags": ["Hackathon", "Team"]},
        {"name": "Web Dev Hub 🌐",           "emoji": "🌐", "description": "HTML to full-stack — build together.", "tags": ["Web Dev", "Frontend", "Backend"]},
        {"name": "Open Source Crew 🌍",      "emoji": "🌍", "description": "GSoC, Outreachy, and beyond.", "tags": ["Open Source", "GSoC"], "min_plan": PremiumPlan.GROWTH},
        {"name": "Elite Career Circle 💎",   "emoji": "💎", "description": "Exclusive mentorship & accountability.", "tags": ["Elite", "Mentorship"], "min_plan": PremiumPlan.ELITE},
    ]

    async with AsyncSessionLocal() as session:
        from sqlalchemy import select
        for pod_data in default_pods:
            result = await session.execute(
                select(Pod).where(Pod.name == pod_data["name"])
            )
            if not result.scalar_one_or_none():
                pod = Pod(
                    name=pod_data["name"],
                    emoji=pod_data["emoji"],
                    description=pod_data["description"],
                    tags=pod_data.get("tags", []),
                    min_plan=pod_data.get("min_plan", PremiumPlan.FREE),
                )
                session.add(pod)
        await session.commit()


# ── Session context manager ───────────────────────────────────────────────────

@asynccontextmanager
async def get_session() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
