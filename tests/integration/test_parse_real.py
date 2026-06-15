"""Integration tests — parse REAL HTML from 69shuba.tw.

These tests fetch live pages and verify the parser works correctly.
Requires internet connectivity. Run with: pytest tests/integration/test_parse_real.py -v
"""
import os
import pytest
import pytest_asyncio
from crawler.infrastructure.http.fetcher import fetch, close_client
from crawler.infrastructure.parsers.shu69_parser import Shu69Parser


# Skip entire module if SKIP_INTEGRATION is set
pytestmark = pytest.mark.skipif(
    os.getenv("SKIP_INTEGRATION", "").lower() in ("1", "true"),
    reason="SKIP_INTEGRATION is set"
)

BOOK_ID = "344710"  # 我咋就天下無敵了
BASE_URL = "https://69shuba.tw"


@pytest.fixture
def parser():
    return Shu69Parser()


@pytest_asyncio.fixture(autouse=True)
async def cleanup_client():
    """Close the HTTP client after all tests to prevent resource leaks."""
    yield
    await close_client()


class TestParseRealStoryInfo:
    @pytest.mark.asyncio
    async def test_parse_real_story_info(self, parser):
        """Fetch and parse a real story info page."""
        html = await fetch(f"{BASE_URL}/book/{BOOK_ID}/")
        result = parser.parse_story_info(html)

        assert result.title_zh == "我咋就天下無敵了"
        assert result.author == "新豐"
        assert result.genre == "玄幻"
        assert result.status_raw in ("連載", "完結")
        assert result.cover_url is not None
        assert result.cover_url.startswith("https://")
        assert result.chapter_list_url is not None
        assert "indexlist" in result.chapter_list_url


class TestParseRealChapterList:
    @pytest.mark.asyncio
    async def test_parse_real_chapter_list_page1(self, parser):
        """Fetch and parse the first chapter list page."""
        html = await fetch(f"{BASE_URL}/indexlist/{BOOK_ID}/")
        result = parser.parse_chapter_list(html)

        assert len(result.chapters) > 50  # First page should have ~100 chapters
        assert result.total_pages >= 2  # This book has 285+ chapters
        
        # First chapter should be chapter 1
        first = result.chapters[0]
        assert "第1章" in first.title
        assert "/read/" in first.url

        # Should have next page
        assert result.next_page_url is not None


class TestParseRealChapterContent:
    @pytest.mark.asyncio
    async def test_parse_real_chapter_content(self, parser):
        """Fetch and parse a real chapter content page."""
        html = await fetch(f"{BASE_URL}/read/{BOOK_ID}/1368685")
        result = parser.parse_chapter_content(html)

        assert "第1章" in result.title
        assert "(1 / 1)" not in result.title  # Pagination suffix removed
        assert len(result.content) > 500  # Chapter should have substantial content
        assert "永安城" in result.content  # Known first line
        assert "loadAdv" not in result.content  # Ads removed
        assert result.next_url is not None
