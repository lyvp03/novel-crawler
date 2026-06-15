import pytest
from telegram import InlineKeyboardMarkup

from crawler.dto.story_dto import StorySearchResultDTO
from crawler.domain.enums import StoryStatus
from crawler.bot.keyboards import (
    search_results_keyboard,
    story_confirm_keyboard,
    genre_keyboard,
    crawl_progress_keyboard
)

def test_search_results_keyboard():
    results = [
        StorySearchResultDTO(
            title_zh="Story 1",
            author=None,
            genre=None,
            description=None,
            cover_url=None,
            status=StoryStatus.ONGOING,
            total_chapters=100,
            source_url="http://example.com/1"
        ),
        StorySearchResultDTO(
            title_zh="Story 2",
            author=None,
            genre=None,
            description=None,
            cover_url=None,
            status=StoryStatus.COMPLETED,
            total_chapters=200,
            source_url="http://example.com/2"
        )
    ]
    
    kb = search_results_keyboard(results)
    assert isinstance(kb, InlineKeyboardMarkup)
    
    inline_keyboard = kb.inline_keyboard
    # 2 rows: one for 1-5 buttons, one for cancel
    assert len(inline_keyboard) == 2
    
    # First row should have 2 buttons (since 2 results)
    assert len(inline_keyboard[0]) == 2
    assert inline_keyboard[0][0].callback_data == "select:0"
    assert inline_keyboard[0][1].callback_data == "select:1"
    
    # Second row should have 1 cancel button
    assert len(inline_keyboard[1]) == 1
    assert inline_keyboard[1][0].callback_data == "cancel"

def test_search_results_keyboard_more_than_5():
    results = [
        StorySearchResultDTO(
            title_zh=f"Story {i}",
            author=None,
            genre=None,
            description=None,
            cover_url=None,
            status=StoryStatus.ONGOING,
            total_chapters=10,
            source_url=f"http://example.com/{i}"
        ) for i in range(10)
    ]
    
    kb = search_results_keyboard(results)
    inline_keyboard = kb.inline_keyboard
    
    # Should cap at 5 buttons + cancel row
    assert len(inline_keyboard) == 2
    assert len(inline_keyboard[0]) == 5
    assert inline_keyboard[0][4].callback_data == "select:4"

def test_story_confirm_keyboard():
    kb = story_confirm_keyboard(2)
    assert isinstance(kb, InlineKeyboardMarkup)
    
    inline_keyboard = kb.inline_keyboard
    assert len(inline_keyboard) == 1
    assert len(inline_keyboard[0]) == 2
    
    assert inline_keyboard[0][0].callback_data == "crawl_confirm:2"
    assert inline_keyboard[0][1].callback_data == "cancel"

def test_genre_keyboard():
    kb = genre_keyboard()
    assert isinstance(kb, InlineKeyboardMarkup)
    
    inline_keyboard = kb.inline_keyboard
    # 8 genres, 2 per row => 4 rows
    assert len(inline_keyboard) == 4
    
    for row in inline_keyboard:
        assert len(row) == 2
        for btn in row:
            assert btn.callback_data.startswith("genre:")

def test_crawl_progress_keyboard():
    kb = crawl_progress_keyboard("story_123")
    assert isinstance(kb, InlineKeyboardMarkup)
    
    inline_keyboard = kb.inline_keyboard
    assert len(inline_keyboard) == 1
    assert len(inline_keyboard[0]) == 1
    
    assert inline_keyboard[0][0].callback_data == "stop:story_123"
