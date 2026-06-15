"""Translation Job Repository for Crawler Service.

This provides read-only access to the translation_jobs collection
created and managed by Trans-Agent, so the bot can display progress.
"""
from typing import Optional, Dict, Any
from motor.motor_asyncio import AsyncIOMotorDatabase
from bson.objectid import ObjectId

from crawler.utils.logger import get_logger

logger = get_logger(__name__)


class TranslationJobRepository:
    """Read-only access to translation_jobs collection."""

    def __init__(self, db: AsyncIOMotorDatabase):
        self.db = db
        self.col = db["translation_jobs"]
        self.chapters_translated_col = db["chapters_translated"]

    async def get_active_jobs(self) -> list[Dict[str, Any]]:
        """Get all running or queued translation jobs."""
        cursor = self.col.find({"status": {"$in": ["running", "queued"]}})
        jobs = []
        async for doc in cursor:
            doc["_id"] = str(doc["_id"])
            doc["story_id"] = str(doc["story_id"])
            jobs.append(doc)
        return jobs

    async def get_job_by_story_id(self, story_id: str) -> Optional[Dict[str, Any]]:
        """Get the latest translation job for a story."""
        try:
            story_oid = ObjectId(story_id)
        except Exception:
            return None

        # Sort by updated_at descending to get the most recent job
        doc = await self.col.find_one(
            {"story_id": story_oid},
            sort=[("updated_at", -1)]
        )
        if doc:
            doc["_id"] = str(doc["_id"])
            doc["story_id"] = str(doc["story_id"])
            return doc
        return None

    async def count_translated_chapters(self, story_id: str) -> int:
        """Count how many chapters have been translated for a story."""
        try:
            story_oid = ObjectId(story_id)
        except Exception:
            return 0
            
        return await self.chapters_translated_col.count_documents({"story_id": story_oid})
