"""Source router — detect source site from URL and provide correct parser/fetcher.

Routes crawl operations to the appropriate parser and fetch method
based on the URL domain. This is the central dispatch mechanism
for multi-source crawling.
"""
import re
from urllib.parse import urlparse
from typing import Optional

from crawler import config
from crawler.domain.enums import SourceSite
from crawler.infrastructure.parsers.base_parser import BaseParser
from crawler.infrastructure.parsers.shu69_parser import Shu69Parser
from crawler.infrastructure.parsers.situ_parser import SituParser
from crawler.infrastructure.parsers.shuku52_parser import Shuku52Parser
from crawler.utils.logger import get_logger

logger = get_logger(__name__)

# Singleton parsers
_shu69_parser = Shu69Parser()
_situ_parser = SituParser()
_shuku52_parser = Shuku52Parser()

# Domain → SourceSite mapping
_DOMAIN_MAP: dict[str, SourceSite] = {
    "69shuba.tw": SourceSite.SHU69,
    "69shuba.com": SourceSite.SHU69,
    "69shu.com": SourceSite.SHU69,
    "52shuku.net": SourceSite.SHUKU52,
}

# Add all Situ mirrors dynamically
for mirror in config.SITU_MIRRORS:
    _DOMAIN_MAP[mirror] = SourceSite.SITU

# Pirate reader sites — use Situ parser (similar clean-text structure)
_PIRATE_READERS = [
    "zhenhunxiaoshuo.com",  # 镇魂小说网
    "xfxs1.com",            # 先锋小说网
    "qu-la.com",            # 笔趣阁
    "bqg70.com",
    "ibiquge.la",
    "69xinshu.com",
    "xbiquge.la",
    "biquge.com.cn",
    "shubaow.net",
    "dingdiann.com",
    "shu69.com",
]
for domain in _PIRATE_READERS:
    _DOMAIN_MAP[domain] = SourceSite.SITU


def detect_source(url: str) -> SourceSite:
    """Detect which source site a URL belongs to.

    Checks the domain against known patterns.
    Returns SourceSite.UNKNOWN if not recognized.
    """
    try:
        parsed = urlparse(url)
        domain = parsed.hostname or ""
        # Strip www. prefix
        domain = re.sub(r"^www\.", "", domain)

        # Exact match
        if domain in _DOMAIN_MAP:
            return _DOMAIN_MAP[domain]

        # Partial match for Situ mirrors (sto*.com pattern)
        if re.match(r"sto\d+\.com$", domain):
            logger.info(f"Detected new Situ mirror: {domain}")
            return SourceSite.SITU

        return SourceSite.UNKNOWN

    except Exception as e:
        logger.warning(f"Failed to detect source for URL '{url}': {e}")
        return SourceSite.UNKNOWN


def get_parser(source: SourceSite) -> BaseParser:
    """Get the appropriate parser for a source site."""
    if source == SourceSite.SHU69:
        return _shu69_parser
    elif source == SourceSite.SITU:
        return _situ_parser
    elif source == SourceSite.SHUKU52:
        return _shuku52_parser
    else:
        # Default to Situ — cleaner, more reliable
        logger.warning(f"No parser for source {source}, defaulting to Situ")
        return _situ_parser


def get_parser_for_url(url: str) -> tuple[BaseParser, SourceSite]:
    """Detect source and return (parser, source_site) tuple."""
    source = detect_source(url)
    parser = get_parser(source)
    return parser, source


def get_base_url(source: SourceSite) -> str:
    """Get the base URL for a source site."""
    if source == SourceSite.SHU69:
        return config.SHU69_BASE_URL
    elif source == SourceSite.SITU:
        return config.SITU_BASE_URL
    elif source == SourceSite.SHUKU52:
        return "https://www.52shuku.net"
    return ""


def normalize_url(url: str, source: Optional[SourceSite] = None) -> str:
    """Ensure URL is fully qualified for the given source."""
    if url.startswith("http"):
        return url
    if url.startswith("//"):
        return "https:" + url

    if source is None:
        source = detect_source(url)

    base = get_base_url(source)
    if base:
        return base.rstrip("/") + url
    return url


def extract_book_id(url: str, source: Optional[SourceSite] = None) -> str:
    """Extract book ID from a source URL.

    Both 69shuba and Situ use /book/{id}/ pattern.
    """
    if source == SourceSite.SHUKU52 or "52shuku.net" in url:
        match = re.search(r"/([a-zA-Z0-9]+)\.html", url)
        if match:
            return match.group(1)
            
    match = re.search(r"/book/(\d+)", url)
    if match:
        return match.group(1)
    # Fallback: any number sequence
    match = re.search(r"(\d+)", url)
    if match:
        return match.group(1)
    raise ValueError(f"Cannot extract book ID from URL: {url}")
