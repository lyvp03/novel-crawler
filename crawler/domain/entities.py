from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional
from .enums import StoryStatus, ChapterStatus, CrawlStatus, SourceSite

@dataclass
class Story:
    title_zh: str
    source_url: str
    status: StoryStatus
    id: Optional[str] = None
    title_vi: Optional[str] = None
    description_zh: Optional[str] = None
    description_vi: Optional[str] = None
    total_chapters: int = 0
    cover_url: Optional[str] = None
    genre: Optional[str] = None
    author: Optional[str] = None
    source_site: SourceSite = SourceSite.SHU69
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

@dataclass
class ChapterRaw:
    story_id: str
    chapter_no: int
    title_zh: str
    content_zh: str
    source_url: str
    id: Optional[str] = None
    crawled_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    status: ChapterStatus = ChapterStatus.PENDING

@dataclass
class CrawlJob:
    story_id: str
    id: Optional[str] = None
    last_crawled_at: Optional[datetime] = None
    last_chapter_no: int = 0
    next_crawl_at: Optional[datetime] = None
    status: CrawlStatus = CrawlStatus.IDLE
    error_msg: Optional[str] = None
    consecutive_errors: int = 0
