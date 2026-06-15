from typing import Optional
from pydantic import BaseModel, ConfigDict
from ..domain.enums import StoryStatus

class StorySearchResultDTO(BaseModel):
    title_zh: str
    author: Optional[str]
    genre: Optional[str]
    status: StoryStatus
    total_chapters: int
    description: Optional[str]
    source_url: str
    cover_url: Optional[str]
    already_translated_vi: bool = False

    model_config = ConfigDict(from_attributes=True)

class StoryCreateDTO(BaseModel):
    source_url: str
    status: StoryStatus

    model_config = ConfigDict(from_attributes=True)

class StoryDetailDTO(BaseModel):
    id: str
    title_zh: str
    title_vi: Optional[str]
    status: StoryStatus
    total_chapters: int
    crawled_chapters: int
    genre: Optional[str]
    author: Optional[str]

    model_config = ConfigDict(from_attributes=True)
