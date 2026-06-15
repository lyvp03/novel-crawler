import pytest
from unittest.mock import MagicMock, patch
from telegram import Update, User
from telegram.ext import ApplicationHandlerStop

from crawler.bot.middleware import check_user_allowed, whitelist_middleware, whitelist_required

@pytest.fixture
def mock_update():
    update = MagicMock(spec=Update)
    user = MagicMock(spec=User)
    user.id = 123456
    update.effective_user = user
    return update

def test_check_user_allowed_no_whitelist(mock_update):
    with patch("crawler.bot.middleware.ALLOWED_USER_IDS", set()):
        assert check_user_allowed(mock_update) is True

def test_check_user_allowed_in_whitelist(mock_update):
    with patch("crawler.bot.middleware.ALLOWED_USER_IDS", {123456, 7890}):
        assert check_user_allowed(mock_update) is True

def test_check_user_allowed_not_in_whitelist(mock_update):
    with patch("crawler.bot.middleware.ALLOWED_USER_IDS", {7890}):
        assert check_user_allowed(mock_update) is False

def test_check_user_allowed_no_user():
    update = MagicMock(spec=Update)
    update.effective_user = None
    with patch("crawler.bot.middleware.ALLOWED_USER_IDS", {7890}):
        assert check_user_allowed(update) is False

@pytest.mark.asyncio
async def test_whitelist_middleware_allowed(mock_update):
    with patch("crawler.bot.middleware.ALLOWED_USER_IDS", {123456}):
        # Should not raise any exception
        await whitelist_middleware(mock_update, None)

@pytest.mark.asyncio
async def test_whitelist_middleware_blocked(mock_update):
    with patch("crawler.bot.middleware.ALLOWED_USER_IDS", {7890}):
        # Should raise ApplicationHandlerStop
        with pytest.raises(ApplicationHandlerStop):
            await whitelist_middleware(mock_update, None)

@pytest.mark.asyncio
async def test_whitelist_required_decorator_allowed(mock_update):
    @whitelist_required
    async def dummy_handler(update, context):
        return "success"
        
    with patch("crawler.bot.middleware.ALLOWED_USER_IDS", {123456}):
        result = await dummy_handler(mock_update, None)
        assert result == "success"

@pytest.mark.asyncio
async def test_whitelist_required_decorator_blocked(mock_update):
    @whitelist_required
    async def dummy_handler(update, context):
        return "success"
        
    with patch("crawler.bot.middleware.ALLOWED_USER_IDS", {7890}):
        result = await dummy_handler(mock_update, None)
        assert result is None
