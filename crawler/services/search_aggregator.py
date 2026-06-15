"""Search aggregator — find novel URLs across multiple sources.

Uses DuckDuckGo search (via duckduckgo_search library) to find novels
on pirate/mirror sites that host clean text versions.

Strategy:
1. DDG search "{title} {author} 思兔" → find Situ/mirror URLs
2. DDG search "{title} {author} 全文阅读" → find other reader sites
3. DDG search "{title} txt 下载" → find TXT download links
4. Return ranked list of found sources

This ensures the system never "dies" when a single source goes down.
"""
import re
import warnings
from dataclasses import dataclass, field
from typing import Optional
from urllib.parse import urlparse

from duckduckgo_search import DDGS

from crawler import config
from crawler.domain.enums import SourceSite
from crawler.utils.logger import get_logger

logger = get_logger(__name__)

# Suppress the rename warning from duckduckgo_search
warnings.filterwarnings("ignore", message=".*renamed to.*ddgs.*", category=RuntimeWarning)

# Known novel site domains → SourceSite mapping
# Sites that host clean-text novels (pirate/mirror)
_NOVEL_SITE_DOMAINS: dict[str, SourceSite] = {
    # Situ (思兔文库) mirrors
    "sto55.com": SourceSite.SITU,
    "sto9.com": SourceSite.SITU,
    "sto66.com": SourceSite.SITU,
    # 69shuba
    "69shuba.tw": SourceSite.SHU69,
    "69shuba.com": SourceSite.SHU69,
    "69shu.com": SourceSite.SHU69,
}

# Domains with clean-text novel content (will be treated as SITU type)
_PIRATE_READER_DOMAINS = [
    "zhenhunxiaoshuo.com",   # 镇魂小说网
    "xfxs1.com",             # 先锋小说网
    "qu-la.com",             # 笔趣阁
    "bqg70.com",
    "ibiquge.la",
    "69xinshu.com",
    "xbiquge.la",
    "biquge.com.cn",
    "shubaow.net",
    "dingdiann.com",
    "shu69.com",
]

# Add pirate domains to the mapping
for d in _PIRATE_READER_DOMAINS:
    _NOVEL_SITE_DOMAINS[d] = SourceSite.SITU


@dataclass
class FoundSource:
    """A novel source found by the search aggregator."""
    title: str
    url: str
    source_site: SourceSite
    domain: str = ""
    author: Optional[str] = None
    confidence: float = 0.0  # 0.0 to 1.0
    search_query: str = ""
    is_txt_download: bool = False


@dataclass
class AggregatedResult:
    """Result of searching for a novel across all sources."""
    title_zh: str
    sources: list[FoundSource] = field(default_factory=list)
    best_source: Optional[FoundSource] = None
    txt_sources: list[FoundSource] = field(default_factory=list)


def _detect_novel_site(url: str) -> Optional[SourceSite]:
    """Check if a URL belongs to a known novel site."""
    try:
        parsed = urlparse(url)
        domain = (parsed.hostname or "").lstrip("www.")

        # Exact match
        if domain in _NOVEL_SITE_DOMAINS:
            return _NOVEL_SITE_DOMAINS[domain]

        # Situ mirror pattern: sto*.com
        if re.match(r"sto\d+\.com$", domain):
            return SourceSite.SITU

        return None
    except Exception:
        return None


def _is_novel_reader_url(url: str) -> bool:
    """Check if a URL looks like a novel reader page."""
    novel_patterns = [
        r"/book/\d+",
        r"/novel/\d+",
        r"/read/\d+",
        r"/xiaoshuo/",
        r"/goreadbook/",
        r"/bqg/",
        r"/txt/\d+",
        r"/\d+/$",          # many novel sites use /{id}/
        r"/\d+/\d+\.html$", # chapter pages
    ]
    return any(re.search(p, url) for p in novel_patterns)


def _score_result(
    title_zh: str,
    author_zh: Optional[str],
    result_title: str,
    result_url: str,
    result_body: str = "",
) -> float:
    """Score a search result based on relevance (0.0 to 1.0)."""
    score = 0.0

    # Title match (most important)
    if title_zh in result_title:
        score += 0.4
    else:
        # Partial character overlap
        overlap = sum(1 for c in title_zh if c in result_title and c.strip())
        ratio = overlap / max(len(title_zh), 1)
        score += 0.2 * ratio

    # Author match
    if author_zh:
        if author_zh in result_title:
            score += 0.2
        elif author_zh in result_body:
            score += 0.1

    # URL has book/novel pattern
    if _is_novel_reader_url(result_url):
        score += 0.15

    # Known novel site domain
    if _detect_novel_site(result_url) is not None:
        score += 0.15

    # Contains reading-related keywords
    reader_keywords = ["阅读", "小说", "全文", "章节", "目录"]
    if any(kw in result_title for kw in reader_keywords):
        score += 0.1

    return min(score, 1.0)


def _ddg_search(query: str, max_results: int = 5) -> list[dict]:
    """Run a DuckDuckGo search using the duckduckgo_search library."""
    try:
        results = DDGS().text(query, max_results=max_results)
        if results:
            return results
    except Exception as e:
        logger.warning(f"DDG search failed for '{query}': {e}")
    return []


def _browser_google_search(query: str, max_results: int = 5) -> list[dict]:
    """Fallback: Google search using DrissionPage browser.

    Uses the existing Chromium browser to perform a real Google search.
    This bypasses rate-limiting since it uses a real browser with cookies.
    """
    try:
        from crawler.infrastructure.http.fetcher import _get_page
        from urllib.parse import quote
        from bs4 import BeautifulSoup as BS4

        page = _get_page()
        search_url = f"https://www.google.com/search?q={quote(query)}&num={max_results}&hl=zh-CN"
        page.get(search_url)

        import time
        time.sleep(2)  # Wait for Google to fully render

        html = page.html
        soup = BS4(html, "lxml")
        results = []

        # Extract results via h3 tags (most reliable Google selector)
        for h3 in soup.find_all("h3"):
            parent_a = h3.find_parent("a")
            if not parent_a:
                continue
            href = parent_a.get("href", "")
            if not href.startswith("http") or "google.com" in href:
                continue
            title = h3.text.strip()

            # Get snippet from nearby elements
            body = ""
            container = h3.find_parent(["div"])
            if container:
                # Look for snippet in sibling divs
                parent_container = container.find_parent(["div"])
                if parent_container:
                    spans = parent_container.find_all("span")
                    for span in spans:
                        text = span.text.strip()
                        if len(text) > 30 and title not in text:
                            body = text
                            break

            results.append({
                "title": title,
                "href": href,
                "body": body,
            })

            if len(results) >= max_results:
                break

        logger.info(f"Browser Google search found {len(results)} results for '{query}'")
        return results
    except Exception as e:
        logger.warning(f"Browser Google search failed for '{query}': {e}")
        return []


def _web_search(query: str, max_results: int = 5) -> list[dict]:
    """Search using DDG first, fall back to browser Google if DDG fails.

    DDG is fast (no browser needed) but gets rate-limited.
    Browser Google is slower but never gets blocked.
    """
    results = _ddg_search(query, max_results)
    if results:
        return results

    logger.info(f"DDG returned empty, falling back to browser Google search")
    return _browser_google_search(query, max_results)


# Sites to skip — they don't have free scrapable text content
_SKIP_DOMAINS = [
    "jjwxc",        # Jinjiang original (paid/image-protected)
    "douban.com",   # Book reviews, not content
    "weread.qq",    # WeChat Read (paid)
    "zhihu.com",    # Q&A site
    "baidu.com",    # Search engine
    "bilibili.com", # Video site
    "weibo.com",    # Social media
    "xiaohongshu",  # Social media
    "wikipedia",    # Encyclopedia
]


def _process_search_results(
    results: list[dict],
    title_zh: str,
    author_zh: Optional[str],
    search_query: str,
) -> list[FoundSource]:
    """Process DDG search results into FoundSource objects.

    Accepts results that look like novel reader pages based on:
    1. Known novel site domain
    2. URL pattern (/book/, /novel/, /read/, etc.)
    3. Title contains novel-reading keywords + the novel name
    """
    sources = []

    for r in results:
        url = r.get("href", "")
        result_title = r.get("title", "")
        body = r.get("body", "")

        if not url:
            continue

        parsed = urlparse(url)
        domain = (parsed.hostname or "").lstrip("www.")

        # Skip blocked domains
        if any(skip in domain for skip in _SKIP_DOMAINS):
            continue

        # Determine source site
        site = _detect_novel_site(url)
        is_novel = site is not None

        if not is_novel:
            # Check URL pattern
            if _is_novel_reader_url(url):
                site = SourceSite.SITU
                is_novel = True

        if not is_novel:
            # Check if title/body suggests this is a novel page
            novel_keywords = ["小说", "阅读", "章节", "最新章节", "全文",
                             "全本", "免费阅读", "在线阅读", "书库"]
            title_has_novel_name = title_zh in result_title
            title_has_keywords = any(kw in result_title for kw in novel_keywords)
            body_has_keywords = any(kw in body for kw in novel_keywords)

            if title_has_novel_name and (title_has_keywords or body_has_keywords):
                site = SourceSite.SITU
                is_novel = True
            elif title_has_keywords and body_has_keywords:
                site = SourceSite.SITU
                is_novel = True

        if not is_novel:
            continue

        score = _score_result(title_zh, author_zh, result_title, url, body)

        sources.append(FoundSource(
            title=result_title,
            url=url,
            source_site=site,
            domain=domain,
            confidence=score,
            search_query=search_query,
        ))

    # Sort by confidence
    sources.sort(key=lambda s: s.confidence, reverse=True)
    return sources


async def search_situ_source(
    title_zh: str,
    author_zh: Optional[str] = None,
) -> list[FoundSource]:
    """Search for a novel on Situ (思兔) and similar sites via DDG.

    Uses multiple search queries in order:
    1. "{title} {author} 思兔" — target Situ specifically
    2. "{title} {author} 小说 最新章节" — broader novel site search
    3. "{title} {author} 全文阅读" — free reading sites
    """
    all_sources: list[FoundSource] = []
    existing_urls: set[str] = set()

    # Build query list with fallbacks
    queries = []

    # Query 1: 思兔 specific
    if author_zh:
        queries.append(f"{title_zh} {author_zh} 思兔")
    queries.append(f"{title_zh} 思兔")

    # Query 2: general novel sites
    if author_zh:
        queries.append(f"{title_zh} {author_zh} 小说 最新章节")
    else:
        queries.append(f"{title_zh} 小说 最新章节")

    # Query 3: free reading
    if author_zh:
        queries.append(f"{title_zh} {author_zh} 全文阅读")
    else:
        queries.append(f"{title_zh} 全文阅读 免费")

    for query in queries:
        # Stop early if we have enough good results
        if len(all_sources) >= 3:
            break

        logger.info(f"Searching: '{query}'")
        results = _web_search(query, max_results=5)
        sources = _process_search_results(results, title_zh, author_zh, query)

        for s in sources:
            if s.url not in existing_urls:
                existing_urls.add(s.url)
                all_sources.append(s)

    all_sources.sort(key=lambda s: s.confidence, reverse=True)
    return all_sources


async def search_69shuba_source(
    title_zh: str,
    author_zh: Optional[str] = None,
) -> list[FoundSource]:
    """Search for a novel on 69shuba via DDG."""
    query = f"{title_zh} 69shuba"
    if author_zh:
        query = f"{title_zh} {author_zh} 69shuba"

    logger.info(f"Searching 69shuba: '{query}'")
    results = _web_search(query, max_results=5)

    sources = []
    for r in results:
        url = r.get("href", "")
        if "69shuba" in url or "69shu" in url:
            score = _score_result(
                title_zh, author_zh,
                r.get("title", ""), url, r.get("body", "")
            )
            parsed = urlparse(url)
            sources.append(FoundSource(
                title=r.get("title", ""),
                url=url,
                source_site=SourceSite.SHU69,
                domain=(parsed.hostname or "").lstrip("www."),
                confidence=score,
                search_query=query,
            ))

    sources.sort(key=lambda s: s.confidence, reverse=True)
    return sources


async def search_txt_sources(
    title_zh: str,
    author_zh: Optional[str] = None,
) -> list[FoundSource]:
    """Search for TXT download links for a novel."""
    all_sources = []

    for keyword in config.TXT_SEARCH_KEYWORDS[:2]:
        query = f"{title_zh} {keyword}"
        if author_zh:
            query = f"{title_zh} {author_zh} {keyword}"

        logger.info(f"Searching TXT: '{query}'")
        results = _web_search(query, max_results=3)

        for r in results:
            url = r.get("href", "")
            lower_url = url.lower()
            lower_title = r.get("title", "").lower()

            # Look for download-related content
            is_download = any(
                kw in lower_url or kw in lower_title
                for kw in ["txt", "download", "pan.baidu", "quark", "下载"]
            )

            if is_download:
                parsed = urlparse(url)
                all_sources.append(FoundSource(
                    title=r.get("title", ""),
                    url=url,
                    source_site=SourceSite.TXT,
                    domain=(parsed.hostname or "").lstrip("www."),
                    confidence=0.5,
                    search_query=query,
                    is_txt_download=True,
                ))

    return all_sources


async def find_novel_sources(
    title_zh: str,
    author_zh: Optional[str] = None,
    search_situ: bool = True,
    search_69shuba: bool = True,
    search_txt: bool = True,
) -> AggregatedResult:
    """Search for a novel across all configured sources.

    Searches in priority order (Situ first, then 69shuba, then TXT).
    Returns an AggregatedResult with all found sources ranked.

    Args:
        title_zh: Chinese title of the novel
        author_zh: Chinese author name (optional, improves accuracy)
        search_situ: Whether to search Situ and similar sites
        search_69shuba: Whether to search 69shuba
        search_txt: Whether to search for TXT downloads

    Returns:
        AggregatedResult with ranked sources
    """
    result = AggregatedResult(title_zh=title_zh)

    # Search sources in priority order
    if search_situ:
        situ_sources = await search_situ_source(title_zh, author_zh)
        result.sources.extend(situ_sources)

    if search_69shuba:
        shu69_sources = await search_69shuba_source(title_zh, author_zh)
        result.sources.extend(shu69_sources)

    if search_txt:
        txt_sources = await search_txt_sources(title_zh, author_zh)
        result.txt_sources = txt_sources

    # Sort all web sources by confidence
    result.sources.sort(key=lambda s: s.confidence, reverse=True)

    # Set best source (highest confidence)
    if result.sources:
        result.best_source = result.sources[0]

    logger.info(
        f"Found {len(result.sources)} web sources + "
        f"{len(result.txt_sources)} TXT sources for '{title_zh}'"
    )

    return result
