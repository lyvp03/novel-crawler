"""Parser for Situ (思兔文库) novel pages.

Situ sites (sto55.com, sto9.com, sto66.com, etc.) host clean-text
versions of novels that were OCR-decoded from Jinjiang's image-based
protection. Text quality is generally very high.

URL patterns:
    Book detail:     https://sto55.com/book/{id}/
    Chapter list:    https://sto55.com/book/{id}/  (same page, chapters listed)
    Chapter content: https://sto55.com/book/{id}/{chapter_id}.html
    Search:          https://sto55.com/search.html?searchkey={keyword}
"""
import re
from bs4 import BeautifulSoup, Tag
from typing import Optional

from crawler.utils.logger import get_logger
from .base_parser import (
    BaseParser,
    ParsedStoryInfo,
    ParsedChapter,
    ParsedChapterContent,
    ParsedChapterListPage,
    ParsedSearchResult,
    ParsedHotStory,
    ParsedGenreStory,
)

logger = get_logger(__name__)


class SituParser(BaseParser):
    """Parser for Situ (思兔文库) HTML pages.

    Situ sites use relatively simple HTML structure with clean text.
    Multiple mirror domains share the same layout.
    """

    def _make_soup(self, html: str) -> BeautifulSoup:
        return BeautifulSoup(html, "lxml")

    # ──────────────────────────────────────────────
    # Story Info
    # ──────────────────────────────────────────────

    def parse_story_info(self, html: str) -> ParsedStoryInfo:
        """Parse story metadata from book detail page.

        Situ book pages typically have:
        - Title in <h1> or .bookinfo h1
        - Author/status/genre in info section
        - Chapter list on the same page
        """
        soup = self._make_soup(html)

        # Title: try multiple selectors
        title_zh = ""
        for sel in ["h1", ".bookTitle", ".book-title", ".bookinfo h1"]:
            el = soup.select_one(sel)
            if el and el.text.strip():
                title_zh = el.text.strip()
                break

        if not title_zh:
            # Fallback: <title> tag
            title_tag = soup.find("title")
            if title_tag:
                title_zh = title_tag.text.split("-")[0].split("_")[0].strip()

        # Author: look for 作者 pattern
        author = self._extract_meta_field(soup, "作者")
        # Genre
        genre = self._extract_meta_field(soup, "分类") or self._extract_meta_field(soup, "类型")
        # Status
        status_raw = "連載"
        status_text = self._extract_meta_field(soup, "状态") or self._extract_meta_field(soup, "狀態")
        if status_text and ("完" in status_text or "结" in status_text or "結" in status_text):
            status_raw = "完結"

        # Cover image
        cover_url = None
        for sel in [".bookimg img", ".book-cover img", ".cover img", "img.cover"]:
            img = soup.select_one(sel)
            if img and img.get("src"):
                cover_url = img["src"]
                if cover_url.startswith("//"):
                    cover_url = "https:" + cover_url
                break

        # Description
        description = None
        for sel in [".intro", ".book-intro", ".description", "#intro"]:
            desc_el = soup.select_one(sel)
            if desc_el and desc_el.text.strip():
                description = desc_el.text.strip()
                break

        return ParsedStoryInfo(
            title_zh=title_zh,
            author=author or "Unknown",
            genre=genre or "",
            status_raw=status_raw,
            cover_url=cover_url,
            description=description,
        )

    def _extract_meta_field(self, soup: BeautifulSoup, label: str) -> Optional[str]:
        """Extract a metadata field by searching for label text."""
        # Strategy 1: Look in structured info sections
        for container_sel in [".bookinfo", ".book-info", ".info", ".detail"]:
            container = soup.select_one(container_sel)
            if not container:
                continue
            for el in container.find_all(["p", "span", "div", "li", "a"]):
                text = el.get_text()
                if label in text:
                    # Try to get value after colon
                    match = re.search(rf"{label}[：:]\s*(.+?)(?:\s*$)", text)
                    if match:
                        return match.group(1).strip()
                    # Try to get linked value
                    a_tag = el.find("a")
                    if a_tag:
                        return a_tag.text.strip()

        # Strategy 2: Search entire page for the pattern
        for el in soup.find_all(["p", "span", "div", "li"]):
            text = el.get_text()
            if label in text:
                match = re.search(rf"{label}[：:]\s*(.+?)(?:\s|/|$)", text)
                if match:
                    return match.group(1).strip()

        return None

    # ──────────────────────────────────────────────
    # Chapter List
    # ──────────────────────────────────────────────

    def parse_chapter_list(self, html: str) -> ParsedChapterListPage:
        """Parse chapter links from book detail or chapter list page.

        Situ sites typically list all chapters on the book page
        in a <ul> or <div> with links to individual chapter pages.
        """
        soup = self._make_soup(html)
        chapters: list[ParsedChapter] = []

        # Try various selectors for chapter list containers
        chapter_links = []
        for sel in [
            ".chapters a",
            ".chapter-list a",
            ".listmain a",
            "#chapterlist a",
            ".book-chapter a",
            "ul.cf li a",
            ".volume-list a",
            "#list a",
            ".mulu a",
        ]:
            chapter_links = soup.select(sel)
            if chapter_links:
                break

        # Fallback: find all links that look like chapter links
        if not chapter_links:
            for a in soup.find_all("a", href=True):
                href = a.get("href", "")
                # Chapter URLs typically end with .html or contain /read/
                if re.search(r"/\d+\.html$", href) or "/read/" in href:
                    text = a.text.strip()
                    if text and len(text) > 1:
                        chapter_links.append(a)

        for a in chapter_links:
            title = a.text.strip()
            url = a.get("href", "")
            if title and url and len(title) > 1:
                # Filter out navigation links
                if any(skip in title for skip in ["上一页", "下一页", "返回", "目录"]):
                    continue
                chapters.append(ParsedChapter(title=title, url=url))

        # Pagination
        next_page_url = None
        for sel in [".next a", "a.next", "#next", ".pagination a:last-child"]:
            next_el = soup.select_one(sel)
            if next_el and next_el.get("href"):
                href = next_el.get("href", "")
                if href and href != "#":
                    next_page_url = href
                    break

        return ParsedChapterListPage(
            chapters=chapters,
            next_page_url=next_page_url,
            total_pages=1,
        )

    # ──────────────────────────────────────────────
    # Chapter Content
    # ──────────────────────────────────────────────

    def parse_chapter_content(self, html: str) -> ParsedChapterContent:
        """Parse chapter text from a chapter page.

        Situ chapters have clean text in a main content div.
        Much simpler than 69shuba — no image-based protection.
        """
        soup = self._make_soup(html)

        # Title
        title = ""
        for sel in ["h1", ".chapter-title", ".title", "#nr_title"]:
            el = soup.select_one(sel)
            if el and el.text.strip():
                title = el.text.strip()
                break

        # Content: try multiple selectors
        content = ""
        content_div = None
        for sel in [
            ".readcotent",
            ".readcontent",
            "#content",
            ".chapter-content",
            ".read-content",
            "#BookText",
            "#htmlContent",
            ".novel-content",
            "#nr1",
            ".content",
        ]:
            content_div = soup.select_one(sel)
            if content_div and len(content_div.get_text(strip=True)) > 50:
                break
            content_div = None

        if content_div:
            # Remove script/style/ad elements
            for tag in content_div.find_all(["script", "style"]):
                tag.decompose()
            for ad in content_div.select(".ad, .ads, .reader-ad"):
                ad.decompose()

            # Extract text
            paragraphs = []
            p_tags = content_div.find_all("p")
            if p_tags:
                for p in p_tags:
                    text = p.get_text().strip()
                    if text:
                        paragraphs.append(text)
            else:
                # Fallback: split by <br> or get all text
                raw_text = content_div.get_text("\n")
                for line in raw_text.split("\n"):
                    line = line.strip()
                    if line:
                        paragraphs.append(line)

            content = "\n".join(paragraphs)

        # Navigation
        prev_url = None
        next_url = None
        for sel in ["a.prev", "#prev_url", "#pb_prev", "a:contains('上一章')"]:
            el = soup.select_one(sel)
            if el and el.get("href"):
                prev_url = el["href"]
                break
        for sel in ["a.next", "#next_url", "#pb_next", "a:contains('下一章')"]:
            el = soup.select_one(sel)
            if el and el.get("href"):
                next_url = el["href"]
                break

        return ParsedChapterContent(
            title=title,
            content=content,
            prev_url=prev_url,
            next_url=next_url,
        )

    # ──────────────────────────────────────────────
    # Search Results
    # ──────────────────────────────────────────────

    def parse_search_results(self, html: str) -> list[ParsedSearchResult]:
        """Parse search results from Situ search page."""
        soup = self._make_soup(html)
        results: list[ParsedSearchResult] = []

        # Try various search result selectors
        for item in soup.select(".result-item, .search-item, .bookbox, .novelslist li"):
            a_tag = item.select_one("a")
            if not a_tag:
                continue
            title = a_tag.text.strip()
            url = a_tag.get("href", "")

            author = None
            for span in item.find_all(["span", "p"]):
                text = span.get_text()
                if "作者" in text:
                    match = re.search(r"作者[：:]\s*(.+?)(?:\s|$)", text)
                    if match:
                        author = match.group(1).strip()

            if title and url:
                results.append(ParsedSearchResult(
                    title=title,
                    url=url,
                    author=author,
                ))

        # Fallback: simpler list format
        if not results:
            for li in soup.select("ul li"):
                a_tag = li.select_one("a[href]")
                if not a_tag:
                    continue
                href = a_tag.get("href", "")
                title = a_tag.text.strip()
                if title and href and "/book/" in href:
                    results.append(ParsedSearchResult(
                        title=title,
                        url=href,
                    ))

        return results

    # ──────────────────────────────────────────────
    # Hot Stories (minimal — Situ doesn't have a traditional hot list)
    # ──────────────────────────────────────────────

    def parse_hot_stories(self, html: str) -> list[ParsedHotStory]:
        """Parse featured/recommended stories from Situ homepage."""
        soup = self._make_soup(html)
        stories: list[ParsedHotStory] = []

        for a_tag in soup.select(".hot a, .recommend a, .top-list a"):
            title = a_tag.text.strip()
            url = a_tag.get("href", "")
            if title and url and "/book/" in url:
                stories.append(ParsedHotStory(title=title, url=url))

        return stories

    def parse_genre_stories(self, html: str) -> list[ParsedGenreStory]:
        """Parse stories from genre listing pages."""
        soup = self._make_soup(html)
        stories: list[ParsedGenreStory] = []

        for item in soup.select(".novelslist li, .bookbox, .list-item"):
            a_tag = item.select_one("a")
            if not a_tag:
                continue
            title = a_tag.text.strip()
            url = a_tag.get("href", "")

            author = None
            for span in item.find_all(["span", "p"]):
                text = span.get_text()
                if "作者" in text:
                    match = re.search(r"作者[：:]\s*(.+?)(?:\s|$)", text)
                    if match:
                        author = match.group(1).strip()

            if title and url:
                stories.append(ParsedGenreStory(
                    title=title,
                    url=url,
                    author=author,
                ))

        return stories
