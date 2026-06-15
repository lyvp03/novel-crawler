"""Crawl service — orchestrates fetching story info, chapter list, and chapter content.

Uses AsyncGenerator to yield progress updates so callers (bot/script)
can track crawl progress in real-time.

Supports multiple sources (69shuba, Situ/思兔, etc.) via source_router.
"""
import re
from datetime import datetime, timezone, timedelta
from typing import AsyncGenerator, Optional

import httpx

from crawler import config
from crawler.domain.entities import Story, CrawlJob
from crawler.domain.enums import StoryStatus, CrawlStatus, SourceSite
from crawler.dto.chapter_dto import ChapterCreateDTO
from crawler.dto.crawl_dto import CrawlProgressDTO
from crawler.infrastructure.http.fetcher import fetch as browser_fetch
from crawler.infrastructure.http.light_fetcher import light_fetch
from crawler.infrastructure.parsers.base_parser import BaseParser, ParsedChapter
from crawler.services.source_router import (
    detect_source,
    get_parser_for_url,
    normalize_url,
    extract_book_id,
    get_base_url,
)
from crawler.repository.story_repo import StoryRepository
from crawler.repository.chapter_repo import ChapterRepository
from crawler.repository.crawl_job_repo import CrawlJobRepository
from crawler.utils.logger import get_logger

logger = get_logger(__name__)


async def fetch_for_source(url: str, source: SourceSite) -> str:
    """Fetch URL using the appropriate method for the source.

    - SHU69: Uses DrissionPage browser (needs CF bypass)
    - SITU/UNKNOWN: Tries httpx first (fast), falls back to browser on 403
    """
    if source == SourceSite.SHU69:
        return await browser_fetch(url)

    # For Situ and unknown sources: try httpx first, browser fallback
    try:
        return await light_fetch(url)
    except Exception as e:
        error_msg = str(e)
        logger.warning(
            f"light_fetch failed for {url}: {error_msg}, "
            f"falling back to browser fetch"
        )
        return await browser_fetch(url)


def _normalize_source_url(source_url: str) -> str:
    """Ensure source URL is fully qualified (multi-source aware)."""
    if source_url.startswith("http"):
        return source_url
    source = detect_source(source_url)
    base = get_base_url(source)
    book_id = extract_book_id(source_url)
    return f"{base}/book/{book_id}/"


def _status_raw_to_enum(status_raw: str) -> StoryStatus:
    """Convert Chinese status string to enum."""
    if "完結" in status_raw or "完结" in status_raw:
        return StoryStatus.COMPLETED
    return StoryStatus.ONGOING


def _normalize_chapter_url(url: str, source: SourceSite) -> str:
    """Ensure chapter URL is fully qualified (multi-source aware)."""
    if url.startswith("http"):
        return url
    return normalize_url(url, source)


async def fetch_story_info(
    source_url: str,
    story_repo: StoryRepository,
    title_vi: Optional[str] = None,
    description_vi: Optional[str] = None,
) -> Story:
    """Fetch story metadata and upsert into DB.

    Auto-detects source site from URL and uses correct parser.
    Returns the Story entity with its DB id populated.
    """
    source_url = _normalize_source_url(source_url)
    parser, source_site = get_parser_for_url(source_url)
    logger.info(f"Fetching story info: {source_url} (source={source_site.value})")

    html = await fetch_for_source(source_url, source_site)
    parsed = parser.parse_story_info(html)

    story = Story(
        title_zh=parsed.title_zh,
        source_url=source_url,
        status=_status_raw_to_enum(parsed.status_raw),
        cover_url=parsed.cover_url,
        genre=parsed.genre,
        author=parsed.author,
        source_site=source_site,
        description_zh=parsed.description,
        title_vi=title_vi,
        description_vi=description_vi,
    )

    # Check if already exists
    existing = await story_repo.find_by_source_url(source_url)
    if existing:
        story.id = str(existing["_id"])
        story.created_at = existing.get("created_at", story.created_at)
        # Preserve existing translation metadata and stats if not provided
        story.title_vi = title_vi or existing.get("title_vi")
        story.description_vi = description_vi or existing.get("description_vi")
        story.total_chapters = existing.get("total_chapters", 0)
        # In case the new crawl didn't find a description, keep the old one
        if not story.description_zh and existing.get("description_zh"):
            story.description_zh = existing.get("description_zh")

    story_oid = await story_repo.upsert_story(story)
    story.id = str(story_oid)

    logger.info(f"Story saved: {story.title_zh} (id={story.id}, source={source_site.value})")
    return story


async def fetch_all_chapters(
    source_url: str,
) -> list[ParsedChapter]:
    """Fetch complete chapter list across all pagination pages.

    Multi-source aware: uses source_router to detect site and
    choose the right parser + chapter list URL pattern.
    Returns chapters in order with chapter_no assigned (1-based).
    """
    parser, source_site = get_parser_for_url(source_url)
    book_id = extract_book_id(source_url)
    base = get_base_url(source_site).rstrip("/")
    if not base:
        from urllib.parse import urlparse
        parsed = urlparse(source_url)
        base = f"{parsed.scheme}://{parsed.netloc}"

    # Build chapter list URL based on source
    if source_site == SourceSite.SHU69:
        index_url = f"{base}/indexlist/{book_id}/"
    elif source_site == SourceSite.SHUKU52:
        index_url = source_url
    else:
        # Situ and others: chapters listed on book page
        index_url = f"{base}/book/{book_id}/"

    all_chapters: list[ParsedChapter] = []
    current_url = index_url
    page_num = 0

    while current_url:
        page_num += 1
        logger.info(f"Fetching chapter list page {page_num}: {current_url}")
        html = await fetch_for_source(current_url, source_site)
        result = parser.parse_chapter_list(html)

        from urllib.parse import urljoin
        for ch in result.chapters:
            ch.url = urljoin(current_url, ch.url)
            all_chapters.append(ch)
        logger.info(f"  Found {len(result.chapters)} chapters on page {page_num}")

        # Handle next page
        if result.next_page_url:
            next_url = result.next_page_url
            if not next_url.startswith("http"):
                next_url = base + next_url
            current_url = next_url
        else:
            current_url = None

    # Assign sequential chapter numbers (1-based)
    for i, ch in enumerate(all_chapters):
        ch.chapter_no = i + 1

    logger.info(f"Total chapters found: {len(all_chapters)}")
    return all_chapters


async def crawl_full_story(
    source_url: str,
    story_repo: StoryRepository,
    chapter_repo: ChapterRepository,
    crawl_job_repo: CrawlJobRepository,
    title_vi: Optional[str] = None,
    description_vi: Optional[str] = None,
) -> AsyncGenerator[CrawlProgressDTO, None]:
    """Crawl an entire story: info + all chapters.

    Yields CrawlProgressDTO after each chapter for real-time progress.
    Saves each chapter to DB immediately after fetching (crash-safe).
    Skips chapters that already exist in DB (resumable).
    Creates/updates a CrawlJob for future update checks.
    """
    source_url = _normalize_source_url(source_url)
    _parser, source_site = get_parser_for_url(source_url)

    # Step 1: Fetch and save story info
    story = await fetch_story_info(
        source_url, story_repo, title_vi=title_vi, description_vi=description_vi
    )
    story_id = story.id

    # Step 2: Get full chapter list
    chapters = await fetch_all_chapters(source_url)
    total_chapters = len(chapters)

    # Update story total_chapters
    await story_repo.update_total_chapters(story_id, total_chapters)

    # Step 3: Check what's already crawled
    existing_max = await chapter_repo.find_max_chapter_no(story_id)
    existing_count = await chapter_repo.count_by_story(story_id)

    logger.info(
        f"Crawl plan: {total_chapters} total, "
        f"{existing_count} already crawled (max_no={existing_max})"
    )

    crawled = existing_count
    failed = 0

    # Yield initial progress
    yield CrawlProgressDTO(
        story_title_zh=story.title_zh,
        total_chapters=total_chapters,
        crawled_chapters=crawled,
        failed_chapters=failed,
        is_done=False,
    )

    # Step 4: Crawl each chapter sequentially
    for ch in chapters:
        # Skip already-crawled chapters
        if ch.chapter_no <= existing_max:
            continue

        chapter_url = _normalize_chapter_url(ch.url, source_site)

        try:
            logger.info(
                f"Crawling chapter {ch.chapter_no}/{total_chapters}: {ch.title}"
            )
            html = await fetch_for_source(chapter_url, source_site)
            parsed_content = _parser.parse_chapter_content(html)

            # Validate content is not empty before saving
            if not parsed_content.content or len(parsed_content.content.strip()) < 10:
                logger.warning(
                    f"Chapter {ch.chapter_no} ({ch.title}) has empty/too-short content "
                    f"({len(parsed_content.content or '')} chars), skipping save"
                )
                failed += 1
                continue

            # Save to DB via upsert (idempotent)
            dto = ChapterCreateDTO(
                story_id=story_id,
                chapter_no=ch.chapter_no,
                title_zh=parsed_content.title or ch.title,
                content_zh=parsed_content.content,
                source_url=chapter_url,
            )
            await chapter_repo.upsert_chapter(dto)
            crawled += 1

        except Exception as e:
            logger.error(
                f"Failed to crawl chapter {ch.chapter_no} ({ch.title}): {e}"
            )
            failed += 1

        # Yield progress after each chapter
        yield CrawlProgressDTO(
            story_title_zh=story.title_zh,
            total_chapters=total_chapters,
            crawled_chapters=crawled,
            failed_chapters=failed,
            is_done=False,
        )

    # Step 5: Create/update CrawlJob for future checks
    now = datetime.now(timezone.utc)
    existing_job = await crawl_job_repo.find_by_story(story_id)

    if existing_job:
        job_id = str(existing_job["_id"])
        await crawl_job_repo.set_done(job_id, last_chapter_no=total_chapters)
    else:
        # Create new crawl job
        next_check = now + timedelta(hours=config.ONGOING_CHECK_INTERVAL_HOURS)
        job = CrawlJob(
            story_id=story_id,
            last_crawled_at=now,
            last_chapter_no=total_chapters,
            next_crawl_at=next_check,
            status=CrawlStatus.IDLE,
        )
        from crawler.infrastructure.db.mongo_models import crawl_job_to_doc
        doc = crawl_job_to_doc(job)
        await crawl_job_repo.col.insert_one(doc)

    # Step 6: Trigger Trans-Agent Translation Job
    if crawled > 0:
        try:
            # Calculate from_chapter: start after last translated chapter
            # Query chapters_raw for translated status to find where to start
            if existing_count > 0:
                # This is a re-crawl with new chapters — start from where we left off
                from_ch = existing_max + 1
            else:
                # First crawl — translate everything
                from_ch = 1

            logger.info(
                f"Triggering translation job for {story.title_zh} ({story_id}) "
                f"from chapter {from_ch} to {total_chapters}..."
            )
            async with httpx.AsyncClient() as client:
                res = await client.post(
                    f"{config.TRANS_AGENT_URL}/api/stories/{story_id}/translate",
                    json={"from_chapter": from_ch, "to_chapter": total_chapters},
                    timeout=5.0
                )
                if res.status_code == 200:
                    logger.info("Translation job triggered successfully.")
                elif res.status_code == 400 and "already" in res.text:
                    logger.info("Translation job is already queued/running.")
                else:
                    logger.warning(f"Failed to trigger translation job: HTTP {res.status_code} - {res.text}")
        except Exception as e:
            logger.error(f"Error triggering translation job: {e}")

    logger.info(
        f"Crawl complete: {story.title_zh} — "
        f"{crawled}/{total_chapters} chapters, {failed} failed"
    )

    # Final progress
    yield CrawlProgressDTO(
        story_title_zh=story.title_zh,
        total_chapters=total_chapters,
        crawled_chapters=crawled,
        failed_chapters=failed,
        is_done=True,
    )


async def crawl_new_chapters(
    story_id: str,
    story_repo: StoryRepository,
    chapter_repo: ChapterRepository,
    crawl_job_repo: CrawlJobRepository,
) -> AsyncGenerator[CrawlProgressDTO, None]:
    """Check for and crawl only new chapters for an existing story.

    Used by the scheduler to keep ongoing stories up to date.
    """
    story_doc = await story_repo.find_by_id(story_id)
    if not story_doc:
        logger.error(f"Story not found: {story_id}")
        return

    source_url = story_doc["source_url"]

    # Reuse crawl_full_story — it automatically skips existing chapters
    async for progress in crawl_full_story(
        source_url, story_repo, chapter_repo, crawl_job_repo
    ):
        yield progress
