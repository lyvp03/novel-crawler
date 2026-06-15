from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict
from ..domain.enums import CrawlStatus

class CrawlJobDTO(BaseModel):
    id: str
    story_id: str
    story_title_zh: str
    last_chapter_no: int
    next_crawl_at: Optional[datetime]
    status: CrawlStatus
    consecutive_errors: int

    model_config = ConfigDict(from_attributes=True)

class CrawlProgressDTO(BaseModel):
    story_title_zh: str
    total_chapters: int
    crawled_chapters: int
    failed_chapters: int
    is_done: bool

    model_config = ConfigDict(from_attributes=True)
