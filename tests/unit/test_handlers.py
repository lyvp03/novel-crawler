"""Unit tests for bot handlers."""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from telegram import Update, User, Message, Chat, CallbackQuery

from crawler.bot.handlers import (
    start_handler,
    myid_handler,
    search_handler,
    hot_handler,
    genre_handler,
    crawl_handler,
    status_handler,
    list_handler,
    callback_handler,
)

# Patch the middleware check globally for all handler tests
MIDDLEWARE_PATCH = "crawler.bot.middleware.check_user_allowed"


@pytest.fixture
def mock_user():
    user = MagicMock(spec=User)
    user.id = 123456
    return user


@pytest.fixture
def mock_message(mock_user):
    msg = AsyncMock(spec=Message)
    msg.reply_text = AsyncMock()
    chat = MagicMock(spec=Chat)
    chat.id = 999
    msg.chat = chat
    msg.from_user = mock_user
    return msg


@pytest.fixture
def mock_update(mock_user, mock_message):
    update = MagicMock(spec=Update)
    update.effective_user = mock_user
    update.message = mock_message
    update.callback_query = None
    return update


@pytest.fixture
def mock_context():
    ctx = MagicMock()
    ctx.args = []
    ctx.user_data = {}
    ctx.bot_data = {
        "story_repo": AsyncMock(),
        "chapter_repo": AsyncMock(),
        "crawl_job_repo": AsyncMock(),
    }
    ctx.bot = AsyncMock()
    return ctx


# ── Command tests ──

@pytest.mark.asyncio
async def test_start_handler(mock_update, mock_context):
    with patch(MIDDLEWARE_PATCH, return_value=True):
        await start_handler(mock_update, mock_context)
        mock_update.message.reply_text.assert_called_once()
        call_text = mock_update.message.reply_text.call_args[0][0]
        assert "Nekovel" in call_text


@pytest.mark.asyncio
async def test_myid_handler(mock_update, mock_context):
    with patch(MIDDLEWARE_PATCH, return_value=True):
        await myid_handler(mock_update, mock_context)
        mock_update.message.reply_text.assert_called_once()
        call_text = mock_update.message.reply_text.call_args[0][0]
        assert "123456" in call_text


@pytest.mark.asyncio
async def test_search_handler_no_args(mock_update, mock_context):
    mock_context.args = []
    with patch(MIDDLEWARE_PATCH, return_value=True):
        await search_handler(mock_update, mock_context)
        call_text = mock_update.message.reply_text.call_args[0][0]
        assert "Thiếu" in call_text


@pytest.mark.asyncio
async def test_crawl_handler_no_args(mock_update, mock_context):
    mock_context.args = []
    with patch(MIDDLEWARE_PATCH, return_value=True):
        await crawl_handler(mock_update, mock_context)
        call_text = mock_update.message.reply_text.call_args[0][0]
        assert "Thiếu" in call_text


@pytest.mark.asyncio
async def test_crawl_handler_bad_url(mock_update, mock_context):
    mock_context.args = ["not-a-url"]
    with patch(MIDDLEWARE_PATCH, return_value=True):
        await crawl_handler(mock_update, mock_context)
        call_text = mock_update.message.reply_text.call_args[0][0]
        assert "http" in call_text


@pytest.mark.asyncio
async def test_genre_handler(mock_update, mock_context):
    with patch(MIDDLEWARE_PATCH, return_value=True):
        await genre_handler(mock_update, mock_context)
        mock_update.message.reply_text.assert_called_once()
        kwargs = mock_update.message.reply_text.call_args[1]
        assert "reply_markup" in kwargs


@pytest.mark.asyncio
async def test_list_handler_empty(mock_update, mock_context):
    mock_context.bot_data["story_repo"].find_all = AsyncMock(return_value=[])
    with patch(MIDDLEWARE_PATCH, return_value=True):
        await list_handler(mock_update, mock_context)
        call_text = mock_update.message.reply_text.call_args[0][0]
        assert "Chưa" in call_text


@pytest.mark.asyncio
async def test_status_handler_no_jobs(mock_update, mock_context):
    mock_context.bot_data["crawl_job_repo"].find_by_status = AsyncMock(return_value=[])
    with patch(MIDDLEWARE_PATCH, return_value=True):
        await status_handler(mock_update, mock_context)
        call_text = mock_update.message.reply_text.call_args[0][0]
        assert "Không có" in call_text


# ── Callback query tests ──

@pytest.mark.asyncio
async def test_callback_cancel(mock_update, mock_context):
    query = AsyncMock(spec=CallbackQuery)
    query.data = "cancel"
    query.answer = AsyncMock()
    query.edit_message_text = AsyncMock()
    mock_update.callback_query = query

    with patch(MIDDLEWARE_PATCH, return_value=True):
        await callback_handler(mock_update, mock_context)
        query.edit_message_text.assert_called_once()
        assert "Đã hủy" in query.edit_message_text.call_args[0][0]
