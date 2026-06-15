from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional


@dataclass
class ParsedStoryInfo:
    """Parsed story metadata from a story info page."""
    title_zh: str
    author: str
    genre: str
    status_raw: str  # "連載" or "完結"
    cover_url: Optional[str] = None
    description: Optional[str] = None
    latest_chapter_title: Optional[str] = None
    latest_chapter_url: Optional[str] = None
    chapter_list_url: Optional[str] = None


@dataclass
class ParsedChapter:
    """Parsed chapter link from a chapter list page."""
    title: str
    url: str
    chapter_no: int = 0  # Will be assigned by caller based on position


@dataclass
class ParsedChapterContent:
    """Parsed chapter content from a chapter content page."""
    title: str
    content: str  # Raw text content, paragraphs joined by \n
    prev_url: Optional[str] = None
    next_url: Optional[str] = None


@dataclass
class ParsedChapterListPage:
    """Result of parsing a single chapter list page (may have pagination)."""
    chapters: list  # list[ParsedChapter]
    next_page_url: Optional[str] = None
    total_pages: int = 1


@dataclass
class ParsedSearchResult:
    """A single search result from the search page."""
    title: str
    url: str
    author: Optional[str] = None
    genre: Optional[str] = None
    latest_chapter: Optional[str] = None


@dataclass
class ParsedHotStory:
    """A story from the homepage hot/featured section."""
    title: str
    url: str
    author: Optional[str] = None
    cover_url: Optional[str] = None
    description: Optional[str] = None


@dataclass
class ParsedGenreStory:
    """A story from genre listing or completed stories page."""
    title: str
    url: str
    author: Optional[str] = None
    genre: Optional[str] = None
    status_raw: Optional[str] = None  # "連載" or "完結"
    latest_chapter: Optional[str] = None
    description: Optional[str] = None


class BaseParser(ABC):
    """Abstract base class for site-specific HTML parsers.
    
    All parse methods accept raw HTML string and return parsed dataclasses.
    No HTTP logic here — fetching is handled externally.
    """

    @abstractmethod
    def parse_story_info(self, html: str) -> ParsedStoryInfo:
        """Parse story metadata from the story info page."""
        ...

    @abstractmethod
    def parse_chapter_list(self, html: str) -> ParsedChapterListPage:
        """Parse chapter links from a single chapter list page."""
        ...

    @abstractmethod
    def parse_chapter_content(self, html: str) -> ParsedChapterContent:
        """Parse chapter title and text content from a chapter page."""
        ...

    @abstractmethod
    def parse_search_results(self, html: str) -> list:
        """Parse search results. Returns list[ParsedSearchResult]."""
        ...

    @abstractmethod
    def parse_hot_stories(self, html: str) -> list:
        """Parse hot/featured stories from homepage. Returns list[ParsedHotStory]."""
        ...

    @abstractmethod
    def parse_genre_stories(self, html: str) -> list:
        """Parse stories from genre listing pages. Returns list[ParsedGenreStory]."""
        ...
