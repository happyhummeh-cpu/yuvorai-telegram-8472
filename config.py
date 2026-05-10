"""
Yuvorai — Configuration
All settings are read from environment variables (or .env via python-dotenv).
"""

from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    # ── Telegram ──────────────────────────────────────────────────────────
    TELEGRAM_BOT_TOKEN: str
    ADMIN_TELEGRAM_IDS: list[int] = []   # e.g. [123456789, 987654321]

    # ── Database ──────────────────────────────────────────────────────────
    DATABASE_URL: str = "sqlite+aiosqlite:///./yuvorai.db"
    # For PostgreSQL: postgresql+asyncpg://user:pass@host/db

    # ── OpenAI ────────────────────────────────────────────────────────────
    OPENAI_API_KEY: str
    OPENAI_MODEL: str = "gpt-4o-mini"

    # ── App ───────────────────────────────────────────────────────────────
    APP_ENV: str = "development"
    DAILY_ALERT_HOUR: int = 9      # 09:00 IST
    DAILY_ALERT_MINUTE: int = 0
    MAX_FREE_OPPORTUNITIES: int = 3
    MAX_FREE_AI_MESSAGES: int = 5  # per day

    # ── Premium pricing (INR) ─────────────────────────────────────────────
    PRICE_STARTER: int = 5
    PRICE_GROWTH: int = 10
    PRICE_ELITE: int = 49

    # ── Referral ──────────────────────────────────────────────────────────
    REFERRAL_REWARD_DAYS: int = 7   # free premium days per successful referral

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
