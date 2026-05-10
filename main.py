"""
Yuvorai — AI-Powered Career Operating System
Telegram Bot Entry Point
BUG FIXED: smart_message_router now properly prioritizes admin over AI chat
"""

import asyncio
import logging

from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    filters,
)

from config import settings
from database.db import init_db
from handlers.onboarding import onboarding_conv_handler
from handlers.opportunities import cmd_opportunities, handle_opportunity_callback
from handlers.career_assistant import cmd_ask, cmd_end_chat, handle_ai_message
from handlers.networking import cmd_networking, handle_networking_callback
from handlers.pods import cmd_pods, handle_pods_callback
from handlers.referral import cmd_referral, handle_referral_callback
from handlers.premium import cmd_premium, handle_premium_callback
from handlers.admin import cmd_admin, handle_admin_callback, handle_admin_message
from handlers.profile import cmd_profile, cmd_edit_profile
from handlers.help import cmd_help, handle_help_callback, set_bot_commands
from handlers.error_handler import error_handler
from services.alert_service import schedule_daily_alerts

logging.basicConfig(
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)


async def post_init(app: Application) -> None:
    await init_db()
    logger.info("✅ Database initialized.")
    await set_bot_commands(app)
    logger.info("✅ Bot commands registered in Telegram menu.")
    asyncio.create_task(schedule_daily_alerts(app.bot))
    logger.info("✅ Daily alert scheduler started.")


async def smart_message_router(update, ctx):
    """
    BUG FIX: Routes free text properly.
    Admin state has priority — if admin is in a flow, don't fire AI chat.
    AI chat fires only if user has an active session AND admin has no pending state.
    """
    from handlers.admin import handle_admin_message, _admin_state
    from handlers.career_assistant import handle_ai_message

    tg_id = update.effective_user.id

    # If admin has an active input state, handle it and stop
    if tg_id in _admin_state:
        await handle_admin_message(update, ctx)
        return

    # Otherwise try AI chat
    await handle_ai_message(update, ctx)


def build_app() -> Application:
    app = (
        Application.builder()
        .token(settings.TELEGRAM_BOT_TOKEN)
        .post_init(post_init)
        .build()
    )

    # ── Onboarding (must be first — it's a ConversationHandler) ─────────
    app.add_handler(onboarding_conv_handler())

    # ── Commands ─────────────────────────────────────────────────────────
    app.add_handler(CommandHandler("opportunities", cmd_opportunities))
    app.add_handler(CommandHandler("pods",          cmd_pods))
    app.add_handler(CommandHandler("networking",    cmd_networking))
    app.add_handler(CommandHandler("referral",      cmd_referral))
    app.add_handler(CommandHandler("premium",       cmd_premium))
    app.add_handler(CommandHandler("profile",       cmd_profile))
    app.add_handler(CommandHandler("editprofile",   cmd_edit_profile))
    app.add_handler(CommandHandler("admin",         cmd_admin))
    app.add_handler(CommandHandler("ask",           cmd_ask))
    app.add_handler(CommandHandler("endchat",       cmd_end_chat))
    app.add_handler(CommandHandler("help",          cmd_help))

    # ── Callback buttons ─────────────────────────────────────────────────
    app.add_handler(CallbackQueryHandler(handle_opportunity_callback, pattern=r"^opp_"))
    app.add_handler(CallbackQueryHandler(handle_pods_callback,        pattern=r"^pod_"))
    app.add_handler(CallbackQueryHandler(handle_networking_callback,  pattern=r"^net_"))
    app.add_handler(CallbackQueryHandler(handle_referral_callback,    pattern=r"^ref_"))
    app.add_handler(CallbackQueryHandler(handle_premium_callback,     pattern=r"^prem_"))
    app.add_handler(CallbackQueryHandler(handle_admin_callback,       pattern=r"^adm_"))
    app.add_handler(CallbackQueryHandler(handle_help_callback,        pattern=r"^help_"))

    # ── Smart text router (admin priority → AI chat fallback) ────────────
    app.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, smart_message_router)
    )

    # ── Global error handler ─────────────────────────────────────────────
    app.add_error_handler(error_handler)

    return app


def main() -> None:
    app = build_app()
    logger.info("🚀 Yuvorai Telegram Bot is live!")
    app.run_polling(allowed_updates=["message", "callback_query"])


if __name__ == "__main__":
    main()
