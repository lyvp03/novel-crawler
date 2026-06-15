"""Discovery service — find, search, and browse stories.

Provides multiple discovery methods:
- Search by keyword (single source or multi-source)
- Browse hot/trending stories
- Browse by genre
- Browse completed stories
- Check if a story already has a Vietnamese translation
- Multi-source search via Google aggregator (NEW)
"""
import re
from typing import Optional

from rapidfuzz import fuzz

from crawler import config
from crawler.infrastructure.http.fetcher import fetch, post_fetch
from crawler.infrastructure.parsers.shu69_parser import Shu69Parser
from crawler.infrastructure.parsers.base_parser import (
    ParsedSearchResult,
    ParsedHotStory,
    ParsedGenreStory,
    ParsedStoryInfo,
)
from crawler.infrastructure.translator.translate import translate_zh_to_vi, is_chinese
from crawler.infrastructure.parsers.shuku52_parser import Shuku52Parser
from crawler.services.search_aggregator import (
    find_novel_sources,
    AggregatedResult,
)
from crawler.utils.logger import get_logger

logger = get_logger(__name__)

_parser = Shu69Parser()
_shuku52_parser = Shuku52Parser()

# Genre key → Chinese name mapping
GENRES = {
    "xuanhuan": "玄幻",
    "wuxia": "仙俠",
    "dushi": "都市",
    "lishi": "歷史",
    "youxi": "遊戲",
    "kehu": "科幻",
    "yanqing": "言情",
    "tongren": "同人",
}

# Max results to return per discovery call
MAX_RESULTS = 10


def _normalize_url(url: str) -> str:
    """Ensure URL is fully qualified."""
    if url.startswith("http"):
        return url
    base = config.SHU69_BASE_URL.rstrip("/")
    if url.startswith("//"):
        return "https:" + url
    return base + url


async def search_stories(
    query: str,
    max_results: int = MAX_RESULTS,
) -> list[ParsedSearchResult]:
    """Search for stories by keyword on 69shuba.

    Uses POST /search/ with the query as searchkey.

    Args:
        query: Search keyword (Chinese or Vietnamese)
        max_results: Maximum number of results to return

    Returns:
        List of search results with title, url, author
    """
    logger.info(f"Searching stories: '{query}'")

    search_url = f"{config.SHU69_BASE_URL}/search/"
    data = {
        "searchkey": query,
        "searchtype": "all",
    }

    html = await post_fetch(search_url, data)
    results = _parser.parse_search_results(html)

    # Normalize URLs
    for r in results:
        r.url = _normalize_url(r.url)

    limited = results[:max_results]
    logger.info(f"Found {len(results)} results, returning {len(limited)}")
    return limited


async def get_hot_stories(
    max_results: int = MAX_RESULTS,
) -> list[ParsedHotStory]:
    """Get hot/trending stories from the 69shuba homepage.

    Parses the 熱門書籍 (Hot Books) and 重磅推薦 (Featured) sections.

    Returns:
        List of hot stories with title, url, author, cover, description
    """
    logger.info("Fetching hot stories from homepage")

    html = await fetch(config.SHU69_BASE_URL)
    stories = _parser.parse_hot_stories(html)

    # Normalize URLs and deduplicate by title
    seen_titles: set[str] = set()
    unique: list[ParsedHotStory] = []
    for s in stories:
        s.url = _normalize_url(s.url)
        if s.title not in seen_titles:
            seen_titles.add(s.title)
            unique.append(s)

    limited = unique[:max_results]
    logger.info(f"Found {len(unique)} hot stories, returning {len(limited)}")
    return limited


async def get_genre_stories(
    genre_key: str,
    page: int = 1,
    max_results: int = MAX_RESULTS,
) -> list[ParsedGenreStory]:
    """Get stories for a specific genre from /fenlei/{genre}/{page}/.

    Args:
        genre_key: Genre key (e.g. 'xuanhuan', 'yanqing', 'dushi')
        page: Page number (1-based)
        max_results: Maximum number of results to return

    Returns:
        List of stories with title, url, author, status
    """
    if genre_key not in GENRES:
        logger.warning(f"Unknown genre key: {genre_key}")
        # Try it anyway — might be a valid URL slug
    genre_name = GENRES.get(genre_key, genre_key)

    base = config.SHU69_BASE_URL.rstrip("/")
    url = f"{base}/fenlei/{genre_key}/{page}/"

    logger.info(f"Fetching genre stories: {genre_name} ({genre_key}), page {page}")
    html = await fetch(url)
    stories = _parser.parse_genre_stories(html)

    # Set genre for all results
    for s in stories:
        s.url = _normalize_url(s.url)
        if not s.genre:
            s.genre = genre_name

    limited = stories[:max_results]
    logger.info(f"Found {len(stories)} stories in {genre_name}, returning {len(limited)}")
    return limited


async def get_completed_stories(
    genre_key: Optional[str] = None,
    max_results: int = MAX_RESULTS,
) -> list[ParsedGenreStory]:
    """Get completed stories from /quanben/fenlei/.

    Args:
        genre_key: Optional genre filter (e.g. 'xuanhuan')
        max_results: Maximum number of results

    Returns:
        List of completed stories
    """
    base = config.SHU69_BASE_URL.rstrip("/")

    if genre_key:
        url = f"{base}/quanben/fenlei/{genre_key}/"
        genre_name = GENRES.get(genre_key, genre_key)
        logger.info(f"Fetching completed stories: genre={genre_name}")
    else:
        url = f"{base}/quanben/fenlei/"
        logger.info("Fetching all completed stories")

    html = await fetch(url)
    stories = _parser.parse_genre_stories(html)

    # Mark all as completed and normalize URLs
    for s in stories:
        s.url = _normalize_url(s.url)
        s.status_raw = "完結"

    limited = stories[:max_results]
    logger.info(f"Found {len(stories)} completed stories, returning {len(limited)}")
    return limited


async def get_story_detail(
    source_url: str,
) -> ParsedStoryInfo:
    """Get detailed info for a specific story by URL.

    Useful for showing story details before starting a crawl.

    Returns:
        ParsedStoryInfo with title, author, genre, status, cover, description
    """
    url = _normalize_url(source_url)
    logger.info(f"Fetching story detail: {url}")

    html = await fetch(url)
    info = _parser.parse_story_info(html)
    return info


async def check_already_translated(title_zh: str) -> bool:
    """Check if a Chinese story already has a Vietnamese translation.

    Uses Google Search to look for the translated title on popular
    Vietnamese novel sites (tangthuvien.vn, truyenfull.vn).
    Uses rapidfuzz for fuzzy title matching (threshold: 85%).

    Args:
        title_zh: Chinese title of the story

    Returns:
        True if a likely translation exists, False otherwise
    """
    logger.info(f"Checking if '{title_zh}' is already translated to Vietnamese")

    # Step 1: Translate title to Vietnamese
    try:
        title_vi = await translate_zh_to_vi(title_zh)
    except Exception as e:
        logger.warning(f"Translation failed for '{title_zh}': {e}")
        return False

    if not title_vi or title_vi == title_zh:
        logger.warning(f"Could not translate title: {title_zh}")
        return False

    logger.info(f"Translated title: {title_zh} -> {title_vi}")

    # Step 2: Google Search for the Vietnamese title on VN novel sites
    search_query = f'"{title_vi}" site:tangthuvien.vn OR site:truyenfull.vn'

    try:
        google_url = f"https://www.google.com/search?q={search_query}&num=5&hl=vi"
        html = await fetch(google_url)

        # Step 3: Check if any results match the title
        # Google results contain the search result titles
        # Use rapidfuzz to check similarity
        if _check_title_in_search_results(html, title_vi):
            logger.info(f"Found existing VN translation for: {title_zh}")
            return True

    except Exception as e:
        logger.warning(f"Google search failed: {e}")
        # Don't block the flow — just return False

    logger.info(f"No VN translation found for: {title_zh}")
    return False


def _check_title_in_search_results(html: str, title_vi: str) -> bool:
    """Check if the Vietnamese title appears in Google search results."""
    # Look for the title in the HTML (even without parsing)
    # Google results contain titles in <h3> tags
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(html, "lxml")

    for h3 in soup.find_all("h3"):
        result_title = h3.get_text().strip()
        # Fuzzy match — 85% threshold
        ratio = fuzz.ratio(title_vi.lower(), result_title.lower())
        partial = fuzz.partial_ratio(title_vi.lower(), result_title.lower())

        if ratio >= 85 or partial >= 90:
            logger.info(
                f"Title match found: '{result_title}' "
                f"(ratio={ratio}, partial={partial})"
            )
            return True

    return False


# ──────────────────────────────────────────────
# Multi-Source Search (NEW)
# ──────────────────────────────────────────────

async def search_stories_multi(
    title_zh: str,
    author_zh: Optional[str] = None,
    search_situ: bool = True,
    search_69shuba: bool = True,
    search_txt: bool = True,
) -> AggregatedResult:
    """Search for a novel across multiple sources via Google.

    This is the recommended search method — it uses Google/DuckDuckGo
    to find the novel on Situ (思兔), 69shuba, and TXT download sources.
    Much more reliable than direct site search (avoids CF issues).

    Priority: Situ first (cleaner text), then 69shuba, then TXT.

    Args:
        title_zh: Chinese title of the novel
        author_zh: Chinese author name (optional, improves accuracy)
        search_situ: Whether to search Situ mirrors
        search_69shuba: Whether to search 69shuba
        search_txt: Whether to search for TXT downloads

    Returns:
        AggregatedResult with ranked sources from all sites
    """
    logger.info(
        f"Multi-source search: '{title_zh}' "
        f"(situ={search_situ}, 69shuba={search_69shuba}, txt={search_txt})"
    )
    return await find_novel_sources(
        title_zh=title_zh,
        author_zh=author_zh,
        search_situ=search_situ,
        search_69shuba=search_69shuba,
        search_txt=search_txt,
    )


from dataclasses import dataclass

@dataclass
class EnrichedSearchResult:
    """A search result enriched with chapter count and translated metadata."""
    source_site: str
    url: str
    title_zh: str
    author: str
    title_vi: str = ""
    description_vi: str = ""
    status_vi: str = ""
    total_chapters: int = 0


async def search_and_translate_metadata(query: str) -> list[EnrichedSearchResult]:
    """Native multi-source search + metadata translation for Telegram Bot.
    
    1. Searches natively on 69shuba and 52shuku.
    2. Fetches detail page for the top result of each to get total chapters.
    3. Translates metadata to Vietnamese.
    """
    logger.info(f"Multi-source native search + translation for: '{query}'")
    results: list[EnrichedSearchResult] = []

    # --- 1. Search 69shuba ---
    try:
        search_url_69 = f"{config.SHU69_BASE_URL}/search/"
        html_69 = await post_fetch(search_url_69, {"searchkey": query, "searchtype": "all"})
        r69_list = _parser.parse_search_results(html_69)
        if r69_list:
            top_69 = r69_list[0]
            top_69.url = _normalize_url(top_69.url)
            
            # Fetch detail to get description and status
            detail_html = await fetch(top_69.url)
            info = _parser.parse_story_info(detail_html)
            
            # Fetch chapter list to get total chapters
            from crawler.services.crawl_service import fetch_all_chapters
            chapters = await fetch_all_chapters(top_69.url)
            total_chapters = len(chapters)
            
            # Translate metadata
            title_vi = await translate_zh_to_vi(info.title_zh or top_69.title)
            desc_vi = await translate_zh_to_vi(info.description or "")
            status_vi = "Hoàn thành" if info.status_raw and "完" in info.status_raw else "Đang ra"
            
            results.append(EnrichedSearchResult(
                source_site="69shuba",
                url=top_69.url,
                title_zh=info.title_zh or top_69.title,
                author=top_69.author,
                title_vi=title_vi,
                description_vi=desc_vi,
                status_vi=status_vi,
                total_chapters=total_chapters,
            ))
    except Exception as e:
        logger.error(f"69shuba native search failed: {e}")

    # --- 2. Search 52shuku ---
    try:
        import urllib.parse
        search_url_52 = f"https://www.52shuku.net/so/search.php?q={urllib.parse.quote(query)}"
        html_52 = await fetch(search_url_52)
        r52_list = _shuku52_parser.parse_search_results(html_52)
        
        if r52_list:
            top_52 = r52_list[0]
            # Ensure absolute URL
            if not top_52.url.startswith("http"):
                top_52.url = "https://www.52shuku.net" + top_52.url
                
            # Fetch detail
            detail_html = await fetch(top_52.url)
            info = _shuku52_parser.parse_story_info(detail_html)
            
            # Fetch chapter list
            from crawler.services.crawl_service import fetch_all_chapters
            chapters = await fetch_all_chapters(top_52.url)
            total_chapters = len(chapters)
            
            title_vi = await translate_zh_to_vi(info.title_zh or top_52.title)
            desc_vi = await translate_zh_to_vi(info.description or "")
            status_vi = "Hoàn thành" if info.status_raw and "完" in info.status_raw else "Đang ra"
            
            results.append(EnrichedSearchResult(
                source_site="52shuku",
                url=top_52.url,
                title_zh=info.title_zh or top_52.title,
                author=top_52.author,
                title_vi=title_vi,
                description_vi=desc_vi,
                status_vi=status_vi,
                total_chapters=total_chapters,
            ))
    except Exception as e:
        logger.error(f"52shuku native search failed: {e}")

    return results
