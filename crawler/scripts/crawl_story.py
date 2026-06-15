"""Script to crawl a full story from 69shuba.tw into MongoDB.

Usage:
    python -m crawler.scripts.crawl_story https://69shuba.tw/book/392321/

This will:
1. Fetch story info (title, author, genre, status)
2. Fetch all chapter list pages
3. Crawl each chapter content and save to MongoDB
4. Create a CrawlJob for future update checks
5. Print real-time progress

The crawl is resumable — re-running skips already-saved chapters.
"""
import asyncio
import sys

from crawler.infrastructure.db.connection import get_db, close_db, create_indexes
from crawler.infrastructure.http.fetcher import close_client
from crawler.repository.story_repo import StoryRepository
from crawler.repository.chapter_repo import ChapterRepository
from crawler.repository.crawl_job_repo import CrawlJobRepository
from crawler.services.crawl_service import crawl_full_story
from crawler.utils.logger import get_logger

logger = get_logger(__name__)


async def main(source_url: str) -> None:
    """Crawl a story and print progress."""
    db = get_db()

    # Ensure indexes exist
    await create_indexes()

    # Initialize repositories
    story_repo = StoryRepository(db["stories"])
    chapter_repo = ChapterRepository(db["chapters_raw"])
    crawl_job_repo = CrawlJobRepository(db["crawl_jobs"])

    print(f"\n{'='*60}")
    print(f"  Crawling: {source_url}")
    print(f"{'='*60}\n")

    try:
        async for progress in crawl_full_story(
            source_url, story_repo, chapter_repo, crawl_job_repo
        ):
            status = "DONE" if progress.is_done else "..."
            bar_len = 40
            if progress.total_chapters > 0:
                filled = int(bar_len * progress.crawled_chapters / progress.total_chapters)
            else:
                filled = 0
            bar = "#" * filled + "-" * (bar_len - filled)

            print(
                f"\r  [{bar}] "
                f"{progress.crawled_chapters}/{progress.total_chapters} "
                f"(failed: {progress.failed_chapters}) "
                f"{status}",
                end="" if not progress.is_done else "\n",
                flush=True,
            )

        print(f"\n{'='*60}")
        print(f"  Crawl complete: {progress.story_title_zh}")
        print(f"  Chapters: {progress.crawled_chapters}/{progress.total_chapters}")
        print(f"  Failed: {progress.failed_chapters}")
        print(f"{'='*60}\n")

    except Exception as e:
        print(f"\n\nERROR: {e}")
        logger.exception(f"Crawl failed: {e}")
        raise
    finally:
        await close_client()
        await close_db()


if __name__ == "__main__":
    url = sys.argv[1] if len(sys.argv) > 1 else "https://69shuba.tw/book/392321/"
    asyncio.run(main(url))
