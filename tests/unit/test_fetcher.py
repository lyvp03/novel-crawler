"""Unit tests for fetcher.py — using DrissionPage (Chromium browser).

Tests request delay, retry behavior, and FetchError handling.
All browser calls are mocked via _sync_fetch / _get_page patches.
"""
import pytest
import pytest_asyncio
from unittest.mock import MagicMock, AsyncMock, patch
from crawler.infrastructure.http.fetcher import fetch, post_fetch, FetchError, close_client
from crawler import config


@pytest_asyncio.fixture(autouse=True)
async def cleanup_client():
    yield
    await close_client()


@pytest.mark.asyncio
async def test_fetch_success(mocker):
    """Successful fetch returns HTML content."""
    mocker.patch(
        "crawler.infrastructure.http.fetcher._sync_fetch",
        return_value="<html>Success</html>",
    )
    mocker.patch.object(config, "REQUEST_DELAY_SECONDS", 0.0)

    html = await fetch("http://example.com")
    assert html == "<html>Success</html>"


@pytest.mark.asyncio
async def test_fetch_retry_on_error(mocker):
    """Fetch retries on transient errors and succeeds."""
    mocker.patch.object(config, "REQUEST_DELAY_SECONDS", 0.0)
    mocker.patch.object(config, "MAX_RETRIES", 3)
    mocker.patch(
        "crawler.infrastructure.http.fetcher.wait_random_exponential",
        return_value=lambda x: 0.0,
    )

    # Two failures then success
    mock_sync = mocker.patch(
        "crawler.infrastructure.http.fetcher._sync_fetch",
        side_effect=[
            FetchError("http://example.com", 500, "Server Error"),
            FetchError("http://example.com", 502, "Bad Gateway"),
            "<html>Success on Attempt 3</html>",
        ],
    )

    html = await fetch("http://example.com")
    assert html == "<html>Success on Attempt 3</html>"
    assert mock_sync.call_count == 3


@pytest.mark.asyncio
async def test_fetch_raises_fetch_error_after_max_retries(mocker):
    """After exhausting retries, raises FetchError."""
    mocker.patch.object(config, "REQUEST_DELAY_SECONDS", 0.0)
    mocker.patch.object(config, "MAX_RETRIES", 2)
    mocker.patch(
        "crawler.infrastructure.http.fetcher.wait_random_exponential",
        return_value=lambda x: 0.0,
    )

    mocker.patch(
        "crawler.infrastructure.http.fetcher._sync_fetch",
        side_effect=FetchError("http://example.com", 403, "CF blocked"),
    )

    with pytest.raises(FetchError) as excinfo:
        await fetch("http://example.com")

    assert excinfo.value.url == "http://example.com"
    assert excinfo.value.status_code == 403


@pytest.mark.asyncio
async def test_fetch_respects_request_delay(mocker):
    """Verifies asyncio.sleep is called with configured delay."""
    mocker.patch(
        "crawler.infrastructure.http.fetcher._sync_fetch",
        return_value="<html>Success</html>",
    )
    mocker.patch.object(config, "REQUEST_DELAY_SECONDS", 4.5)
    mock_sleep = mocker.patch(
        "crawler.infrastructure.http.fetcher.asyncio.sleep",
        new_callable=AsyncMock,
    )

    await fetch("http://example.com")
    mock_sleep.assert_called_once_with(4.5)


@pytest.mark.asyncio
async def test_fetch_network_exception(mocker):
    """Network-level exceptions are wrapped in FetchError."""
    mocker.patch.object(config, "REQUEST_DELAY_SECONDS", 0.0)
    mocker.patch.object(config, "MAX_RETRIES", 1)
    mocker.patch(
        "crawler.infrastructure.http.fetcher.wait_random_exponential",
        return_value=lambda x: 0.0,
    )

    mocker.patch(
        "crawler.infrastructure.http.fetcher._sync_fetch",
        side_effect=ConnectionError("Connection refused"),
    )

    with pytest.raises(FetchError) as excinfo:
        await fetch("http://example.com")

    assert excinfo.value.status_code is None
    assert "Connection refused" in excinfo.value.message


@pytest.mark.asyncio
async def test_post_fetch_success(mocker):
    """POST fetch returns HTML content."""
    mocker.patch(
        "crawler.infrastructure.http.fetcher._sync_post_fetch",
        return_value="<html>Search Results</html>",
    )
    mocker.patch.object(config, "REQUEST_DELAY_SECONDS", 0.0)

    html = await post_fetch("http://example.com/search", {"q": "test"})
    assert html == "<html>Search Results</html>"


def test_fetch_error_attributes():
    """FetchError stores url, status_code, message."""
    err = FetchError("http://example.com", 500, "Server Error")
    assert err.url == "http://example.com"
    assert err.status_code == 500
    assert err.message == "Server Error"
    assert "example.com" in str(err)


def test_cf_challenge_detection():
    """_is_cf_challenge detects Cloudflare challenge pages."""
    from crawler.infrastructure.http.fetcher import _is_cf_challenge

    assert _is_cf_challenge("<html>Please complete human verification</html>")
    assert _is_cf_challenge("<html>Checking your browser before accessing</html>")
    assert _is_cf_challenge("<html>Just a moment...</html>")
    assert not _is_cf_challenge("<html><div class='bookinfo'><h1>Title</h1></div></html>")
    assert not _is_cf_challenge("<html>Normal page content</html>")
