from datetime import datetime, timezone
from crawler.domain.entities import Story, ChapterRaw, CrawlJob
from crawler.domain.enums import StoryStatus, ChapterStatus, CrawlStatus

def test_story_defaults():
    story = Story(
        title_zh="Test Book",
        source_url="http://example.com/book/1",
        status=StoryStatus.ONGOING
    )
    
    assert story.id is None
    assert story.title_vi is None
    assert story.total_chapters == 0
    assert story.cover_url is None
    assert story.genre is None
    assert story.author is None
    
    # Verify created_at and updated_at are set to UTC-aware datetime
    assert isinstance(story.created_at, datetime)
    assert story.created_at.tzinfo == timezone.utc
    assert isinstance(story.updated_at, datetime)
    assert story.updated_at.tzinfo == timezone.utc
    
    # Ensure times are generated dynamically (they should be roughly now)
    assert (datetime.now(timezone.utc) - story.created_at).total_seconds() < 5

def test_story_custom_values():
    story = Story(
        id="story_123",
        title_zh="Test Book",
        source_url="http://example.com/book/1",
        status=StoryStatus.COMPLETED,
        title_vi="Sach Test",
        total_chapters=100,
        cover_url="http://example.com/cover.jpg",
        genre="Fantasy",
        author="Author A"
    )
    
    assert story.id == "story_123"
    assert isinstance(story.id, str)
    assert story.title_zh == "Test Book"
    assert story.source_url == "http://example.com/book/1"
    assert story.status == StoryStatus.COMPLETED
    assert story.title_vi == "Sach Test"
    assert story.total_chapters == 100
    assert story.cover_url == "http://example.com/cover.jpg"
    assert story.genre == "Fantasy"
    assert story.author == "Author A"

def test_chapter_raw_defaults():
    chapter = ChapterRaw(
        story_id="story_123",
        chapter_no=1,
        title_zh="Chapter 1",
        content_zh="Content 1",
        source_url="http://example.com/read/1"
    )
    
    assert chapter.id is None
    assert chapter.status == ChapterStatus.PENDING
    assert isinstance(chapter.crawled_at, datetime)
    assert chapter.crawled_at.tzinfo == timezone.utc
    
    # Ensure times are generated dynamically
    assert (datetime.now(timezone.utc) - chapter.crawled_at).total_seconds() < 5

def test_chapter_raw_custom_values():
    chapter = ChapterRaw(
        id="chapter_456",
        story_id="story_123",
        chapter_no=5,
        title_zh="Chapter 5",
        content_zh="Content 5",
        source_url="http://example.com/read/5",
        status=ChapterStatus.TRANSLATED
    )
    
    assert chapter.id == "chapter_456"
    assert isinstance(chapter.id, str)
    assert chapter.story_id == "story_123"
    assert isinstance(chapter.story_id, str)
    assert chapter.chapter_no == 5
    assert chapter.title_zh == "Chapter 5"
    assert chapter.content_zh == "Content 5"
    assert chapter.source_url == "http://example.com/read/5"
    assert chapter.status == ChapterStatus.TRANSLATED

def test_crawl_job_defaults():
    job = CrawlJob(
        story_id="story_123"
    )
    
    assert job.id is None
    assert job.last_crawled_at is None
    assert job.last_chapter_no == 0
    assert job.next_crawl_at is None
    assert job.status == CrawlStatus.IDLE
    assert job.error_msg is None
    assert job.consecutive_errors == 0

def test_crawl_job_custom_values():
    now = datetime.now(timezone.utc)
    job = CrawlJob(
        id="job_789",
        story_id="story_123",
        last_crawled_at=now,
        last_chapter_no=12,
        next_crawl_at=now,
        status=CrawlStatus.RUNNING,
        error_msg="No connection",
        consecutive_errors=2
    )
    
    assert job.id == "job_789"
    assert isinstance(job.id, str)
    assert job.story_id == "story_123"
    assert isinstance(job.story_id, str)
    assert job.last_crawled_at == now
    assert job.last_chapter_no == 12
    assert job.next_crawl_at == now
    assert job.status == CrawlStatus.RUNNING
    assert job.error_msg == "No connection"
    assert job.consecutive_errors == 2
