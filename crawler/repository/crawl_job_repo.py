from datetime import datetime, timezone, timedelta
from bson import ObjectId
from crawler.domain.enums import CrawlStatus
from crawler import config
from .base import BaseRepository

class CrawlJobRepository(BaseRepository):
    """Repository handling database operations for the CrawlJob entity."""
    
    async def find_due(self) -> list[dict]:
        """Find all crawl jobs that are scheduled to run (next_crawl_at <= now and not running)."""
        now = datetime.now(timezone.utc)
        return await self.find_many({
            "next_crawl_at": {"$lte": now},
            "status": {"$ne": CrawlStatus.RUNNING.value}
        })

    async def find_by_story(self, story_id: str | ObjectId) -> dict | None:
        """Find a crawl job by its story ID."""
        story_oid = ObjectId(story_id) if isinstance(story_id, str) else story_id
        return await self.find_one({"story_id": story_oid})

    async def set_running(self, job_id: str | ObjectId) -> None:
        """Set a crawl job status to running and clear previous errors."""
        job_oid = ObjectId(job_id) if isinstance(job_id, str) else job_id
        await self.col.update_one(
            {"_id": job_oid},
            {
                "$set": {
                    "status": CrawlStatus.RUNNING.value,
                    "error_msg": None
                }
            }
        )

    async def set_done(self, job_id: str | ObjectId, last_chapter_no: int) -> None:
        """Set a crawl job status back to idle, record the last chapter number, and schedule next check."""
        job_oid = ObjectId(job_id) if isinstance(job_id, str) else job_id
        now = datetime.now(timezone.utc)
        next_crawl = now + timedelta(hours=config.ONGOING_CHECK_INTERVAL_HOURS)
        await self.col.update_one(
            {"_id": job_oid},
            {
                "$set": {
                    "status": CrawlStatus.IDLE.value,
                    "last_chapter_no": last_chapter_no,
                    "last_crawled_at": now,
                    "next_crawl_at": next_crawl,
                    "consecutive_errors": 0,
                    "error_msg": None
                }
            }
        )

    async def set_error(self, job_id: str | ObjectId, msg: str) -> None:
        """Record an error. Auto-pause the job if consecutive errors >= 5."""
        job_oid = ObjectId(job_id) if isinstance(job_id, str) else job_id
        job = await self.find_by_id(str(job_oid))
        if not job:
            return
            
        consec_errs = job.get("consecutive_errors", 0) + 1
        now = datetime.now(timezone.utc)
        
        if consec_errs >= 5:
            # Auto-pause and wait 24 hours before next check
            status = CrawlStatus.PAUSED.value
            next_crawl = now + timedelta(hours=24)
        else:
            # Mark error and retry again in 15 minutes
            status = CrawlStatus.ERROR.value
            next_crawl = now + timedelta(minutes=15)
            
        await self.col.update_one(
            {"_id": job_oid},
            {
                "$set": {
                    "status": status,
                    "consecutive_errors": consec_errs,
                    "error_msg": msg,
                    "next_crawl_at": next_crawl,
                    "last_crawled_at": now
                }
            }
        )
