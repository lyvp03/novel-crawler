"""Telegram bot application — wires handlers, middleware, and repos together.

Usage:
    python -m crawler.bot.app
"""
import asyncio

from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    TypeHandler,
)

from crawler import config
from crawler.infrastructure.db.connection import get_db, create_indexes, close_db
from crawler.repository.story_repo import StoryRepository
from crawler.repository.chapter_repo import ChapterRepository
from crawler.repository.crawl_job_repo import CrawlJobRepository
from crawler.repository.translation_job_repo import TranslationJobRepository
from crawler.bot.middleware import whitelist_middleware
from crawler.bot.handlers import (
    start_handler,
    myid_handler,
    search_handler,
    hot_handler,
    genre_handler,
    crawl_handler,
    status_handler,
    list_handler,
    info_handler,
    polish_handler,
    setkey_handler,
    checkkey_handler,
    callback_handler,
)
from crawler.utils.logger import get_logger

logger = get_logger(__name__)


def build_app() -> Application:
    """Build the Telegram bot application with all handlers wired."""
    app = Application.builder().token(config.TELEGRAM_BOT_TOKEN).build()

    # ── Middleware: whitelist check (runs BEFORE any handler) ──
    # group=-1 ensures it runs first
    app.add_handler(TypeHandler(Update, whitelist_middleware), group=-1)

    # ── Command handlers ──
    app.add_handler(CommandHandler("start", start_handler))
    app.add_handler(CommandHandler("myid", myid_handler))
    app.add_handler(CommandHandler("search", search_handler))
    app.add_handler(CommandHandler("hot", hot_handler))
    app.add_handler(CommandHandler("genre", genre_handler))
    app.add_handler(CommandHandler("crawl", crawl_handler))
    app.add_handler(CommandHandler("status", status_handler))
    app.add_handler(CommandHandler("list", list_handler))
    app.add_handler(CommandHandler("info", info_handler))
    app.add_handler(CommandHandler("polish", polish_handler))
    app.add_handler(CommandHandler("setkey", setkey_handler))
    app.add_handler(CommandHandler("checkkey", checkkey_handler))

    # ── Callback query handler (buttons) ──
    app.add_handler(CallbackQueryHandler(callback_handler))

    return app


async def on_startup(app: Application) -> None:
    """Initialize DB and inject repos into bot_data."""
    db = get_db()
    await create_indexes()

    app.bot_data["story_repo"] = StoryRepository(db["stories"])
    app.bot_data["chapter_repo"] = ChapterRepository(db["chapters_raw"])
    app.bot_data["crawl_job_repo"] = CrawlJobRepository(db["crawl_jobs"])
    app.bot_data["translation_job_repo"] = TranslationJobRepository(db)

    logger.info("Bot startup complete — DB connected, repos injected")


async def on_shutdown(app: Application) -> None:
    """Cleanup on shutdown."""
    await close_db()
    logger.info("Bot shutdown — DB disconnected")


def main() -> None:
    """Entry point for running the bot."""
    logger.info("Starting Nekovel Crawler Bot…")

    app = build_app()

    # Register startup/shutdown hooks
    app.post_init = on_startup
    app.post_shutdown = on_shutdown

    # Run the bot (blocking)
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
