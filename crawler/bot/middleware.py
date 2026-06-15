from typing import Callable, Any
from functools import wraps
from telegram import Update
from telegram.ext import ContextTypes, TypeHandler, ApplicationHandlerStop

from crawler.config import ALLOWED_USER_IDS


def check_user_allowed(update: Update) -> bool:
    """Check if the user who triggered the update is in the allowed whitelist."""
    if not ALLOWED_USER_IDS:
        return True  # If no whitelist is configured, allow all
        
    user_id = None
    if update.effective_user:
        user_id = update.effective_user.id
        
    if user_id is None:
        return False
        
    return user_id in ALLOWED_USER_IDS


def whitelist_required(func: Callable) -> Callable:
    """Decorator to silently block updates from unauthorized users."""
    @wraps(func)
    async def wrapper(update: Update, context: ContextTypes.DEFAULT_TYPE, *args: Any, **kwargs: Any) -> Any:
        if not check_user_allowed(update):
            # Silently drop the update
            return None
        return await func(update, context, *args, **kwargs)
    return wrapper


async def whitelist_middleware(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Middleware for TypeHandler to drop updates from unauthorized users silently."""
    if not check_user_allowed(update):
        raise ApplicationHandlerStop()
