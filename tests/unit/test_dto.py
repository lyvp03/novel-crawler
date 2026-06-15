from datetime import datetime, timezone
import pytest
from pydantic import ValidationError
from crawler.domain.enums import StoryStatus, ChapterStatus, CrawlStatus
from crawler.dto.story_dto import StorySearchResultDTO, StoryCreateDTO, StoryDetailDTO
from crawler.dto.chapter_dto import ChapterRawDTO, ChapterCreateDTO
from crawler.dto.crawl_dto import CrawlJobDTO, CrawlProgressDTO

# --- Helper Classes to Test from_attributes ---
class MockObject:
    def __init__(self, **kwargs):
        for k, v in kwargs.items():
            setattr(self, k, v)

# --- Story DTOs ---
def test_story_search_result_dto():
    # Valid data
    data = {
        "title_zh": "Book ZH",
        "author": "Author ZH",
        "genre": "Genre ZH",
        "status": StoryStatus.ONGOING,
        "total_chapters": 10,
        "description": "Some description",
        "source_url": "http://example.com/1",
        "cover_url": "http://example.com/cover.jpg",
        "already_translated_vi": True
    }
    dto = StorySearchResultDTO(**data)
    assert dto.title_zh == "Book ZH"
    assert dto.status == StoryStatus.ONGOING
    assert dto.already_translated_vi is True

    # Serialization
    dumped = dto.model_dump()
    assert dumped["status"] == "ongoing"
    assert dumped["already_translated_vi"] is True

    # Validation Error for wrong type
    with pytest.raises(ValidationError):
        StorySearchResultDTO(
            title_zh="Book ZH",
            author="Author ZH",
            genre="Genre ZH",
            status="invalid_status",  # Invalid enum value
            total_chapters="not_an_int",  # Invalid int
            description="Some description",
            source_url="http://example.com/1",
            cover_url="http://example.com/cover.jpg",
            already_translated_vi="not_a_bool"
        )

def test_story_create_dto():
    dto = StoryCreateDTO(source_url="http://example.com/1", status=StoryStatus.COMPLETED)
    assert dto.source_url == "http://example.com/1"
    assert dto.status == StoryStatus.COMPLETED

    with pytest.raises(ValidationError):
        StoryCreateDTO(source_url="http://example.com/1", status="bad_status")

def test_story_detail_dto():
    dto = StoryDetailDTO(
        id="123",
        title_zh="Title",
        title_vi="Title VI",
        status=StoryStatus.ONGOING,
        total_chapters=50,
        crawled_chapters=20,
        genre="Genre",
        author="Author"
    )
    assert dto.id == "123"
    assert dto.crawled_chapters == 20

    # Test from_attributes
    mock_entity = MockObject(
        id="123",
        title_zh="Title",
        title_vi="Title VI",
        status=StoryStatus.ONGOING,
        total_chapters=50,
        crawled_chapters=20,
        genre="Genre",
        author="Author"
    )
    dto_from_obj = StoryDetailDTO.model_validate(mock_entity)
    assert dto_from_obj.id == "123"
    assert dto_from_obj.crawled_chapters == 20

# --- Chapter DTOs ---
def test_chapter_raw_dto():
    dto = ChapterRawDTO(
        chapter_no=1,
        title_zh="Ch 1",
        content_zh="Content ZH 1",
        source_url="http://example.com/ch1"
    )
    assert dto.chapter_no == 1
    assert dto.title_zh == "Ch 1"

    with pytest.raises(ValidationError):
        ChapterRawDTO(
            chapter_no="invalid",
            title_zh="Ch 1",
            content_zh="Content ZH 1",
            source_url="http://example.com/ch1"
        )

def test_chapter_create_dto():
    dto = ChapterCreateDTO(
        story_id="story_123",
        chapter_no=2,
        title_zh="Ch 2",
        content_zh="Content ZH 2",
        source_url="http://example.com/ch2",
        status=ChapterStatus.PENDING
    )
    assert dto.story_id == "story_123"
    assert dto.status == ChapterStatus.PENDING

    # Test default status
    dto_default = ChapterCreateDTO(
        story_id="story_123",
        chapter_no=2,
        title_zh="Ch 2",
        content_zh="Content ZH 2",
        source_url="http://example.com/ch2"
    )
    assert dto_default.status == ChapterStatus.PENDING

# --- Crawl DTOs ---
def test_crawl_job_dto():
    now = datetime.now(timezone.utc)
    dto = CrawlJobDTO(
        id="job_123",
        story_id="story_456",
        story_title_zh="Story ZH",
        last_chapter_no=15,
        next_crawl_at=now,
        status=CrawlStatus.RUNNING,
        consecutive_errors=1
    )
    assert dto.id == "job_123"
    assert dto.next_crawl_at == now
    assert dto.status == CrawlStatus.RUNNING

    # Nullable next_crawl_at
    dto_null = CrawlJobDTO(
        id="job_123",
        story_id="story_456",
        story_title_zh="Story ZH",
        last_chapter_no=15,
        next_crawl_at=None,
        status=CrawlStatus.IDLE,
        consecutive_errors=0
    )
    assert dto_null.next_crawl_at is None

def test_crawl_progress_dto():
    dto = CrawlProgressDTO(
        story_title_zh="Story ZH",
        total_chapters=100,
        crawled_chapters=85,
        failed_chapters=2,
        is_done=False
    )
    assert dto.story_title_zh == "Story ZH"
    assert dto.crawled_chapters == 85
    assert dto.is_done is False
