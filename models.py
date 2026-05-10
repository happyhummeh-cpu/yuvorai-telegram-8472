"""
Yuvorai — Database Models
Uses SQLAlchemy 2.x async ORM with SQLite (dev) / PostgreSQL (prod).
"""

from __future__ import annotations

import enum
from datetime import datetime, date
from typing import Optional, List

from sqlalchemy import (
    BigInteger, Boolean, DateTime, Enum as SAEnum,
    ForeignKey, Integer, String, Text, Date, JSON,
    UniqueConstraint, func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


# ─────────────────────────────────────────────────────────────────────────────
# Enums
# ─────────────────────────────────────────────────────────────────────────────

class SkillLevel(str, enum.Enum):
    BEGINNER     = "beginner"
    INTERMEDIATE = "intermediate"
    ADVANCED     = "advanced"


class PremiumPlan(str, enum.Enum):
    FREE    = "free"
    STARTER = "starter"
    GROWTH  = "growth"
    ELITE   = "elite"


class OpportunityType(str, enum.Enum):
    INTERNSHIP  = "internship"
    HACKATHON   = "hackathon"
    CONTEST     = "contest"
    SCHOLARSHIP = "scholarship"
    OPEN_SOURCE = "open_source"
    STARTUP     = "startup"
    PLACEMENT   = "placement"
    OTHER       = "other"


class DifficultyLevel(str, enum.Enum):
    BEGINNER     = "beginner"
    INTERMEDIATE = "intermediate"
    ADVANCED     = "advanced"


class AlertType(str, enum.Enum):
    OPPORTUNITY   = "opportunity"
    DEADLINE      = "deadline"
    SYSTEM        = "system"
    MOTIVATIONAL  = "motivational"


# ─────────────────────────────────────────────────────────────────────────────
# Base
# ─────────────────────────────────────────────────────────────────────────────

class Base(DeclarativeBase):
    pass


# ─────────────────────────────────────────────────────────────────────────────
# User
# ─────────────────────────────────────────────────────────────────────────────

class User(Base):
    __tablename__ = "users"

    id: Mapped[int]             = mapped_column(Integer, primary_key=True, autoincrement=True)
    telegram_id: Mapped[int]    = mapped_column(BigInteger, unique=True, nullable=False, index=True)
    username: Mapped[Optional[str]] = mapped_column(String(64))
    name: Mapped[str]           = mapped_column(String(128), nullable=False)
    college: Mapped[str]        = mapped_column(String(256), nullable=False)
    branch: Mapped[str]         = mapped_column(String(128), nullable=False)
    year: Mapped[int]           = mapped_column(Integer, nullable=False)
    interests: Mapped[list]     = mapped_column(JSON, default=list)   # ["AI", "Web Dev", ...]
    goals: Mapped[list]         = mapped_column(JSON, default=list)   # ["Internships", ...]
    skill_level: Mapped[SkillLevel] = mapped_column(
        SAEnum(SkillLevel), default=SkillLevel.BEGINNER
    )
    premium_plan: Mapped[PremiumPlan] = mapped_column(
        SAEnum(PremiumPlan), default=PremiumPlan.FREE
    )
    premium_expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    is_admin: Mapped[bool]      = mapped_column(Boolean, default=False)
    is_active: Mapped[bool]     = mapped_column(Boolean, default=True)
    alerts_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    referral_code: Mapped[str]  = mapped_column(String(16), unique=True)
    referred_by: Mapped[Optional[int]] = mapped_column(
        BigInteger, ForeignKey("users.telegram_id"), nullable=True
    )
    daily_ai_messages: Mapped[int] = mapped_column(Integer, default=0)
    ai_messages_reset_date: Mapped[Optional[date]] = mapped_column(Date)
    onboarding_complete: Mapped[bool] = mapped_column(Boolean, default=False)
    ai_chat_active: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    # relationships
    pod_memberships: Mapped[List["PodMembership"]]  = relationship(back_populates="user")
    applications: Mapped[List["Application"]]       = relationship(back_populates="user")
    alerts_sent: Mapped[List["AlertLog"]]           = relationship(back_populates="user")
    referrals: Mapped[List["Referral"]]             = relationship(
        "Referral", foreign_keys="[Referral.referrer_id]", back_populates="referrer"
    )

    def __repr__(self) -> str:
        return f"<User telegram_id={self.telegram_id} name={self.name}>"


# ─────────────────────────────────────────────────────────────────────────────
# Opportunity
# ─────────────────────────────────────────────────────────────────────────────

class Opportunity(Base):
    __tablename__ = "opportunities"

    id: Mapped[int]             = mapped_column(Integer, primary_key=True, autoincrement=True)
    title: Mapped[str]          = mapped_column(String(256), nullable=False)
    summary: Mapped[str]        = mapped_column(Text, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    type: Mapped[OpportunityType] = mapped_column(SAEnum(OpportunityType), index=True)
    difficulty: Mapped[DifficultyLevel] = mapped_column(
        SAEnum(DifficultyLevel), default=DifficultyLevel.BEGINNER
    )
    is_beginner_friendly: Mapped[bool] = mapped_column(Boolean, default=False)
    is_low_competition: Mapped[bool]   = mapped_column(Boolean, default=False)
    is_verified: Mapped[bool]          = mapped_column(Boolean, default=False)
    is_active: Mapped[bool]            = mapped_column(Boolean, default=True)
    eligibility: Mapped[Optional[str]] = mapped_column(Text)
    tags: Mapped[list]          = mapped_column(JSON, default=list)   # ["AI", "Python", ...]
    target_branches: Mapped[list] = mapped_column(JSON, default=list) # [] = all branches
    target_years: Mapped[list]  = mapped_column(JSON, default=list)   # [] = all years
    min_skill_level: Mapped[SkillLevel] = mapped_column(
        SAEnum(SkillLevel), default=SkillLevel.BEGINNER
    )
    apply_link: Mapped[str]     = mapped_column(String(1024), nullable=False)
    source: Mapped[Optional[str]] = mapped_column(String(256))
    deadline: Mapped[Optional[date]] = mapped_column(Date, index=True)
    ai_relevance_score: Mapped[float] = mapped_column(Integer, default=0)
    view_count: Mapped[int]     = mapped_column(Integer, default=0)
    apply_count: Mapped[int]    = mapped_column(Integer, default=0)
    added_by: Mapped[Optional[int]] = mapped_column(BigInteger)  # admin telegram_id
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    # relationships
    applications: Mapped[List["Application"]] = relationship(back_populates="opportunity")

    def __repr__(self) -> str:
        return f"<Opportunity id={self.id} title={self.title[:40]}>"


# ─────────────────────────────────────────────────────────────────────────────
# Application (user → opportunity click/apply tracking)
# ─────────────────────────────────────────────────────────────────────────────

class Application(Base):
    __tablename__ = "applications"
    __table_args__ = (UniqueConstraint("user_id", "opportunity_id"),)

    id: Mapped[int]             = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int]        = mapped_column(ForeignKey("users.id"), index=True)
    opportunity_id: Mapped[int] = mapped_column(ForeignKey("opportunities.id"), index=True)
    clicked_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    user: Mapped["User"]               = relationship(back_populates="applications")
    opportunity: Mapped["Opportunity"] = relationship(back_populates="applications")


# ─────────────────────────────────────────────────────────────────────────────
# Peer Pods
# ─────────────────────────────────────────────────────────────────────────────

class Pod(Base):
    __tablename__ = "pods"

    id: Mapped[int]         = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str]       = mapped_column(String(128), unique=True, nullable=False)
    description: Mapped[str] = mapped_column(Text)
    emoji: Mapped[str]      = mapped_column(String(8), default="🚀")
    tags: Mapped[list]      = mapped_column(JSON, default=list)
    telegram_invite_link: Mapped[Optional[str]] = mapped_column(String(256))
    member_count: Mapped[int] = mapped_column(Integer, default=0)
    min_plan: Mapped[PremiumPlan] = mapped_column(
        SAEnum(PremiumPlan), default=PremiumPlan.FREE
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    memberships: Mapped[List["PodMembership"]] = relationship(back_populates="pod")


class PodMembership(Base):
    __tablename__ = "pod_memberships"
    __table_args__ = (UniqueConstraint("user_id", "pod_id"),)

    id: Mapped[int]     = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    pod_id: Mapped[int] = mapped_column(ForeignKey("pods.id"), index=True)
    joined_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    user: Mapped["User"] = relationship(back_populates="pod_memberships")
    pod: Mapped["Pod"]   = relationship(back_populates="memberships")


# ─────────────────────────────────────────────────────────────────────────────
# Referral
# ─────────────────────────────────────────────────────────────────────────────

class Referral(Base):
    __tablename__ = "referrals"

    id: Mapped[int]           = mapped_column(Integer, primary_key=True, autoincrement=True)
    referrer_id: Mapped[int]  = mapped_column(
        ForeignKey("users.id"), index=True
    )
    referee_telegram_id: Mapped[int] = mapped_column(BigInteger, unique=True)
    reward_granted: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    referrer: Mapped["User"] = relationship(
        "User", foreign_keys=[referrer_id], back_populates="referrals"
    )


# ─────────────────────────────────────────────────────────────────────────────
# Alert Log  (prevent duplicate alerts)
# ─────────────────────────────────────────────────────────────────────────────

class AlertLog(Base):
    __tablename__ = "alert_logs"

    id: Mapped[int]         = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int]    = mapped_column(ForeignKey("users.id"), index=True)
    alert_type: Mapped[AlertType] = mapped_column(SAEnum(AlertType))
    reference_id: Mapped[Optional[int]] = mapped_column(Integer)  # opportunity id etc.
    sent_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    user: Mapped["User"] = relationship(back_populates="alerts_sent")


# ─────────────────────────────────────────────────────────────────────────────
# Analytics Event
# ─────────────────────────────────────────────────────────────────────────────

class AnalyticsEvent(Base):
    __tablename__ = "analytics_events"

    id: Mapped[int]           = mapped_column(Integer, primary_key=True, autoincrement=True)
    telegram_id: Mapped[int]  = mapped_column(BigInteger, index=True)
    event_name: Mapped[str]   = mapped_column(String(64), index=True)
    event_data: Mapped[Optional[dict]] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), index=True)
