"""Lightweight HTTP fetcher using httpx for sites without Cloudflare.

Situ (思兔) and similar sites don't use Cloudflare protection,
so we can use httpx directly instead of a full browser.
This is much faster and uses less resources.

For 69shuba (which needs browser for CF), use the DrissionPage
fetcher in crawler.infrastructure.http.fetcher instead.
"""
import asyncio
from typing import Optional

import httpx

from crawler import config
from crawler.utils.logger import get_logger

logger = get_logger(__name__)

# Shared async client (lazy init)
_client: Optional[httpx.AsyncClient] = None

_DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/125.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
}


def _get_client() -> httpx.AsyncClient:
    """Get or create the shared httpx client."""
    global _client
    if _client is None or _client.is_closed:
        _client = httpx.AsyncClient(
            headers=_DEFAULT_HEADERS,
            follow_redirects=True,
            timeout=httpx.Timeout(30.0),
        )
    return _client


async def light_fetch(url: str, encoding: str = "utf-8") -> str:
    """Fetch a URL using httpx (no browser needed).

    Best for Situ and other non-CF-protected sites.
    Much faster than DrissionPage browser fetch.

    Args:
        url: URL to fetch
        encoding: Response encoding (default: utf-8)

    Returns:
        HTML content as string

    Raises:
        httpx.HTTPStatusError: If response status >= 400
    """
    if config.REQUEST_DELAY_SECONDS > 0:
        await asyncio.sleep(config.REQUEST_DELAY_SECONDS)

    client = _get_client()

    logger.info(f"[light] Fetching {url}")
    response = await client.get(url)
    response.raise_for_status()

    # Force encoding if needed
    if encoding:
        html = response.content.decode(encoding, errors="replace")
    else:
        html = response.text
        
    logger.debug(f"[light] Got {len(html)} chars from {url}")
    return html


async def light_fetch_with_mirrors(
    path: str,
    mirrors: list[str],
    encoding: str = "utf-8",
) -> tuple[str, str]:
    """Try fetching from multiple mirror domains.

    Tries each mirror in order until one succeeds.
    Returns (html, working_base_url) tuple.

    Args:
        path: URL path (e.g. /book/12345/)
        mirrors: List of mirror domains to try
        encoding: Response encoding

    Returns:
        Tuple of (html_content, base_url_that_worked)

    Raises:
        Exception: If all mirrors fail
    """
    last_error = None
    for mirror in mirrors:
        base_url = f"https://{mirror}"
        full_url = f"{base_url}{path}"
        try:
            html = await light_fetch(full_url, encoding=encoding)
            if html and len(html) > 100:
                return html, base_url
        except Exception as e:
            logger.warning(f"[light] Mirror {mirror} failed: {e}")
            last_error = e

    raise last_error or Exception(f"All mirrors failed for path: {path}")


async def close_light_client() -> None:
    """Close the httpx client if initialized."""
    global _client
    if _client is not None:
        await _client.aclose()
        _client = None
        logger.info("[light] httpx client closed")
