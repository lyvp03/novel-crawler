import asyncio
import time
from pathlib import Path
from typing import Optional

from DrissionPage import ChromiumPage, ChromiumOptions
from tenacity import (
    AsyncRetrying,
    stop_after_attempt,
    wait_random_exponential,
    retry_if_exception_type,
)

from crawler import config
from crawler.utils.logger import get_logger

logger = get_logger(__name__)


class FetchError(Exception):
    """Custom exception raised when HTTP requests fail after retries."""
    def __init__(self, url: str, status_code: Optional[int], message: str):
        self.url = url
        self.status_code = status_code
        self.message = message
        super().__init__(f"Failed to fetch {url} (status: {status_code}): {message}")


# Browser data directory for persistent CF cookies
_BROWSER_DATA_DIR = str(Path(__file__).resolve().parents[3] / ".browser_data")

# Max seconds to wait for Cloudflare challenge to auto-solve
_CF_CHALLENGE_TIMEOUT = 30

# Markers that indicate a CF challenge page (not the real content)
_CF_CHALLENGE_MARKERS = [
    "complete human verification",
    "cf-challenge",
    "turnstile",
    "checking your browser",
    "just a moment",
]

_page: Optional[ChromiumPage] = None


def _get_page() -> ChromiumPage:
    """Get or initialize the global ChromiumPage singleton.

    Uses a persistent browser profile so Cloudflare cookies survive
    across restarts — avoiding repeated challenge solves.
    """
    global _page
    if _page is None:
        logger.info("Launching Chromium browser with persistent profile")
        options = ChromiumOptions()
        options.set_argument("--disable-blink-features=AutomationControlled")
        options.set_user_data_path(_BROWSER_DATA_DIR)
        options.headless(False)
        _page = ChromiumPage(addr_or_opts=options)
    return _page


def _is_cf_challenge(html: str) -> bool:
    """Check if the current page is a Cloudflare challenge."""
    html_lower = html.lower()
    return any(marker in html_lower for marker in _CF_CHALLENGE_MARKERS)


def _wait_for_cf_resolve(page: ChromiumPage, timeout: int = _CF_CHALLENGE_TIMEOUT) -> bool:
    """Wait for Cloudflare challenge to auto-resolve, and try to click verification if needed.

    Returns True if page loaded successfully, False if timed out.
    """
    start = time.time()
    while time.time() - start < timeout:
        html = page.html
        if not _is_cf_challenge(html):
            elapsed = round(time.time() - start, 1)
            logger.info(f"CF challenge resolved in {elapsed}s")
            return True
            
        try:
            # Look for the Cloudflare Turnstile iframe
            cf_iframe = page.get_frame('@src^https://challenges.cloudflare.com')
            if cf_iframe:
                # Look for common checkbox indicators in the Turnstile widget
                checkbox = (
                    cf_iframe.ele('.mark', timeout=1) or
                    cf_iframe.ele('.cb-c', timeout=1) or
                    cf_iframe.ele('tag:input', timeout=1)
                )
                if checkbox:
                    logger.info("Found CF verification checkbox, clicking...")
                    checkbox.click()
                    time.sleep(2)  # Wait for Cloudflare to process the click
        except Exception:
            pass
            
        time.sleep(2)
    return False


def _sync_fetch(url: str) -> str:
    """Synchronous fetch using DrissionPage (runs in thread pool).

    Handles Cloudflare Turnstile challenges automatically by waiting
    for auto-resolution with the persistent browser profile.
    """
    page = _get_page()
    page.get(url)
    time.sleep(1.5)  # Wait for JS to render lazy content (e.g. 69shuba)

    html = page.html
    if _is_cf_challenge(html):
        logger.warning(f"CF challenge detected for {url}, waiting for auto-resolve...")
        if not _wait_for_cf_resolve(page):
            raise FetchError(url, 403, "Cloudflare challenge did not resolve within timeout")
        html = page.html

    # Verify we got actual content (not an error page)
    if not html or len(html) < 100:
        raise FetchError(url, None, f"Empty or too-short response ({len(html or '')} chars)")

    return html


def _sync_post_fetch(url: str, data: dict) -> str:
    """Synchronous POST using DrissionPage (runs in thread pool).

    Strategy:
    1. Try JS fetch() inside the browser context (async IIFE)
    2. Fallback: inject a hidden HTML form and submit it (real POST)
    """
    page = _get_page()

    # Ensure we're on the same origin first (avoid CORS)
    from urllib.parse import urlparse
    parsed = urlparse(url)
    origin = f"{parsed.scheme}://{parsed.netloc}"
    current_url = page.url or ""
    if not current_url.startswith(origin):
        page.get(origin)
        if _is_cf_challenge(page.html):
            _wait_for_cf_resolve(page)

    # Build JS with async IIFE (fixes "await in non-async" error)
    form_data = "&".join(f"{k}={v}" for k, v in data.items())
    js_code = f"""
    return (async () => {{
        const resp = await fetch("{url}", {{
            method: "POST",
            headers: {{"Content-Type": "application/x-www-form-urlencoded"}},
            body: "{form_data}"
        }});
        return await resp.text();
    }})();
    """

    try:
        result = page.run_js(js_code)
        if result and len(result) > 100:
            return result
    except Exception as e:
        logger.warning(f"JS POST failed: {e}, falling back to form submission")

    # Fallback: inject a hidden form and submit it (real POST navigation)
    form_fields = ""
    for k, v in data.items():
        # Escape for HTML attribute
        v_escaped = str(v).replace('"', '&quot;')
        form_fields += f'<input type="hidden" name="{k}" value="{v_escaped}">'

    form_js = f"""
    var f = document.createElement('form');
    f.method = 'POST';
    f.action = '{url}';
    f.innerHTML = '{form_fields}';
    document.body.appendChild(f);
    f.submit();
    """
    try:
        page.run_js(form_js)
        import time
        time.sleep(3)  # Wait for navigation after form submit
        html = page.html
        if _is_cf_challenge(html):
            if not _wait_for_cf_resolve(page):
                raise FetchError(url, 403, "CF challenge did not resolve for POST")
            html = page.html
        if html and len(html) > 100:
            return html
    except Exception as e:
        logger.warning(f"Form POST failed: {e}, falling back to GET")

    # Last resort: plain GET
    page.get(url)
    time.sleep(1.5)  # Wait for JS to render lazy content
    html = page.html
    if _is_cf_challenge(html):
        if not _wait_for_cf_resolve(page):
            raise FetchError(url, 403, "CF challenge did not resolve for POST")
        html = page.html

    return html


async def fetch(url: str) -> str:
    """Fetch URL contents using a real browser to bypass Cloudflare.

    Uses DrissionPage (Chromium via CDP) with persistent profile.
    The browser session preserves CF cookies across requests.
    Runs synchronous browser calls in a thread pool to stay async.

    Raises:
        FetchError: If request fails after retries.
    """
    # Enforce request delay
    if config.REQUEST_DELAY_SECONDS > 0:
        logger.debug(f"Sleeping for {config.REQUEST_DELAY_SECONDS}s before request")
        await asyncio.sleep(config.REQUEST_DELAY_SECONDS)

    retrying = AsyncRetrying(
        stop=stop_after_attempt(config.MAX_RETRIES),
        wait=wait_random_exponential(min=1, max=10),
        retry=retry_if_exception_type(Exception),
        reraise=True,
    )

    try:
        async for attempt in retrying:
            with attempt:
                logger.info(f"Fetching {url} (attempt {attempt.retry_state.attempt_number})")
                html = await asyncio.to_thread(_sync_fetch, url)
                return html
    except FetchError:
        raise
    except Exception as e:
        logger.error(f"Failed to fetch {url} after {config.MAX_RETRIES} attempts: {str(e)}")
        raise FetchError(url, None, str(e)) from e


async def post_fetch(url: str, data: dict) -> str:
    """POST request using browser context (for search).

    Raises:
        FetchError: If request fails after retries.
    """
    if config.REQUEST_DELAY_SECONDS > 0:
        await asyncio.sleep(config.REQUEST_DELAY_SECONDS)

    retrying = AsyncRetrying(
        stop=stop_after_attempt(config.MAX_RETRIES),
        wait=wait_random_exponential(min=1, max=10),
        retry=retry_if_exception_type(Exception),
        reraise=True,
    )

    try:
        async for attempt in retrying:
            with attempt:
                logger.info(f"POST {url} (attempt {attempt.retry_state.attempt_number})")
                html = await asyncio.to_thread(_sync_post_fetch, url, data)
                return html
    except FetchError:
        raise
    except Exception as e:
        logger.error(f"Failed to POST {url} after {config.MAX_RETRIES} attempts: {str(e)}")
        raise FetchError(url, None, str(e)) from e


async def close_client() -> None:
    """Close the browser if initialized."""
    global _page
    if _page is not None:
        logger.info("Closing Chromium browser")
        try:
            await asyncio.to_thread(_page.quit)
        except Exception as e:
            logger.warning(f"Error closing browser: {e}")
        _page = None
