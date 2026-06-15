"""Search for hot novel URLs across multiple sources.

Uses the Search Aggregator to find novels on Situ (思兔), 69shuba,
and TXT download sources via Google/DuckDuckGo search.

Usage:
    python -m crawler.scripts.search_hot_novels
    python -m crawler.scripts.search_hot_novels --limit 3
    python -m crawler.scripts.search_hot_novels --no-txt
    python -m crawler.scripts.search_hot_novels --situ-only
"""
import asyncio
import json
import sys
import io
import argparse
from pathlib import Path

# Fix Windows console encoding for Chinese characters
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

from crawler.services.search_aggregator import (
    find_novel_sources,
    AggregatedResult,
    FoundSource,
)
from crawler.domain.enums import SourceSite
from crawler.utils.logger import get_logger

logger = get_logger(__name__)

# Path to the hot novels data file
DATA_FILE = Path(__file__).resolve().parents[1] / "data" / "hot_novels_2025.json"


def load_novel_list() -> list[dict]:
    """Load the hot novels list from JSON file."""
    if not DATA_FILE.exists():
        logger.error(f"Data file not found: {DATA_FILE}")
        sys.exit(1)

    with open(DATA_FILE, "r", encoding="utf-8") as f:
        novels = json.load(f)

    logger.info(f"Loaded {len(novels)} novels from {DATA_FILE.name}")
    return novels


async def search_all_novels(
    novels: list[dict],
    delay: float = 2.0,
    search_situ: bool = True,
    search_69shuba: bool = True,
    search_txt: bool = True,
) -> list[dict]:
    """Search for all novels across multiple sources."""
    results = []
    total = len(novels)

    print(f"\n{'='*70}")
    print(f"  Searching {total} novels across multiple sources")
    print(f"  Sources: ", end="")
    sources = []
    if search_situ:
        sources.append("Situ(思兔)")
    if search_69shuba:
        sources.append("69shuba")
    if search_txt:
        sources.append("TXT downloads")
    print(", ".join(sources))
    print(f"{'='*70}\n")

    for i, novel in enumerate(novels, 1):
        title_zh = novel["title_zh"]
        author_zh = novel.get("author_zh", "") or None
        title_vi = novel.get("title_vi", "")

        print(f"[{i}/{total}] 🔍 {title_zh} ({title_vi})")
        if author_zh:
            print(f"         ✍️  Author: {author_zh}")

        agg = await find_novel_sources(
            title_zh=title_zh,
            author_zh=author_zh,
            search_situ=search_situ,
            search_69shuba=search_69shuba,
            search_txt=search_txt,
        )

        result = {
            **novel,
            "search_result": _serialize_result(agg),
        }
        results.append(result)

        # Print results
        if agg.best_source:
            src = agg.best_source
            icon = _source_icon(src.source_site)
            conf = f"{src.confidence:.0%}"
            print(f"         ✅ Best: {icon} {src.title}")
            print(f"         📎 URL: {src.url}")
            print(f"         🎯 Confidence: {conf} ({src.source_site.value})")
        else:
            print(f"         ❌ No web source found")

        # Show all sources
        if len(agg.sources) > 1:
            print(f"         📋 All sources ({len(agg.sources)}):")
            for j, s in enumerate(agg.sources[:5], 1):
                icon = _source_icon(s.source_site)
                print(f"            {j}. {icon} {s.url} ({s.confidence:.0%})")

        # Show TXT sources
        if agg.txt_sources:
            print(f"         📥 TXT downloads ({len(agg.txt_sources)}):")
            for s in agg.txt_sources[:3]:
                print(f"            📄 {s.url}")

        print()

        # Delay between searches
        if i < total and delay > 0:
            await asyncio.sleep(delay)

    return results


def _source_icon(source: SourceSite) -> str:
    """Get icon for a source site."""
    icons = {
        SourceSite.SITU: "🐰",   # Rabbit (思兔 = thinking rabbit)
        SourceSite.SHU69: "📚",
        SourceSite.TXT: "📄",
    }
    return icons.get(source, "🔗")


def _serialize_result(agg: AggregatedResult) -> dict:
    """Serialize AggregatedResult to JSON-safe dict."""
    return {
        "best_source": {
            "title": agg.best_source.title,
            "url": agg.best_source.url,
            "source_site": agg.best_source.source_site.value,
            "confidence": agg.best_source.confidence,
        } if agg.best_source else None,
        "all_sources": [
            {
                "title": s.title,
                "url": s.url,
                "source_site": s.source_site.value,
                "confidence": s.confidence,
            }
            for s in agg.sources
        ],
        "txt_sources": [
            {
                "title": s.title,
                "url": s.url,
            }
            for s in agg.txt_sources
        ],
    }


def print_summary(results: list[dict]):
    """Print a summary table of all search results."""
    found = [r for r in results if r["search_result"]["best_source"]]
    situ_found = [r for r in found
                  if r["search_result"]["best_source"]["source_site"] == "situ"]
    shu69_found = [r for r in found
                   if r["search_result"]["best_source"]["source_site"] == "69shuba"]
    not_found = [r for r in results if not r["search_result"]["best_source"]]

    print(f"\n{'='*70}")
    print(f"  SEARCH RESULTS SUMMARY")
    print(f"{'='*70}")
    print(f"  Total:        {len(results)}")
    print(f"  Found:        {len(found)} ✅")
    print(f"    Situ(思兔):  {len(situ_found)} 🐰")
    print(f"    69shuba:    {len(shu69_found)} 📚")
    print(f"  Not found:    {len(not_found)} ❌")
    print(f"{'='*70}\n")

    if found:
        print("📚 FOUND — Ready for crawling:\n")
        print(f"  {'#':<4} {'Title':<25} {'Source':<10} {'Conf':<8} {'URL'}")
        print(f"  {'-'*4} {'-'*25} {'-'*10} {'-'*8} {'-'*50}")
        for i, r in enumerate(found, 1):
            m = r["search_result"]["best_source"]
            title = r["title_zh"][:23]
            src = m["source_site"][:8]
            conf = f"{m['confidence']:.0%}"
            print(f"  {i:<4} {title:<25} {src:<10} {conf:<8} {m['url']}")

    if not_found:
        print(f"\n❌ NOT FOUND:\n")
        for r in not_found:
            print(f"  - {r['title_zh']} ({r.get('title_vi', '')})")

    # Print crawl commands
    if found:
        print(f"\n{'='*70}")
        print(f"  CRAWL COMMANDS (copy & paste)")
        print(f"{'='*70}\n")
        for r in found:
            m = r["search_result"]["best_source"]
            print(f"  # {r['title_zh']} [{m['source_site']}]")
            print(f"  python -m crawler.scripts.crawl_story \"{m['url']}\"\n")


def save_results(results: list[dict], output_path: str):
    """Save results to a JSON file."""
    output = Path(output_path)
    with open(output, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    print(f"\n💾 Results saved to: {output}")


async def async_main():
    parser = argparse.ArgumentParser(
        description="Search for hot novels across multiple sources"
    )
    parser.add_argument(
        "--delay", type=float, default=2.0,
        help="Delay in seconds between searches (default: 2.0)"
    )
    parser.add_argument(
        "--output", "-o", type=str, default=None,
        help="Save results to JSON file"
    )
    parser.add_argument(
        "--limit", "-n", type=int, default=None,
        help="Only search first N novels (for testing)"
    )
    parser.add_argument(
        "--situ-only", action="store_true",
        help="Only search Situ sources"
    )
    parser.add_argument(
        "--no-txt", action="store_true",
        help="Skip TXT download search"
    )
    args = parser.parse_args()

    novels = load_novel_list()

    if args.limit:
        novels = novels[:args.limit]
        print(f"  (Limited to first {args.limit} novels)")

    results = await search_all_novels(
        novels,
        delay=args.delay,
        search_situ=True,
        search_69shuba=not args.situ_only,
        search_txt=not args.no_txt,
    )
    print_summary(results)

    output_path = args.output
    if not output_path:
        output_path = str(
            Path(__file__).resolve().parents[1]
            / "data"
            / "hot_novels_search_results.json"
        )
    save_results(results, output_path)


def main():
    asyncio.run(async_main())


if __name__ == "__main__":
    main()
