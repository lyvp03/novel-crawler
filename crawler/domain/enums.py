from enum import Enum


class SourceSite(str, Enum):
    """Identifies which source site a story was crawled from."""
    SHU69 = "69shuba"
    SITU = "situ"        # 思兔文库 (sto55.com, sto9.com, etc.)
    SHUKU52 = "52shuku"  # 52书库
    TXT = "txt"          # TXT file download sources
    UNKNOWN = "unknown"


class StoryStatus(str, Enum):
    ONGOING = "ongoing"
    COMPLETED = "completed"

class ChapterStatus(str, Enum):
    PENDING = "pending"
    TRANSLATED = "translated"
    ERROR = "error"

class CrawlStatus(str, Enum):
    IDLE = "idle"
    RUNNING = "running"
    ERROR = "error"
    PAUSED = "paused"
