"""
Yuvorai — Global Error Handler
Catches all unhandled exceptions in the Telegram bot.
Logs them and sends a friendly message to the user.
"""

from __future__ import annotations

import html
import logging
import traceback

from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import ContextTypes

from config import settings

logger = logging.getLogger(__name__)


async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Log the error and send a friendly message to the user."""

    # Log full traceback
    logger.error("Exception while handling an update:", exc_info=context.error)
    tb = "".join(traceback.format_exception(None, context.error, context.error.__traceback__))

    # Notify admins
    error_msg = (
        f"⚠️ *Bot Error Detected*\n\n"
        f"```\n{html.escape(tb[-1500:])}\n```"
    )
    for admin_id in settings.ADMIN_TELEGRAM_IDS:
        try:
            await context.bot.send_message(
                chat_id=admin_id,
                text=error_msg,
                parse_mode=ParseMode.MARKDOWN,
            )
        except Exception:
            pass  # Don't let error reporting cause more errors

    # Send friendly message to user (if we have a valid update)
    if isinstance(update, Update) and update.effective_message:
        try:
            await update.effective_message.reply_text(
                "⚠️ Something went wrong on my end.\n\n"
                "Please try again in a moment. If the issue persists, "
                "contact @YuvoraiSupport 🙏"
            )
        except Exception:
            pass
