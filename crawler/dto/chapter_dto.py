from pydantic import BaseModel, ConfigDict
from ..domain.enums import ChapterStatus

class ChapterRawDTO(BaseModel):
    chapter_no: int
    title_zh: str
    content_zh: str
    source_url: str

    model_config = ConfigDict(from_attributes=True)

class ChapterCreateDTO(BaseModel):
    story_id: str
    chapter_no: int
    title_zh: str
    content_zh: str
    source_url: str
    status: ChapterStatus = ChapterStatus.PENDING

    model_config = ConfigDict(from_attributes=True)
