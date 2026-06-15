"""Scheduler service — automatically check for and crawl new chapters.

Runs periodically to find CrawlJobs that are due and triggers
crawl_new_chapters for each one. Handles errors gracefully and
updates job status accordingly.
"""
from crawler.domain.enums import CrawlStatus
from crawler.infrastructure.db.mongo_models import doc_to_crawl_job
from crawler.repository.story_repo import StoryRepository
from crawler.repository.chapter_repo import ChapterRepository
from crawler.repository.crawl_job_repo import CrawlJobRepository
from crawler.services.crawl_service import crawl_new_chapters
from crawler.utils.logger import get_logger

logger = get_logger(__name__)


async def run_due_jobs(
    story_repo: StoryRepository,
    chapter_repo: ChapterRepository,
    crawl_job_repo: CrawlJobRepository,
) -> int:
    """Find and execute all crawl jobs that are due.

    For each due job:
    1. Set status to RUNNING
    2. Crawl new chapters
    3. Set status to IDLE (done) or ERROR

    Jobs with consecutive_errors >= 5 are auto-paused (handled by
    CrawlJobRepository.set_error).

    Returns:
        Number of jobs processed
    """
    due_jobs = await crawl_job_repo.find_due()

    if not due_jobs:
        logger.debug("No due crawl jobs found")
        return 0

    logger.info(f"Found {len(due_jobs)} due crawl jobs")
    processed = 0

    for job_doc in due_jobs:
        job = doc_to_crawl_job(job_doc)
        job_id = job.id
        story_id = job.story_id

        # Look up story title for logging
        story_doc = await story_repo.find_by_id(story_id)
        story_title = story_doc.get("title_zh", "Unknown") if story_doc else "Unknown"

        logger.info(f"Processing job {job_id}: {story_title} (story_id={story_id})")

        try:
            # Mark as running
            await crawl_job_repo.set_running(job_id)

            # Crawl new chapters — consume the generator fully
            last_progress = None
            async for progress in crawl_new_chapters(
                story_id, story_repo, chapter_repo, crawl_job_repo
            ):
                last_progress = progress

            if last_progress:
                logger.info(
                    f"Job {job_id} done: {story_title} — "
                    f"{last_progress.crawled_chapters}/{last_progress.total_chapters} "
                    f"chapters (failed: {last_progress.failed_chapters})"
                )

            processed += 1

        except Exception as e:
            error_msg = f"{type(e).__name__}: {str(e)[:200]}"
            logger.error(f"Job {job_id} failed: {story_title} — {error_msg}")
            await crawl_job_repo.set_error(job_id, error_msg)
            processed += 1

    logger.info(f"Scheduler run complete: {processed}/{len(due_jobs)} jobs processed")
    return processed
