"""Quick script to test discovery service features.

Usage:
    python -m crawler.scripts.test_discovery [command]

Commands:
    hot       - Show hot/trending stories
    search    - Search for stories by keyword
    genre     - Browse stories by genre
    completed - Show completed stories
    detail    - Get detailed info for a specific story
"""
import asyncio
import sys
import io

# Fix Windows console encoding for Chinese characters
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

from crawler.infrastructure.http.fetcher import close_client
from crawler.services.discovery_service import (
    get_hot_stories,
    search_stories,
    get_genre_stories,
    get_completed_stories,
    get_story_detail,
    GENRES,
)
from crawler.utils.logger import get_logger

logger = get_logger(__name__)


async def test_hot():
    print("\n=== Hot Stories ===\n")
    stories = await get_hot_stories(max_results=10)
    for i, s in enumerate(stories, 1):
        author = f" - {s.author}" if s.author else ""
        print(f"  {i}. {s.title}{author}")
        print(f"     {s.url}")
        if s.description:
            print(f"     {s.description[:80]}...")
    print(f"\n  Total: {len(stories)} stories")


async def test_search(query: str = "玄幻"):
    print(f"\n=== Search: '{query}' ===\n")
    results = await search_stories(query, max_results=5)
    for i, r in enumerate(results, 1):
        author = f" - {r.author}" if r.author else ""
        print(f"  {i}. {r.title}{author}")
        print(f"     {r.url}")
    print(f"\n  Total: {len(results)} results")


async def test_genre(genre_key: str = "yanqing"):
    genre_name = GENRES.get(genre_key, genre_key)
    print(f"\n=== Genre: {genre_name} ({genre_key}) ===\n")
    stories = await get_genre_stories(genre_key, page=1, max_results=10)
    for i, s in enumerate(stories, 1):
        author = f" - {s.author}" if s.author else ""
        status = f" [{s.status_raw}]" if s.status_raw else ""
        print(f"  {i}. {s.title}{author}{status}")
        print(f"     {s.url}")
    print(f"\n  Total: {len(stories)} stories")


async def test_completed():
    print("\n=== Completed Stories ===\n")
    stories = await get_completed_stories(max_results=10)
    for i, s in enumerate(stories, 1):
        author = f" - {s.author}" if s.author else ""
        print(f"  {i}. {s.title}{author}")
        print(f"     {s.url}")
    print(f"\n  Total: {len(stories)} stories")


async def test_detail(url: str = "https://69shuba.tw/book/392321/"):
    print(f"\n=== Story Detail: {url} ===\n")
    info = await get_story_detail(url)
    print(f"  Title:   {info.title_zh}")
    print(f"  Author:  {info.author}")
    print(f"  Genre:   {info.genre}")
    print(f"  Status:  {info.status_raw}")
    print(f"  Cover:   {info.cover_url}")
    if info.description:
        print(f"  Desc:    {info.description[:100]}...")
    if info.latest_chapter_title:
        print(f"  Latest:  {info.latest_chapter_title}")


async def main():
    command = sys.argv[1] if len(sys.argv) > 1 else "hot"

    try:
        if command == "hot":
            await test_hot()
        elif command == "search":
            query = sys.argv[2] if len(sys.argv) > 2 else "玄幻"
            await test_search(query)
        elif command == "genre":
            genre = sys.argv[2] if len(sys.argv) > 2 else "yanqing"
            await test_genre(genre)
        elif command == "completed":
            await test_completed()
        elif command == "detail":
            url = sys.argv[2] if len(sys.argv) > 2 else "https://69shuba.tw/book/392321/"
            await test_detail(url)
        elif command == "all":
            await test_hot()
            await test_genre("yanqing")
            await test_completed()
        else:
            print(f"Unknown command: {command}")
            print("Available: hot, search, genre, completed, detail, all")
    finally:
        await close_client()


if __name__ == "__main__":
    asyncio.run(main())
