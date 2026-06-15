"""Batch crawl all hot novels from JJWXC list.

Flow for each novel:
1. Search title on 69shuba using site search
2. If found, get the story URL
3. Crawl all chapters into MongoDB
4. Report progress

Supports Vietnamese keywords: auto-translates VN → ZH before searching.

Usage:
    python -m crawler.scripts.crawl_hot_novels
    python -m crawler.scripts.crawl_hot_novels --search-only
    python -m crawler.scripts.crawl_hot_novels --limit 3
    python -m crawler.scripts.crawl_hot_novels --skip 5
"""
import asyncio
import json
import sys
import io
import argparse
from pathlib import Path

# Fix Windows console encoding
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

from crawler.infrastructure.http.fetcher import fetch, post_fetch, close_client
from crawler.infrastructure.http.light_fetcher import close_light_client
from crawler.infrastructure.parsers.shu69_parser import Shu69Parser
from crawler.infrastructure.translator.translate import is_chinese
from crawler import config
from crawler.utils.logger import get_logger

logger = get_logger(__name__)

DATA_FILE = Path(__file__).resolve().parents[1] / "data" / "hot_novels_2025.json"
RESULTS_FILE = Path(__file__).resolve().parents[1] / "data" / "crawl_results.json"

_parser = Shu69Parser()


async def translate_vi_to_zh(text: str) -> str:
    """Translate Vietnamese text to Chinese for searching."""
    from deep_translator import GoogleTranslator
    try:
        result = GoogleTranslator(source="vi", target="zh-CN").translate(text)
        return result or text
    except Exception as e:
        logger.warning(f"Translation VN→ZH failed: {e}")
        return text


async def search_on_69shuba(title: str) -> tuple[str | None, str]:
    """Search for a novel on 69shuba. Supports Chinese (traditional/simplified) and Vietnamese.

    Strategy:
    1. If Vietnamese → translate to Chinese first
    2. Convert Traditional → Simplified (69shuba uses simplified)
    3. Search on 69shuba
    4. If not found with simplified, retry with original
    Returns (url, search_title_used).
    """
    search_title = title

    # Detect if Vietnamese → translate to Chinese
    if not is_chinese(title):
        logger.info(f"Vietnamese detected, translating: {title}")
        search_title = await translate_vi_to_zh(title)
        logger.info(f"Translated: {title} → {search_title}")

    # Convert Traditional → Simplified Chinese
    from opencc import OpenCC
    import re
    cc = OpenCC('t2s')
    simplified = cc.convert(search_title)

    # Strip Chinese/special punctuation that causes browser dialog issues
    simplified = re.sub(r'[！？，。、：；""''【】《》（）!?,.:;]', '', simplified).strip()

    # Try simplified first (69shuba primarily uses simplified)
    titles_to_try = [simplified]
    if simplified != search_title:
        titles_to_try.append(search_title)  # also try original

    for try_title in titles_to_try:
        search_url = f"{config.SHU69_BASE_URL}/search/"
        try:
            html = await post_fetch(search_url, {
                "searchkey": try_title,
                "searchtype": "all",
            })
            results = _parser.parse_search_results(html)

            if not results:
                logger.info(f"No results for '{try_title}', trying next variant...")
                continue

            # Find best match — title should contain the search query
            for r in results:
                r_simplified = cc.convert(r.title)
                if (try_title in r.title or r.title in try_title
                        or try_title in r_simplified or r_simplified in try_title):
                    url = r.url
                    if not url.startswith("http"):
                        url = config.SHU69_BASE_URL.rstrip("/") + url
                    return url, try_title

            # Fallback: return first result
            url = results[0].url
            if not url.startswith("http"):
                url = config.SHU69_BASE_URL.rstrip("/") + url
            return url, try_title

        except Exception as e:
            logger.error(f"Search failed for '{try_title}': {e}")

    return None, search_title


async def main():
    ap = argparse.ArgumentParser(description="Crawl all hot novels from JJWXC list")
    ap.add_argument("--limit", "-n", type=int, default=None, help="Only process first N novels")
    ap.add_argument("--skip", "-s", type=int, default=0, help="Skip first N novels")
    ap.add_argument("--search-only", action="store_true", help="Only search, don't crawl")
    args = ap.parse_args()

    # Load novel list
    with open(DATA_FILE, "r", encoding="utf-8") as f:
        novels = json.load(f)

    novels = novels[args.skip:]
    if args.limit:
        novels = novels[:args.limit]

    mode = "Search" if args.search_only else "Crawl"
    print(f"\n{'='*70}")
    print(f"  Hot Novels Batch {mode}")
    print(f"  Total: {len(novels)} novels")
    print(f"{'='*70}\n")

    # Only init DB when actually crawling
    story_repo = chapter_repo = crawl_job_repo = None
    if not args.search_only:
        from crawler.infrastructure.db.connection import get_db, close_db, create_indexes
        from crawler.repository.story_repo import StoryRepository
        from crawler.repository.chapter_repo import ChapterRepository
        from crawler.repository.crawl_job_repo import CrawlJobRepository

        db = get_db()
        await create_indexes()
        story_repo = StoryRepository(db["stories"])
        chapter_repo = ChapterRepository(db["chapters_raw"])
        crawl_job_repo = CrawlJobRepository(db["crawl_jobs"])

    results = []
    found = 0
    crawled = 0
    failed_search = 0
    failed_crawl = 0

    for i, novel in enumerate(novels, 1):
        title_zh = novel["title_zh"]
        title_vi = novel.get("title_vi", "")
        author = novel.get("author_zh", "")

        print(f"\n[{i}/{len(novels)}] 🔍 Searching: {title_zh} ({title_vi})")
        if author:
            print(f"         ✍️  Author: {author}")

        # Step 1: Search on 69shuba
        url, searched_as = await search_on_69shuba(title_zh)

        if not url:
            print(f"         ❌ Not found on 69shuba (searched: {searched_as})")
            failed_search += 1
            results.append({**novel, "status": "not_found", "url": None})
            continue

        found += 1
        print(f"         ✅ Found: {url}")

        if args.search_only:
            results.append({**novel, "status": "found", "url": url})
            continue

        # Step 2: Crawl the story
        try:
            from crawler.services.crawl_service import crawl_full_story

            print(f"         📖 Crawling...")
            last_progress = None
            async for progress in crawl_full_story(
                url, story_repo, chapter_repo, crawl_job_repo
            ):
                last_progress = progress
                bar_len = 30
                if progress.total_chapters > 0:
                    filled = int(bar_len * progress.crawled_chapters / progress.total_chapters)
                else:
                    filled = 0
                bar = "#" * filled + "-" * (bar_len - filled)
                status = "DONE" if progress.is_done else "..."
                print(
                    f"\r         [{bar}] "
                    f"{progress.crawled_chapters}/{progress.total_chapters} "
                    f"(fail:{progress.failed_chapters}) {status}",
                    end="" if not progress.is_done else "\n",
                    flush=True,
                )

            if last_progress:
                crawled += 1
                results.append({
                    **novel,
                    "status": "crawled",
                    "url": url,
                    "total_chapters": last_progress.total_chapters,
                    "crawled_chapters": last_progress.crawled_chapters,
                    "failed_chapters": last_progress.failed_chapters,
                })
                print(
                    f"         ✅ Done: {last_progress.crawled_chapters}/"
                    f"{last_progress.total_chapters} chapters"
                )

        except Exception as e:
            failed_crawl += 1
            print(f"\n         ❌ Crawl failed: {e}")
            logger.exception(f"Crawl failed for {title_zh}: {e}")
            results.append({**novel, "status": "crawl_failed", "url": url, "error": str(e)})

    # Summary
    print(f"\n{'='*70}")
    print(f"  SUMMARY")
    print(f"{'='*70}")
    print(f"  Total:          {len(novels)}")
    print(f"  Found:          {found} ✅")
    if not args.search_only:
        print(f"  Crawled:        {crawled} 📖")
    print(f"  Search failed:  {failed_search} ❌")
    if not args.search_only:
        print(f"  Crawl failed:   {failed_crawl} ⚠️")
    print(f"{'='*70}")

    # Print found stories table
    found_results = [r for r in results if r.get("url")]
    if found_results:
        print(f"\n📚 Found Stories:")
        print(f"  {'#':<4} {'Title':<30} {'URL'}")
        print(f"  {'-'*4} {'-'*30} {'-'*50}")
        for j, r in enumerate(found_results, 1):
            t = r["title_zh"][:28]
            print(f"  {j:<4} {t:<30} {r['url']}")

    # Save results
    with open(RESULTS_FILE, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    print(f"\n💾 Results saved to: {RESULTS_FILE}")

    # Cleanup
    await close_client()
    await close_light_client()
    if not args.search_only:
        from crawler.infrastructure.db.connection import close_db
        await close_db()


if __name__ == "__main__":
    asyncio.run(main())
