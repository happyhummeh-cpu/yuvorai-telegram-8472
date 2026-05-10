"""
Yuvorai — Analytics Service
Lightweight event tracker stored in PostgreSQL/SQLite.
"""

from __future__ import annotations

import logging
from typing import Optional

from database.db import get_session
from database.models import AnalyticsEvent

logger = logging.getLogger(__name__)


async def track_event(
    telegram_id: int,
    event_name: str,
    event_data: Optional[dict] = None,
) -> None:
    """
    Fire-and-forget event tracking. Never raises — analytics must never
    break the main user flow.
    """
    try:
        async with get_session() as session:
            session.add(AnalyticsEvent(
                telegram_id = telegram_id,
                event_name  = event_name,
                event_data  = event_data or {},
            ))
    except Exception as e:
        logger.warning(f"Analytics track_event failed silently: {e}")
