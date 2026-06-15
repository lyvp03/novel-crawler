from datetime import datetime, timezone
from bson import ObjectId
from crawler.domain.entities import Story, ChapterRaw, CrawlJob
from crawler.domain.enums import StoryStatus, ChapterStatus, CrawlStatus
from crawler.infrastructure.db.mongo_models import (
    story_to_doc, doc_to_story,
    chapter_to_doc, doc_to_chapter,
    crawl_job_to_doc, doc_to_crawl_job
)

def test_story_roundtrip():
    # 1. Entity without ID (typical for inserts)
    story_no_id = Story(
        title_zh="Test Zh",
        source_url="http://example.com/story",
        status=StoryStatus.ONGOING,
        title_vi="Test Vi",
        total_chapters=42,
        cover_url="http://example.com/cover.png",
        genre="Action",
        author="Author X"
    )
    doc_no_id = story_to_doc(story_no_id)
    assert "_id" not in doc_no_id
    assert doc_no_id["title_zh"] == "Test Zh"
    assert doc_no_id["status"] == "ongoing"
    assert doc_no_id["total_chapters"] == 42
    
    # 2. Entity with ID
    oid_str = str(ObjectId())
    story_with_id = Story(
        id=oid_str,
        title_zh="Test Zh",
        source_url="http://example.com/story",
        status=StoryStatus.COMPLETED,
        title_vi="Test Vi",
        total_chapters=42,
        cover_url="http://example.com/cover.png",
        genre="Action",
        author="Author X",
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc)
    )
    doc_with_id = story_to_doc(story_with_id)
    assert isinstance(doc_with_id["_id"], ObjectId)
    assert str(doc_with_id["_id"]) == oid_str
    
    # 3. Roundtrip from doc back to entity
    reconstructed = doc_to_story(doc_with_id)
    assert reconstructed.id == oid_str
    assert reconstructed.title_zh == "Test Zh"
    assert reconstructed.status == StoryStatus.COMPLETED
    assert reconstructed.title_vi == "Test Vi"
    assert reconstructed.total_chapters == 42
    assert reconstructed.cover_url == "http://example.com/cover.png"
    assert reconstructed.genre == "Action"
    assert reconstructed.author == "Author X"
    assert reconstructed.created_at == story_with_id.created_at
    assert reconstructed.updated_at == story_with_id.updated_at

def test_chapter_roundtrip():
    story_id = str(ObjectId())
    chapter_id = str(ObjectId())
    
    chapter = ChapterRaw(
        id=chapter_id,
        story_id=story_id,
        chapter_no=5,
        title_zh="Ch 5 Zh",
        content_zh="Content 5 Zh",
        source_url="http://example.com/story/5",
        status=ChapterStatus.PENDING
    )
    
    doc = chapter_to_doc(chapter)
    assert isinstance(doc["_id"], ObjectId)
    assert str(doc["_id"]) == chapter_id
    assert isinstance(doc["story_id"], ObjectId)
    assert str(doc["story_id"]) == story_id
    assert doc["chapter_no"] == 5
    assert doc["status"] == "pending"
    
    reconstructed = doc_to_chapter(doc)
    assert reconstructed.id == chapter_id
    assert reconstructed.story_id == story_id
    assert reconstructed.chapter_no == 5
    assert reconstructed.title_zh == "Ch 5 Zh"
    assert reconstructed.content_zh == "Content 5 Zh"
    assert reconstructed.source_url == "http://example.com/story/5"
    assert reconstructed.status == ChapterStatus.PENDING

def test_crawl_job_roundtrip():
    story_id = str(ObjectId())
    job_id = str(ObjectId())
    now = datetime.now(timezone.utc)
    
    job = CrawlJob(
        id=job_id,
        story_id=story_id,
        last_crawled_at=now,
        last_chapter_no=120,
        next_crawl_at=now,
        status=CrawlStatus.PAUSED,
        error_msg="Failed 5 times",
        consecutive_errors=5
    )
    
    doc = crawl_job_to_doc(job)
    assert isinstance(doc["_id"], ObjectId)
    assert str(doc["_id"]) == job_id
    assert isinstance(doc["story_id"], ObjectId)
    assert str(doc["story_id"]) == story_id
    assert doc["last_chapter_no"] == 120
    assert doc["status"] == "paused"
    assert doc["error_msg"] == "Failed 5 times"
    assert doc["consecutive_errors"] == 5
    
    reconstructed = doc_to_crawl_job(doc)
    assert reconstructed.id == job_id
    assert reconstructed.story_id == story_id
    assert reconstructed.last_crawled_at == now
    assert reconstructed.last_chapter_no == 120
    assert reconstructed.next_crawl_at == now
    assert reconstructed.status == CrawlStatus.PAUSED
    assert reconstructed.error_msg == "Failed 5 times"
    assert reconstructed.consecutive_errors == 5
