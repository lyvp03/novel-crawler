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


class Shu69Parser(BaseParser):
    """Parser for 69shuba.tw HTML pages.
    
    Uses BeautifulSoup4 with lxml for fast parsing.
    All selectors are verified against real HTML as of 2026-05.
    """

    def _make_soup(self, html: str) -> BeautifulSoup:
        """Create a BeautifulSoup object from raw HTML."""
        return BeautifulSoup(html, "lxml")

    # ──────────────────────────────────────────────
    # Story Info — /book/{id}/
    # ──────────────────────────────────────────────

    def parse_story_info(self, html: str) -> ParsedStoryInfo:
        """Parse story metadata from /book/{id}/ page.
        
        Primary selectors with OG meta fallbacks.
        """
        soup = self._make_soup(html)

        # Title: .bookinfo h1
        title_el = soup.select_one(".bookinfo h1")
        title_zh = title_el.text.strip() if title_el else self._og_meta(soup, "og:novel:book_name", "")

        # Author: .bookinfo .info p containing "作者：" → a tag inside
        author = self._extract_info_field(soup, "作者")
        if not author:
            author = self._og_meta(soup, "og:novel:author", "Unknown")

        # Genre: .bookinfo .info p containing "類別：" → a tag inside
        genre = self._extract_info_field(soup, "類別")
        if not genre:
            genre = self._og_meta(soup, "og:novel:category", "")

        # Status: .bookinfo .info p containing "狀態：" → text 連載/完結
        status_raw = self._extract_status(soup)
        if not status_raw:
            status_raw = self._og_meta(soup, "og:novel:status", "連載")

        # Cover: .bookinfo img[src]
        cover_url = None
        cover_el = soup.select_one(".bookinfo img[src]")
        if cover_el:
            cover_url = cover_el.get("src", "")
            if cover_url and cover_url.startswith("//"):
                cover_url = "https:" + cover_url

        # Description: .intro p
        desc_el = soup.select_one(".intro p")
        description = desc_el.text.strip() if desc_el else None

        # Latest chapter: #lastchapter-row a
        latest_ch_title = None
        latest_ch_url = None
        latest_el = soup.select_one("#lastchapter-row a")
        if latest_el:
            latest_ch_title = latest_el.text.strip()
            latest_ch_url = latest_el.get("href")

        # Chapter list link: .book-op a[href*="indexlist"]
        ch_list_url = None
        ch_list_el = soup.select_one('.book-op a[href*="indexlist"]')
        if ch_list_el:
            ch_list_url = ch_list_el.get("href")

        return ParsedStoryInfo(
            title_zh=title_zh,
            author=author,
            genre=genre,
            status_raw=status_raw,
            cover_url=cover_url,
            description=description,
            latest_chapter_title=latest_ch_title,
            latest_chapter_url=latest_ch_url,
            chapter_list_url=ch_list_url,
        )

    def _extract_info_field(self, soup: BeautifulSoup, label: str) -> Optional[str]:
        """Extract a field from .bookinfo .info p tags by label prefix (e.g. '作者')."""
        info_div = soup.select_one(".bookinfo .info")
        if not info_div:
            return None
        for p in info_div.find_all("p"):
            text = p.get_text()
            if label in text:
                # Try to get the <a> tag inside
                a_tag = p.find("a")
                if a_tag:
                    return a_tag.text.strip()
                # Fallback: extract text after the label
                match = re.search(rf"{label}[：:]\s*(.+)", text)
                if match:
                    return match.group(1).strip()
        return None

    def _extract_status(self, soup: BeautifulSoup) -> Optional[str]:
        """Extract status (連載/完結) from the info section."""
        info_div = soup.select_one(".bookinfo .info")
        if not info_div:
            return None
        for p in info_div.find_all("p"):
            text = p.get_text()
            if "狀態" in text:
                if "完結" in text:
                    return "完結"
                elif "連載" in text:
                    return "連載"
        return None

    def _og_meta(self, soup: BeautifulSoup, prop: str, default: str) -> str:
        """Get content from an OG meta tag."""
        meta = soup.find("meta", property=prop)
        if meta and meta.get("content"):
            return meta["content"].strip()
        return default

    # ──────────────────────────────────────────────
    # Chapter List — /indexlist/{id}/ (+ pagination)
    # ──────────────────────────────────────────────

    def parse_chapter_list(self, html: str) -> ParsedChapterListPage:
        """Parse chapter links from /indexlist/{id}/ page.
        
        Handles both normal <a> links and protected <span> chapters.
        Detects pagination via #index-next-top and #indexselect-top option.
        """
        soup = self._make_soup(html)
        chapters: list[ParsedChapter] = []

        chapter_list = soup.select(".last9 li")
        for li in chapter_list:
            # Skip title rows and "more" rows
            if "title" in li.get("class", []) or "more" in li.get("class", []):
                continue

            # Try normal <a> link first
            a_tag = li.select_one('a[href*="/read/"]')
            if a_tag:
                url = a_tag.get("href", "")
                title = a_tag.text.strip()
                chapters.append(ParsedChapter(title=title, url=url))
                continue

            # Try protected chapter <span>
            span = li.select_one("span.protected-chapter-link")
            if span:
                url = span.get("data-cid-url", "")
                title = span.text.strip()
                chapters.append(ParsedChapter(title=title, url=url))
                continue

        # Pagination: next page
        next_page_url = None
        next_btn = soup.select_one("#index-next-top[href]")
        if next_btn:
            href = next_btn.get("href", "")
            # Verify it's not a disabled button
            if href and "disabled" not in next_btn.get("class", []):
                next_page_url = href

        # Total pages from select options
        total_pages = 1
        select = soup.select_one("#indexselect-top")
        if select:
            options = select.find_all("option")
            total_pages = max(len(options), 1)

        return ParsedChapterListPage(
            chapters=chapters,
            next_page_url=next_page_url,
            total_pages=total_pages,
        )

    # ──────────────────────────────────────────────
    # Chapter Content — /read/{book_id}/{chapter_id}
    # ──────────────────────────────────────────────

    def parse_chapter_content(self, html: str) -> ParsedChapterContent:
        """Parse chapter text from /read/{book_id}/{chapter_id} page.
        
        Removes ads (.reader-ad) and scripts, extracts <p> texts.
        """
        soup = self._make_soup(html)

        # Title: h1.nr_title or #nr_title
        title_el = soup.select_one("h1.nr_title") or soup.select_one("#nr_title")
        title = title_el.text.strip() if title_el else ""
        # Clean up pagination suffix like "(1 / 1)"
        title = re.sub(r"\s*\(\d+\s*/\s*\d+\)\s*$", "", title)

        # Content: #nr1
        content_div = soup.select_one("#nr1")
        content = ""
        if content_div:
            # Remove ad divs and script tags
            for ad in content_div.select(".reader-ad"):
                ad.decompose()
            for script in content_div.find_all("script"):
                script.decompose()

            # Extract all <p> text
            paragraphs = []
            for p in content_div.find_all("p"):
                text = p.get_text().strip()
                if text:
                    paragraphs.append(text)
            content = "\n".join(paragraphs)

        # Navigation links
        prev_url = None
        next_url = None
        prev_el = soup.select_one("#pb_prev[href]")
        if prev_el:
            prev_url = prev_el.get("href")
        next_el = soup.select_one("#pb_next[href]")
        if next_el:
            next_url = next_el.get("href")

        return ParsedChapterContent(
            title=title,
            content=content,
            prev_url=prev_url,
            next_url=next_url,
        )

    # ──────────────────────────────────────────────
    # Search Results — POST /search/
    # ──────────────────────────────────────────────

    def parse_search_results(self, html: str) -> list[ParsedSearchResult]:
        """Parse search results page.

        69shuba search results use `<table class="list-item">` elements.
        Each contains:
        - `a[href^=/book/]` → title + URL
        - `span.mr15` with "作者:" → author name
        - Description text in `.fs12.gray` span
        """
        soup = self._make_soup(html)
        results: list[ParsedSearchResult] = []

        # Primary: table.list-item (current 69shuba layout)
        for item in soup.select("table.list-item, .list-item"):
            # Find book link WITH text (skip image-only links)
            title = ""
            url = ""
            for a in item.select('a[href*="/book/"]'):
                text = a.get_text(strip=True)
                if text and not a.find("img"):
                    title = text
                    url = a.get("href", "")
                    break
                elif text and not title:
                    title = text
                    url = a.get("href", "")

            if not title or not url:
                continue

            # Extract author from "作者:xxx" span
            author = None
            author_span = item.select_one("span.mr15")
            if author_span:
                author_text = author_span.get_text().strip()
                if "作者" in author_text:
                    author = (
                        author_text
                        .replace("作者：", "")
                        .replace("作者:", "")
                        .strip()
                    )

            # If no span.mr15, try any span with 作者
            if not author:
                for span in item.find_all("span"):
                    text = span.get_text().strip()
                    if "作者" in text:
                        author = (
                            text.replace("作者：", "")
                            .replace("作者:", "")
                            .strip()
                        )
                        break

            results.append(ParsedSearchResult(
                title=title,
                url=url,
                author=author,
            ))

        # Fallback: old .newbox ul li layout
        if not results:
            for li in soup.select(".newbox ul li"):
                a_tag = li.select_one("a")
                if not a_tag:
                    continue
                title = a_tag.text.strip()
                url = a_tag.get("href", "")
                author = None
                for span in li.find_all("span"):
                    text = span.get_text()
                    if "作者" in text:
                        author = (
                            text.replace("作者：", "")
                            .replace("作者:", "")
                            .strip()
                        )
                        break
                results.append(ParsedSearchResult(
                    title=title, url=url, author=author,
                ))

        return results

    # ──────────────────────────────────────────────
    # Homepage — Hot Stories
    # ──────────────────────────────────────────────

    def parse_hot_stories(self, html: str) -> list[ParsedHotStory]:
        """Parse hot/featured stories from the homepage.
        
        Looks for div.s_m sections containing 熱門書籍 or 重磅推薦.
        """
        soup = self._make_soup(html)
        hot_stories: list[ParsedHotStory] = []

        # Find all section containers
        for section in soup.select("div.s_m"):
            header = section.select_one("p.c_big_border")
            if not header:
                continue
            header_text = header.get_text()
            if "熱門書籍" not in header_text and "重磅推薦" not in header_text:
                continue

            # Top featured story with cover
            top = section.select_one(".sort_top")
            if top:
                title_a = top.select_one("a.s_title")
                if title_a:
                    story = ParsedHotStory(
                        title=title_a.text.strip(),
                        url=title_a.get("href", ""),
                    )
                    # Cover image
                    img = top.select_one("img[src]")
                    if img:
                        src = img.get("src", "")
                        story.cover_url = ("https:" + src) if src.startswith("//") else src
                    # Description
                    desc_a = top.select_one("a.s_intro")
                    if desc_a:
                        story.description = desc_a.text.strip()
                    hot_stories.append(story)

            # List stories
            for a_tag in section.select(".s_list a"):
                text = a_tag.text.strip()
                url = a_tag.get("href", "")
                # Text format: "author：《title》" — parse it
                title = text
                author = None
                match = re.search(r"[：:]《(.+?)》", text)
                if match:
                    title = match.group(1)
                    author = text[:text.index("：")].strip() if "：" in text else None
                hot_stories.append(ParsedHotStory(
                    title=title,
                    url=url,
                    author=author,
                ))

        return hot_stories

    # ──────────────────────────────────────────────
    # Genre / Completed Listing — /fenlei/{genre}/{page}/ or /quanben/fenlei/
    # ──────────────────────────────────────────────

    def parse_genre_stories(self, html: str) -> list[ParsedGenreStory]:
        """Parse stories from genre listing / completed stories pages.

        These pages share a similar table/list layout with story links,
        author, genre, status, and latest chapter info.
        Works for both /fenlei/{genre}/{page}/ and /quanben/fenlei/.
        """
        soup = self._make_soup(html)
        stories: list[ParsedGenreStory] = []

        # Genre pages use div.newbox ul li with story links
        for li in soup.select(".newbox ul li"):
            a_tag = li.select_one("a")
            if not a_tag:
                continue

            title = a_tag.text.strip()
            url = a_tag.get("href", "")
            if not title or not url:
                continue

            author = None
            genre = None
            status_raw = None
            latest_chapter = None

            # Extract metadata from spans
            spans = li.find_all("span")
            for span in spans:
                text = span.get_text().strip()
                if "作者" in text:
                    # Author field
                    parts = text.replace("作者：", "").replace("作者:", "").strip()
                    author = parts if parts else None
                elif "完結" in text or "完结" in text:
                    status_raw = "完結"
                elif "連載" in text or "连载" in text:
                    status_raw = "連載"
                elif "章" in text and len(text) < 50:
                    latest_chapter = text

            # Try extracting author from text patterns
            if not author:
                full_text = li.get_text()
                author_match = re.search(r"作者[：:]\s*(.+?)(?:\s|/| )", full_text)
                if author_match:
                    author = author_match.group(1).strip()

            stories.append(ParsedGenreStory(
                title=title,
                url=url,
                author=author,
                genre=genre,
                status_raw=status_raw,
                latest_chapter=latest_chapter,
            ))

        # Also try table-based layout (some pages use tables)
        if not stories:
            for tr in soup.select("table tr"):
                tds = tr.find_all("td")
                if len(tds) < 2:
                    continue
                a_tag = tds[0].select_one("a")
                if not a_tag:
                    continue

                title = a_tag.text.strip()
                url = a_tag.get("href", "")
                author = tds[1].text.strip() if len(tds) > 1 else None
                latest_chapter = tds[2].text.strip() if len(tds) > 2 else None

                stories.append(ParsedGenreStory(
                    title=title,
                    url=url,
                    author=author,
                    latest_chapter=latest_chapter,
                ))

        return stories
