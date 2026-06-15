from bson import ObjectId
from crawler.domain.entities import Story, ChapterRaw, CrawlJob
from crawler.domain.enums import StoryStatus, ChapterStatus, CrawlStatus

def story_to_doc(story: Story) -> dict:
    """Convert a Story domain entity to a MongoDB document dict."""
    doc = {
        "title_zh": story.title_zh,
        "source_url": story.source_url,
        "status": story.status.value if hasattr(story.status, "value") else str(story.status),
        "title_vi": story.title_vi,
        "description_zh": story.description_zh,
        "description_vi": story.description_vi,
        "total_chapters": story.total_chapters,
        "cover_url": story.cover_url,
        "genre": story.genre,
        "author": story.author,
        "created_at": story.created_at,
        "updated_at": story.updated_at,
    }
    if story.id is not None:
        doc["_id"] = ObjectId(story.id)
    return doc

def doc_to_story(doc: dict) -> Story:
    """Convert a MongoDB document dict to a Story domain entity."""
    return Story(
        id=str(doc["_id"]) if "_id" in doc else None,
        title_zh=doc["title_zh"],
        source_url=doc["source_url"],
        status=StoryStatus(doc["status"]),
        title_vi=doc.get("title_vi"),
        description_zh=doc.get("description_zh"),
        description_vi=doc.get("description_vi"),
        total_chapters=doc.get("total_chapters", 0),
        cover_url=doc.get("cover_url"),
        genre=doc.get("genre"),
        author=doc.get("author"),
        created_at=doc["created_at"],
        updated_at=doc["updated_at"],
    )

def chapter_to_doc(chapter: ChapterRaw) -> dict:
    """Convert a ChapterRaw domain entity to a MongoDB document dict."""
    doc = {
        "story_id": ObjectId(chapter.story_id),
        "chapter_no": chapter.chapter_no,
        "title_zh": chapter.title_zh,
        "content_zh": chapter.content_zh,
        "source_url": chapter.source_url,
        "crawled_at": chapter.crawled_at,
        "status": chapter.status.value if hasattr(chapter.status, "value") else str(chapter.status),
    }
    if chapter.id is not None:
        doc["_id"] = ObjectId(chapter.id)
    return doc

def doc_to_chapter(doc: dict) -> ChapterRaw:
    """Convert a MongoDB document dict to a ChapterRaw domain entity."""
    return ChapterRaw(
        id=str(doc["_id"]) if "_id" in doc else None,
        story_id=str(doc["story_id"]),
        chapter_no=doc["chapter_no"],
        title_zh=doc["title_zh"],
        content_zh=doc["content_zh"],
        source_url=doc["source_url"],
        crawled_at=doc["crawled_at"],
        status=ChapterStatus(doc["status"]),
    )

def crawl_job_to_doc(job: CrawlJob) -> dict:
    """Convert a CrawlJob domain entity to a MongoDB document dict."""
    doc = {
        "story_id": ObjectId(job.story_id),
        "last_crawled_at": job.last_crawled_at,
        "last_chapter_no": job.last_chapter_no,
        "next_crawl_at": job.next_crawl_at,
        "status": job.status.value if hasattr(job.status, "value") else str(job.status),
        "error_msg": job.error_msg,
        "consecutive_errors": job.consecutive_errors,
    }
    if job.id is not None:
        doc["_id"] = ObjectId(job.id)
    return doc

def doc_to_crawl_job(doc: dict) -> CrawlJob:
    """Convert a MongoDB document dict to a CrawlJob domain entity."""
    return CrawlJob(
        id=str(doc["_id"]) if "_id" in doc else None,
        story_id=str(doc["story_id"]),
        last_crawled_at=doc.get("last_crawled_at"),
        last_chapter_no=doc.get("last_chapter_no", 0),
        next_crawl_at=doc.get("next_crawl_at"),
        status=CrawlStatus(doc["status"]),
        error_msg=doc.get("error_msg"),
        consecutive_errors=doc.get("consecutive_errors", 0),
    )
