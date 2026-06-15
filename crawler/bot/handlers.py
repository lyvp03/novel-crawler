"""Telegram bot handlers — Phase 6b.

Commands:
    /start   — Welcome message
    /myid    — Show your Telegram user ID
    /search  — Search stories by keyword
    /hot     — Show trending stories
    /genre   — Browse by genre
    /crawl   — Start crawling a story by URL
    /status  — Show running crawl jobs
    /list    — List all crawled stories

Callback queries:
    select:{idx}                — Pick from search results
    crawl_confirm:{idx}         — Confirm crawl for selected story
    cancel                      — Cancel current operation
    genre:{key}                 — Pick a genre
    stop:{story_id}             — Stop a running crawl

Rules:
    - bot/ only imports from dto/, services/, config — NOT repository/ or infrastructure/
    - Repos are passed via context.bot_data (injected at app startup)
"""
import asyncio
from telegram import Update
from telegram.ext import ContextTypes

from crawler.bot.keyboards import (
    search_results_keyboard,
    story_confirm_keyboard,
    genre_keyboard,
    crawl_progress_keyboard,
)
from crawler.bot.middleware import whitelist_required
from crawler.services import discovery_service, crawl_service
from crawler.domain.enums import CrawlStatus
from crawler import config
from crawler.utils.logger import get_logger

logger = get_logger(__name__)


# ──────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────

def _repos(context: ContextTypes.DEFAULT_TYPE):
    """Retrieve repos from bot_data (injected at startup)."""
    return (
        context.bot_data["story_repo"],
        context.bot_data["chapter_repo"],
        context.bot_data["crawl_job_repo"],
    )


def _escape_md(text: str) -> str:
    """Escape MarkdownV2 special characters."""
    special = r"_*[]()~`>#+-=|{}.!"
    return "".join(f"\\{c}" if c in special else c for c in text)


# ──────────────────────────────────────────────
# Command handlers
# ──────────────────────────────────────────────

@whitelist_required
async def start_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /start command."""
    await update.message.reply_text(
        "🐱 *Nekovel Crawler Bot*\n\n"
        "Tìm và crawl truyện tiếng Trung từ nhiều nguồn\\.\n\n"
        "📋 *Lệnh:*\n"
        "/search `<từ khoá>` — Tìm truyện\n"
        "/crawl `<url>` — Crawl truyện từ URL\n"
        "/status — Xem tiến trình đang chạy\n"
        "/list — Danh sách truyện đã crawl\n"
        "/info `<story_id>` — Bảng điều khiển dịch thuật\n"
        "/polish `<story_id>` — Bắt đầu Post\\-Edit toàn bộ truyện\n"
        "/setkey `ollama <key>` — Cập nhật Ollama API Key\n"
        "/checkkey — Kiểm tra kết nối Ollama\n"
        "/hot — Truyện hot\n"
        "/genre — Duyệt theo thể loại\n"
        "/myid — Xem Telegram ID của bạn",
        parse_mode="MarkdownV2",
    )


@whitelist_required
async def myid_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /myid — show user's Telegram ID."""
    user = update.effective_user
    await update.message.reply_text(
        f"🆔 Your Telegram ID: `{user.id}`",
        parse_mode="MarkdownV2",
    )


@whitelist_required
async def search_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /search <keyword> — search stories on 69shuba."""
    if not context.args:
        await update.message.reply_text("❌ Thiếu từ khoá. Dùng: /search <tên truyện>")
        return

    query = " ".join(context.args)
    msg = await update.message.reply_text(f"🔍 Đang tìm: *{_escape_md(query)}*…", parse_mode="MarkdownV2")

    try:
        results = await discovery_service.search_and_translate_metadata(query)
    except Exception as e:
        logger.error(f"Search failed: {e}")
        await msg.edit_text(f"❌ Tìm kiếm thất bại: {e}")
        return

    if not results:
        await msg.edit_text("😕 Không tìm thấy kết quả nào.")
        return

    # Store results in user_data for callback
    context.user_data["search_results"] = results

    lines = ["📚 *Kết quả tìm kiếm:*\n"]
    emojis = ["1️⃣", "2️⃣", "3️⃣", "4️⃣", "5️⃣"]
    for i, r in enumerate(results[:5]):
        author = r.author or "N/A"
        site = r.source_site
        lines.append(f"{emojis[i]} *{_escape_md(r.title_vi or r.title_zh)}* \\[{site}\\]")
        lines.append(f"   ✍️ {_escape_md(author)} • 📖 {r.total_chapters} chương")

    # Build a simple inline keyboard using indices
    from telegram import InlineKeyboardButton, InlineKeyboardMarkup
    rows = []
    btn_row = []
    for i in range(min(len(results), 5)):
        btn_row.append(InlineKeyboardButton(emojis[i], callback_data=f"select:{i}"))
    rows.append(btn_row)
    rows.append([InlineKeyboardButton("❌ Hủy", callback_data="cancel")])

    await msg.edit_text(
        "\n".join(lines),
        parse_mode="MarkdownV2",
        reply_markup=InlineKeyboardMarkup(rows),
    )


@whitelist_required
async def hot_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /hot — show trending stories."""
    msg = await update.message.reply_text("🔥 Đang tải truyện hot…")

    try:
        stories = await discovery_service.get_hot_stories(max_results=10)
    except Exception as e:
        logger.error(f"Hot stories failed: {e}")
        await msg.edit_text(f"❌ Lỗi: {e}")
        return

    if not stories:
        await msg.edit_text("😕 Không tìm thấy truyện hot.")
        return

    lines = ["🔥 *Truyện Hot:*\n"]
    for i, s in enumerate(stories[:10], 1):
        author = s.author or ""
        author_part = f" — {_escape_md(author)}" if author else ""
        lines.append(f"{i}\\. *{_escape_md(s.title)}*{author_part}")

    await msg.edit_text("\n".join(lines), parse_mode="MarkdownV2")


@whitelist_required
async def genre_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /genre — browse by genre."""
    await update.message.reply_text(
        "📂 Chọn thể loại:",
        reply_markup=genre_keyboard(),
    )


@whitelist_required
async def crawl_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /crawl <url> — start crawling a story."""
    if not context.args:
        await update.message.reply_text("❌ Thiếu URL. Dùng: /crawl <url>")
        return

    source_url = context.args[0]
    if not source_url.startswith("http"):
        await update.message.reply_text("❌ URL phải bắt đầu bằng http:// hoặc https://")
        return

    story_repo, chapter_repo, crawl_job_repo = _repos(context)

    msg = await update.message.reply_text(f"⏳ Bắt đầu crawl…\n📎 {source_url}")

    try:
        progress = None
        async for progress in crawl_service.crawl_full_story(
            source_url, story_repo, chapter_repo, crawl_job_repo
        ):
            if progress.total_chapters > 0:
                pct = int(100 * progress.crawled_chapters / progress.total_chapters)
                bar_len = 20
                filled = int(bar_len * progress.crawled_chapters / progress.total_chapters)
                bar = "█" * filled + "░" * (bar_len - filled)

                text = (
                    f"📖 *{_escape_md(progress.story_title_zh)}*\n"
                    f"`[{bar}]` {progress.crawled_chapters}/{progress.total_chapters} \\({pct}%\\)\n"
                    f"❌ Failed: {progress.failed_chapters}"
                )

                # Update every 10 chapters to avoid rate limits
                if progress.crawled_chapters % 10 == 0 or progress.is_done:
                    try:
                        await msg.edit_text(text, parse_mode="MarkdownV2")
                    except Exception:
                        pass  # Telegram edit rate limit

        if progress and progress.is_done:
            await msg.edit_text(
                f"✅ *Crawl hoàn tất\\!*\n"
                f"📖 *{_escape_md(progress.story_title_zh)}*\n"
                f"📊 {progress.crawled_chapters}/{progress.total_chapters} chapters\n"
                f"❌ Failed: {progress.failed_chapters}",
                parse_mode="MarkdownV2",
            )

    except Exception as e:
        logger.exception(f"Crawl failed: {e}")
        await msg.edit_text(f"❌ Crawl thất bại: {e}")


@whitelist_required
async def status_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /status — show running crawl and translation jobs."""
    _, _, crawl_job_repo = _repos(context)
    translation_repo = context.bot_data["translation_job_repo"]

    # 1. Fetch Crawl Jobs
    try:
        from crawler.domain.enums import CrawlStatus
        crawl_jobs = await crawl_job_repo.find_by_status(CrawlStatus.RUNNING)
    except Exception:
        crawl_jobs = []

    # 2. Fetch Translation Jobs
    try:
        trans_jobs = await translation_repo.get_active_jobs()
    except Exception as e:
        logger.error(f"Failed to fetch trans jobs: {e}")
        trans_jobs = []

    if not crawl_jobs and not trans_jobs:
        await update.message.reply_text("✅ Không có tiến trình nào đang chạy.")
        return

    lines = ["⚙️ *TIẾN TRÌNH ĐANG CHẠY:*\n"]
    idx = 1
    
    for j in crawl_jobs:
        title = j.get("story_title_zh", "Unknown")
        last_ch = j.get("last_chapter_no", 0)
        lines.append(f"{idx}\\. \\[Crawl\\] *{_escape_md(title)}* — Đang tải chương {last_ch}")
        idx += 1

    for j in trans_jobs:
        title = j.get("story_title", "Unknown")
        status = j.get("status", "unknown")
        job_type = j.get("job_type", "translation")
        
        # Calculate progress
        completed = j.get("completed_chapters", 0)
        total = j.get("to_chapter", 1) - j.get("from_chapter", 1) + 1
        if total <= 0: total = 1
        pct = int(100 * completed / total)
        
        bar_len = 10
        filled = int(bar_len * completed / total)
        bar = "█" * filled + "░" * (bar_len - filled)
        
        type_str = "Dịch" if job_type == "translation" else "Làm mượt"
        
        if status == "running":
            status_vi = f"Đang {type_str.lower()}"
        elif status == "queued":
            status_vi = "Đang chờ"
        else:
            status_vi = status
            
        lines.append(f"{idx}\\. \\[{type_str}\\] *{_escape_md(title)}* — {status_vi}")
        lines.append(f"   `[{bar}]` {pct}% \\({completed}/{total}\\)")
        idx += 1

    await update.message.reply_text("\n".join(lines), parse_mode="MarkdownV2")


@whitelist_required
async def list_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /list — list all crawled stories."""
    story_repo, chapter_repo, _ = _repos(context)

    try:
        stories = await story_repo.find_all()
    except Exception as e:
        await update.message.reply_text(f"❌ Lỗi: {e}")
        return

    if not stories:
        await update.message.reply_text("📭 Chưa crawl truyện nào.")
        return

    lines = ["📚 *Danh sách truyện đã crawl:*\n"]
    for i, s in enumerate(stories[:20], 1):
        title = s.get("title_vi") or s.get("title_zh") or "Unknown"
        total = s.get("total_chapters", 0)
        story_id = str(s.get("_id", ""))
        status_icon = "✅" if s.get("status") == "completed" else "📝"
        lines.append(f"{i}\\. {status_icon} *{_escape_md(title)}* — {total} chương")
        if story_id:
            lines.append(f"   ID: `{story_id}`")

    await update.message.reply_text("\n".join(lines), parse_mode="MarkdownV2")


import httpx

async def _post_trans_agent(endpoint: str, json_data: dict = None) -> bool:
    """Helper to make POST requests to Trans-Agent."""
    try:
        async with httpx.AsyncClient() as client:
            url = f"{config.TRANS_AGENT_URL}{endpoint}"
            res = await client.post(url, json=json_data, timeout=10.0)
            return res.status_code in (200, 201)
    except Exception as e:
        logger.error(f"Trans-Agent request failed: {e}")
        return False


@whitelist_required
async def info_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /info <story_id> — show detailed stats and control panel."""
    if not context.args:
        await update.message.reply_text("❌ Thiếu ID truyện. Dùng: `/info <story_id>`", parse_mode="MarkdownV2")
        return

    story_id = context.args[0]
    story_repo, chapter_repo, _ = _repos(context)
    translation_repo = context.bot_data["translation_job_repo"]

    try:
        story = await story_repo.find_by_id(story_id)
    except Exception:
        story = None
        
    if not story:
        await update.message.reply_text("❌ Không tìm thấy truyện.")
        return

    # Fetch stats
    total_chapters = story.get("total_chapters", 0)
    raw_crawled = await chapter_repo.count_by_story(story_id)
    translated_count = await translation_repo.count_translated_chapters(story_id)
    trans_job = await translation_repo.get_job_by_story_id(story_id)

    title = story.get("title_vi") or story.get("title_zh") or "Unknown"
    
    # Build lines
    lines = [
        f"📖 *{_escape_md(title)}*",
        f"📊 *Raw Crawled*: {raw_crawled}/{total_chapters}",
        f"🌐 *Translated*: {translated_count}/{total_chapters}",
    ]
    
    kb_layout = []
    
    if trans_job:
        status = trans_job.get("status")
        err_msg = trans_job.get("error_msg")
        status_map = {
            "queued": "⏳ Đang chờ",
            "running": "▶️ Đang dịch",
            "paused": "⏸ Tạm dừng",
            "error": "❌ Lỗi",
            "completed": "✅ Hoàn thành"
        }
        lines.append(f"⚙️ *Job Status*: {status_map.get(status, status)}")
        if status == "error" and err_msg:
            lines.append(f"⚠️ *Lỗi*: {_escape_md(err_msg)}")
            
        # Add buttons based on status
        from telegram import InlineKeyboardButton, InlineKeyboardMarkup
        job_id = trans_job["_id"]
        
        if status in ("running", "queued"):
            kb_layout.append([InlineKeyboardButton("⏸ Tạm dừng dịch", callback_data=f"tpause:{job_id}")])
        elif status in ("paused", "error"):
            kb_layout.append([InlineKeyboardButton("▶️ Tiếp tục dịch", callback_data=f"tresume:{job_id}")])
            
        if status in ("completed", "paused", "error") and translated_count < raw_crawled:
            kb_layout.append([InlineKeyboardButton("🔄 Dịch lại các chương lỗi", callback_data=f"tretry:{job_id}")])
    
    # If translation is mostly done, show polish button
    if translated_count > 0 and translated_count >= raw_crawled * 0.9:
        from telegram import InlineKeyboardButton, InlineKeyboardMarkup
        kb_layout.append([InlineKeyboardButton("✨ Làm mượt toàn bộ (Post-Edit)", callback_data=f"polish:{story_id}")])

    from telegram import InlineKeyboardMarkup
    reply_markup = InlineKeyboardMarkup(kb_layout) if kb_layout else None
    
    await update.message.reply_text("\n".join(lines), parse_mode="MarkdownV2", reply_markup=reply_markup)


@whitelist_required
async def polish_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /polish <story_id> — trigger post-edit job."""
    if not context.args:
        await update.message.reply_text("❌ Thiếu ID truyện. Dùng: `/polish <story_id>`", parse_mode="MarkdownV2")
        return

    story_id = context.args[0]
    msg = await update.message.reply_text("⏳ Đang khởi tạo tiến trình làm mượt...")
    
    payload = {
        "from_chapter": 1,
        "to_chapter": 999999,
        "job_type": "polish",
        "config": {"use_post_edit": False} # The job_type itself indicates polish
    }
    
    success = await _post_trans_agent(f"/api/stories/{story_id}/translate", payload)
    if success:
        await msg.edit_text("✅ Đã khởi tạo tiến trình làm mượt (Post-Edit) thành công. Xem `/status` để theo dõi.", parse_mode="MarkdownV2")
    else:
        await msg.edit_text("❌ Khởi tạo thất bại. Truyện có thể đang được dịch hoặc chưa có bản dịch nào.")


@whitelist_required
async def setkey_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /setkey ollama <key>."""
    if len(context.args) < 2 or context.args[0].lower() != "ollama":
        await update.message.reply_text("❌ Cú pháp: `/setkey ollama <your_key>`", parse_mode="MarkdownV2")
        return

    api_key = context.args[1]
    msg = await update.message.reply_text("⏳ Đang cập nhật API Key...")
    
    success = await _post_trans_agent("/api/config/ollama-key", {"api_key": api_key})
    if success:
        await msg.edit_text("✅ Đã cập nhật Ollama API Key thành công!")
    else:
        await msg.edit_text("❌ Cập nhật thất bại. Server Trans-Agent không phản hồi.")


@whitelist_required
async def checkkey_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /checkkey."""
    msg = await update.message.reply_text("⏳ Đang kiểm tra kết nối Ollama...")
    
    try:
        async with httpx.AsyncClient() as client:
            res = await client.get(f"{config.TRANS_AGENT_URL}/api/config/ollama-check", timeout=15.0)
            if res.status_code == 200 and res.json().get("ok"):
                await msg.edit_text("✅ Kết nối tới Ollama thành công!")
            else:
                await msg.edit_text("❌ Lỗi kết nối Ollama hoặc Key không hợp lệ.")
    except Exception:
        await msg.edit_text("❌ Không thể kết nối tới Trans-Agent.")


# ──────────────────────────────────────────────
# Callback query handlers
# ──────────────────────────────────────────────

@whitelist_required
async def callback_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Route all callback queries."""
    query = update.callback_query
    await query.answer()
    data = query.data

    if data == "cancel":
        await query.edit_message_text("❌ Đã hủy.")
        context.user_data.pop("search_results", None)
        return

    if data.startswith("select:"):
        await _handle_select(update, context)
    elif data.startswith("crawl_confirm:"):
        await _handle_crawl_confirm(update, context)
    elif data.startswith("genre:"):
        await _handle_genre(update, context)
    elif data.startswith("stop:"):
        await _handle_stop(update, context)
    elif data.startswith("tpause:"):
        await _handle_tpause(update, context, data.split(":")[1])
    elif data.startswith("tresume:"):
        await _handle_tresume(update, context, data.split(":")[1])
    elif data.startswith("tretry:"):
        await _handle_tretry(update, context, data.split(":")[1])
    elif data.startswith("polish:"):
        await _handle_polish(update, context, data.split(":")[1])
    else:
        await query.edit_message_text(f"⚠️ Unknown action: {data}")


async def _handle_select(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle select:{idx} — show story detail + confirm crawl."""
    query = update.callback_query
    idx = int(query.data.split(":")[1])

    results = context.user_data.get("search_results", [])
    if idx >= len(results):
        await query.edit_message_text("❌ Kết quả không hợp lệ.")
        return

    selected = results[idx]
    context.user_data["selected_url"] = selected.url
    context.user_data["selected_title_vi"] = selected.title_vi
    context.user_data["selected_desc_vi"] = selected.description_vi

    # Show detail
    author = selected.author or "N/A"
    
    from telegram import InlineKeyboardButton, InlineKeyboardMarkup
    kb = InlineKeyboardMarkup([
        [
            InlineKeyboardButton("✅ Bắt đầu Crawl", callback_data=f"crawl_confirm:{idx}"),
            InlineKeyboardButton("❌ Bỏ qua", callback_data="cancel"),
        ]
    ])

    title = selected.title_vi or selected.title_zh
    desc = selected.description_vi or "Không có mô tả"
    status = selected.status_vi or "N/A"

    await query.edit_message_text(
        f"📖 *{_escape_md(title)}*\n"
        f"✍️ Tác giả: {_escape_md(author)}\n"
        f"📌 Trạng thái: {_escape_md(status)}\n"
        f"📚 Số chương: {selected.total_chapters}\n"
        f"🌐 Nguồn: {_escape_md(selected.source_site)}\n\n"
        f"📝 *Mô tả:*\n_{_escape_md(desc[:300])}_\\.\\.\\.\n\n"
        f"📎 `{selected.url}`",
        parse_mode="MarkdownV2",
        reply_markup=kb,
    )


async def _handle_crawl_confirm(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle crawl_confirm:{idx} — start crawling the selected story."""
    query = update.callback_query
    source_url = context.user_data.get("selected_url")

    if not source_url:
        await query.edit_message_text("❌ Không tìm thấy URL. Thử tìm lại.")
        return

    story_repo, chapter_repo, crawl_job_repo = _repos(context)
    await query.edit_message_text(f"⏳ Bắt đầu crawl…\n📎 {source_url}")

    title_vi = context.user_data.get("selected_title_vi")
    desc_vi = context.user_data.get("selected_desc_vi")

    # Run crawl in background to not block the bot
    asyncio.create_task(
        _run_crawl_background(
            query.message.chat_id,
            query.message.message_id,
            source_url,
            story_repo,
            chapter_repo,
            crawl_job_repo,
            context,
            title_vi,
            desc_vi,
        )
    )


async def _run_crawl_background(
    chat_id: int,
    message_id: int,
    source_url: str,
    story_repo,
    chapter_repo,
    crawl_job_repo,
    context: ContextTypes.DEFAULT_TYPE,
    title_vi: str = None,
    description_vi: str = None,
) -> None:
    """Run crawl in background and update the message with progress."""
    try:
        progress = None
        async for progress in crawl_service.crawl_full_story(
            source_url, story_repo, chapter_repo, crawl_job_repo, title_vi, description_vi
        ):
            if progress.total_chapters > 0 and (
                progress.crawled_chapters % 10 == 0 or progress.is_done
            ):
                pct = int(100 * progress.crawled_chapters / progress.total_chapters)
                bar_len = 20
                filled = int(bar_len * progress.crawled_chapters / progress.total_chapters)
                bar = "█" * filled + "░" * (bar_len - filled)

                text = (
                    f"📖 *{_escape_md(progress.story_title_zh)}*\n"
                    f"`[{bar}]` {progress.crawled_chapters}/{progress.total_chapters} \\({pct}%\\)\n"
                    f"❌ Failed: {progress.failed_chapters}"
                )
                try:
                    await context.bot.edit_message_text(
                        text, chat_id=chat_id, message_id=message_id,
                        parse_mode="MarkdownV2",
                    )
                except Exception:
                    pass

        if progress and progress.is_done:
            await context.bot.edit_message_text(
                f"✅ *Crawl hoàn tất\\!*\n"
                f"📖 *{_escape_md(progress.story_title_zh)}*\n"
                f"📊 {progress.crawled_chapters}/{progress.total_chapters} chapters\n"
                f"❌ Failed: {progress.failed_chapters}",
                chat_id=chat_id,
                message_id=message_id,
                parse_mode="MarkdownV2",
            )

    except Exception as e:
        logger.exception(f"Background crawl failed: {e}")
        try:
            await context.bot.edit_message_text(
                f"❌ Crawl thất bại: {e}",
                chat_id=chat_id,
                message_id=message_id,
            )
        except Exception:
            pass


async def _handle_genre(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle genre:{key} — show stories for a genre."""
    query = update.callback_query
    genre_key = query.data.split(":")[1]

    # Map Vietnamese genre keys to 69shuba keys
    genre_map = {
        "NgonTinh": "yanqing",
        "TienHiep": "wuxia",
        "KiemHiep": "wuxia",
        "XuyenKhong": "xuanhuan",
        "DiNang": "kehu",
        "HuyenHuyen": "xuanhuan",
        "DoThi": "dushi",
        "KhoaHuyen": "kehu",
    }
    site_genre = genre_map.get(genre_key, genre_key)

    await query.edit_message_text(f"📂 Đang tải thể loại…")

    try:
        stories = await discovery_service.get_genre_stories(site_genre, max_results=10)
    except Exception as e:
        await query.edit_message_text(f"❌ Lỗi: {e}")
        return

    if not stories:
        await query.edit_message_text("😕 Không tìm thấy truyện.")
        return

    lines = [f"📂 *Thể loại: {_escape_md(genre_key)}*\n"]
    for i, s in enumerate(stories[:10], 1):
        author = s.author or ""
        author_part = f" — {_escape_md(author)}" if author else ""
        lines.append(f"{i}\\. *{_escape_md(s.title)}*{author_part}")
        lines.append(f"   📎 `{s.url}`")

    await query.edit_message_text("\n".join(lines), parse_mode="MarkdownV2")


async def _handle_stop(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle stop:{story_id} — stop a running crawl."""
    query = update.callback_query
    story_id = query.data.split(":")[1]
    _, _, crawl_job_repo = _repos(context)

    try:
        job = await crawl_job_repo.find_by_story(story_id)
        if job:
            await crawl_job_repo.set_error(
                str(job["_id"]),
                "Stopped by user via Telegram bot",
            )
            await query.edit_message_text("⏸ Crawl đã được dừng.")
        else:
            await query.edit_message_text("⚠️ Không tìm thấy crawl job.")
    except Exception as e:
        await query.edit_message_text(f"❌ Lỗi: {e}")

async def _handle_tpause(update: Update, context: ContextTypes.DEFAULT_TYPE, job_id: str) -> None:
    query = update.callback_query
    await query.edit_message_text("⏳ Đang gửi yêu cầu Tạm dừng...")
    if await _post_trans_agent(f"/api/translation-jobs/{job_id}/pause"):
        await query.edit_message_text("⏸ Đã tạm dừng tiến trình dịch.")
    else:
        await query.edit_message_text("❌ Thất bại. Job có thể đã xong hoặc bị lỗi.")

async def _handle_tresume(update: Update, context: ContextTypes.DEFAULT_TYPE, job_id: str) -> None:
    query = update.callback_query
    await query.edit_message_text("⏳ Đang gửi yêu cầu Tiếp tục...")
    if await _post_trans_agent(f"/api/translation-jobs/{job_id}/resume"):
        await query.edit_message_text("▶️ Đã tiếp tục tiến trình dịch.")
    else:
        await query.edit_message_text("❌ Thất bại. Job không ở trạng thái bị dừng.")

async def _handle_tretry(update: Update, context: ContextTypes.DEFAULT_TYPE, job_id: str) -> None:
    query = update.callback_query
    await query.edit_message_text("⏳ Đang gửi yêu cầu Dịch lại lỗi...")
    if await _post_trans_agent(f"/api/translation-jobs/{job_id}/retry-failed"):
        await query.edit_message_text("🔄 Đã tạo tiến trình dịch lại các chương lỗi.")
    else:
        await query.edit_message_text("❌ Thất bại. Không có chương nào lỗi hoặc Job đang chạy.")

async def _handle_polish(update: Update, context: ContextTypes.DEFAULT_TYPE, story_id: str) -> None:
    query = update.callback_query
    await query.edit_message_text("⏳ Đang khởi tạo tiến trình làm mượt...")
    payload = {
        "from_chapter": 1,
        "to_chapter": 999999,
        "job_type": "polish",
        "config": {"use_post_edit": False}
    }
    if await _post_trans_agent(f"/api/stories/{story_id}/translate", payload):
        await query.edit_message_text("✅ Đã khởi tạo tiến trình làm mượt toàn bộ (Post-Edit). Xem `/status` để theo dõi.", parse_mode="MarkdownV2")
    else:
        await query.edit_message_text("❌ Khởi tạo thất bại. Truyện có thể đang được dịch hoặc chưa có bản dịch nào.")
