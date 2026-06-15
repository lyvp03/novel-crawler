from datetime import datetime, timezone
from bson import ObjectId
from crawler.dto.chapter_dto import ChapterCreateDTO
from crawler.domain.enums import ChapterStatus
from .base import BaseRepository

class ChapterRepository(BaseRepository):
    """Repository handling database operations for the ChapterRaw entity."""
    
    async def upsert_chapter(self, dto: ChapterCreateDTO) -> None:
        """Upsert a chapter based on unique story_id and chapter_no. Never duplicate."""
        story_oid = ObjectId(dto.story_id)
        
        doc = {
            "story_id": story_oid,
            "chapter_no": dto.chapter_no,
            "title_zh": dto.title_zh,
            "content_zh": dto.content_zh,
            "source_url": dto.source_url,
            "status": dto.status.value if hasattr(dto.status, "value") else str(dto.status),
        }
        
        await self.col.update_one(
            {"story_id": story_oid, "chapter_no": dto.chapter_no},
            {
                "$set": doc,
                "$setOnInsert": {"crawled_at": datetime.now(timezone.utc)}
            },
            upsert=True
        )

    async def count_by_story(self, story_id: str | ObjectId) -> int:
        """Count the total number of chapters crawled for a story."""
        story_oid = ObjectId(story_id) if isinstance(story_id, str) else story_id
        return await self.col.count_documents({"story_id": story_oid})

    async def find_max_chapter_no(self, story_id: str | ObjectId) -> int:
        """Find the maximum chapter number currently saved for a story."""
        story_oid = ObjectId(story_id) if isinstance(story_id, str) else story_id
        cursor = self.col.find({"story_id": story_oid}).sort([("chapter_no", -1)]).limit(1)
        results = await cursor.to_list(1)
        return results[0]["chapter_no"] if results else 0

    async def find_pending(self, story_id: str | ObjectId) -> list[dict]:
        """Find all chapters currently pending translation, sorted chronologically."""
        story_oid = ObjectId(story_id) if isinstance(story_id, str) else story_id
        cursor = self.col.find({
            "story_id": story_oid,
            "status": ChapterStatus.PENDING.value
        }).sort([("chapter_no", 1)])
        return await cursor.to_list(None)
