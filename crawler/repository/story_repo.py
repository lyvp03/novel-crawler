from datetime import datetime, timezone
from bson import ObjectId
from crawler.domain.entities import Story
from crawler.domain.enums import StoryStatus
from crawler.infrastructure.db.mongo_models import story_to_doc
from .base import BaseRepository

class StoryRepository(BaseRepository):
    """Repository handling database operations for the Story entity."""
    
    async def find_by_source_url(self, url: str) -> dict | None:
        """Find a story by its source URL."""
        return await self.find_one({"source_url": url})

    async def find_all(self) -> list[dict]:
        """Find all stories in the database."""
        return await self.find_many({})

    async def find_by_status(self, status: StoryStatus) -> list[dict]:
        """Find all stories matching the given status (ongoing/completed)."""
        return await self.find_many({"status": status.value if hasattr(status, "value") else str(status)})

    async def upsert_story(self, story: Story) -> ObjectId:
        """Upsert a story document, ensuring it has an ID, and return its ObjectId."""
        doc = story_to_doc(story)
        
        if "_id" in doc:
            story_id = doc["_id"]
            doc_to_set = doc.copy()
            del doc_to_set["_id"]
            await self.col.update_one({"_id": story_id}, {"$set": doc_to_set}, upsert=True)
            return story_id
        else:
            # Check if story already exists by source_url
            existing = await self.find_by_source_url(story.source_url)
            if existing:
                story_id = existing["_id"]
                await self.col.update_one({"_id": story_id}, {"$set": doc})
                return story_id
            else:
                story_id = ObjectId()
                doc["_id"] = story_id
                await self.col.insert_one(doc)
                return story_id

    async def update_total_chapters(self, story_id: str | ObjectId, count: int) -> None:
        """Update total chapters and updated_at timestamp for a story."""
        oid = ObjectId(story_id) if isinstance(story_id, str) else story_id
        await self.col.update_one(
            {"_id": oid},
            {
                "$set": {
                    "total_chapters": count,
                    "updated_at": datetime.now(timezone.utc)
                }
            }
        )
