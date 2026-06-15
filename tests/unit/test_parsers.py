"""Unit tests for shu69_parser.py using mock HTML.

Tests all parse methods with realistic HTML snippets.
No network calls — pure unit tests.
"""
import pytest
from crawler.infrastructure.parsers.shu69_parser import Shu69Parser


@pytest.fixture
def parser():
    return Shu69Parser()


# ─── Mock HTML Fixtures ───

STORY_INFO_HTML = """
<html>
<head>
    <meta property="og:novel:status" content="連載"/>
    <meta property="og:novel:author" content="新豐"/>
    <meta property="og:novel:category" content="玄幻"/>
    <meta property="og:novel:book_name" content="我咋就天下無敵了"/>
</head>
<body>
<div class="bookinfo">
    <table>
        <tr>
            <td><img src="//p.69shuba.tw/344/344710/344710s.jpg" alt="我咋就天下無敵了"/></td>
            <td class="info">
                <h1>我咋就天下無敵了</h1>
                <p>作者：<a href="/author/test/">新豐</a></p>
                <p>類別：<a href="/fenlei/xuanhuan/1/">玄幻</a></p>
                <p>狀態：連載 / 字數：101 萬字</p>
                <p>更新：2026-05-26 05:10:42</p>
                <p id="lastchapter-row">最新：<a href="/read/344710/4013728">第285章 看到前輩，態度要好</a></p>
            </td>
        </tr>
    </table>
    <table class="book-op">
        <tr>
            <td><a href="javascript:;">加入書架</a></td>
            <td><a href="/indexlist/344710/">章節目錄</a></td>
            <td><a href="/read/344710/1368685">立即閱讀</a></td>
        </tr>
    </table>
</div>
<div class="intro"><p>這是一個關於武道的故事。</p></div>
</body>
</html>
"""

STORY_INFO_COMPLETED_HTML = """
<html>
<head>
    <meta property="og:novel:status" content="完結"/>
</head>
<body>
<div class="bookinfo">
    <table>
        <tr>
            <td><img src="//p.69shuba.tw/test/test.jpg"/></td>
            <td class="info">
                <h1>完結的小說</h1>
                <p>作者：<a href="#">某作者</a></p>
                <p>類別：<a href="#">都市</a></p>
                <p>狀態：完結</p>
            </td>
        </tr>
    </table>
    <table class="book-op"><tr><td><a href="/indexlist/12345/">章節目錄</a></td></tr></table>
</div>
</body>
</html>
"""

# OG-meta-only fallback test
STORY_INFO_MINIMAL_HTML = """
<html>
<head>
    <meta property="og:novel:status" content="連載"/>
    <meta property="og:novel:author" content="Fallback Author"/>
    <meta property="og:novel:category" content="科幻"/>
    <meta property="og:novel:book_name" content="Fallback Title"/>
</head>
<body>
<div class="bookinfo">
    <table><tr><td class="info"></td></tr></table>
</div>
</body>
</html>
"""

CHAPTER_LIST_HTML = """
<html>
<body>
<main>
    <div class="lb_mulu">
        <ul class="last9">
            <li class="title">
                <a href="/book/344710/">返回《我咋就天下無敵了》簡介</a>
            </li>
            <li>
                <a href="/read/344710/1368685" title="第1章 這是高手">第1章 這是高手</a>
            </li>
            <li class="even">
                <span class="protected-chapter-link" 
                      data-cid-url="/read/344710/1368686" 
                      data-title="第2章 禮貌的學生">
                    第2章 禮貌的學生
                </span>
            </li>
            <li>
                <a href="/read/344710/1368687" title="第3章 本地人">第3章 本地人</a>
            </li>
            <li class="more"><a href="/indexlist/344710/">更多章節>></a></li>
        </ul>
    </div>
    <div class="index-container">
        <select id="indexselect-top">
            <option value="/indexlist/344710/" selected>1 - 100章</option>
            <option value="/indexlist/344710/2/">101 - 200章</option>
            <option value="/indexlist/344710/3/">201 - 285章</option>
        </select>
        <a class="index-container-btn" id="index-next-top" href="/indexlist/344710/2/">下一页</a>
    </div>
</main>
</body>
</html>
"""

CHAPTER_LIST_LAST_PAGE_HTML = """
<html>
<body>
<main>
    <div class="lb_mulu">
        <ul class="last9">
            <li class="title"><a href="/book/999/">返回簡介</a></li>
            <li><a href="/read/999/5001">第201章 大結局</a></li>
        </ul>
    </div>
    <div class="index-container">
        <select id="indexselect-top">
            <option value="/indexlist/999/">1 - 100章</option>
            <option value="/indexlist/999/2/">101 - 200章</option>
            <option value="/indexlist/999/3/" selected>201 - 210章</option>
        </select>
        <span class="index-container-btn disabled-btn" id="index-prev-top-disabled">没有了</span>
    </div>
</main>
</body>
</html>
"""

CHAPTER_CONTENT_HTML = """
<html>
<body>
<main>
    <div>
        <h1 class="nr_title" id="nr_title">
            第1章 這是高手，絕對是高手(1 / 1)
        </h1>
        <div id="nr" class="nr_nr">
            <div id="nr1">
                <p>永安城，吉利碼頭。</p>
                <p>夜幕。</p>
                <p>火光閃爍，打殺聲一片。</p>
                <div class="reader-ad"><script>loadAdv(1, 2);</script></div>
                <p>"衝啊，給我打退他們。"</p>
                <p>他不是這世界的人。</p>
            </div>
        </div>
        <nav class="nr_page">
            <table>
                <tr>
                    <td class="prev"><a id="pb_prev" href="/book/344710/">上一章</a></td>
                    <td class="mulu"><a id="pb_mulu" href="/indexlist/344710/">目錄</a></td>
                    <td class="next"><a id="pb_next" href="/read/344710/1368686">下一章</a></td>
                </tr>
            </table>
        </nav>
    </div>
</main>
</body>
</html>
"""

CHAPTER_CONTENT_NO_NAV_HTML = """
<html>
<body>
<div>
    <h1 id="nr_title">只有標題(1 / 2)</h1>
    <div id="nr1">
        <p>一段內容。</p>
        <script>bad_script();</script>
        <p>另一段。</p>
    </div>
</div>
</body>
</html>
"""

HOT_STORIES_HTML = """
<html>
<body>
<div class="s_m">
    <p class="c_big_border">熱門書籍</p>
    <div class="sort_top">
        <table>
            <tr>
                <td><img src="//p.69shuba.tw/cover.jpg"/></td>
                <td>
                    <a class="s_title" href="/book/111/">熱門小說A</a>
                    <a class="s_intro">這是介紹文字</a>
                </td>
            </tr>
        </table>
    </div>
    <div class="s_list">
        <a href="/book/222/">作者B：《小說B》</a>
        <a href="/book/333/">作者C：《小說C》</a>
    </div>
</div>
<div class="s_m">
    <p class="c_big_border">玄幻</p>
    <div class="s_list">
        <a href="/book/444/">作者D：《幻想故事》</a>
    </div>
</div>
</body>
</html>
"""

SEARCH_RESULTS_HTML = """
<html>
<body>
<div class="newbox">
    <ul>
        <li><a href="/book/111/">搜索結果A</a><span>玄幻/作者X</span></li>
        <li><a href="/book/222/">搜索結果B</a><span>都市/作者Y</span></li>
    </ul>
</div>
</body>
</html>
"""


# ─── Story Info Tests ───

class TestParseStoryInfo:
    def test_basic_fields(self, parser):
        result = parser.parse_story_info(STORY_INFO_HTML)
        assert result.title_zh == "我咋就天下無敵了"
        assert result.author == "新豐"
        assert result.genre == "玄幻"
        assert result.status_raw == "連載"

    def test_cover_url_has_protocol(self, parser):
        result = parser.parse_story_info(STORY_INFO_HTML)
        assert result.cover_url is not None
        assert result.cover_url.startswith("https://")
        assert "344710s.jpg" in result.cover_url

    def test_description(self, parser):
        result = parser.parse_story_info(STORY_INFO_HTML)
        assert result.description is not None
        assert "武道" in result.description

    def test_latest_chapter(self, parser):
        result = parser.parse_story_info(STORY_INFO_HTML)
        assert result.latest_chapter_title == "第285章 看到前輩，態度要好"
        assert result.latest_chapter_url == "/read/344710/4013728"

    def test_chapter_list_url(self, parser):
        result = parser.parse_story_info(STORY_INFO_HTML)
        assert result.chapter_list_url == "/indexlist/344710/"

    def test_completed_status(self, parser):
        result = parser.parse_story_info(STORY_INFO_COMPLETED_HTML)
        assert result.status_raw == "完結"
        assert result.title_zh == "完結的小說"

    def test_og_meta_fallback(self, parser):
        result = parser.parse_story_info(STORY_INFO_MINIMAL_HTML)
        assert result.author == "Fallback Author"
        assert result.genre == "科幻"
        assert result.status_raw == "連載"


# ─── Chapter List Tests ───

class TestParseChapterList:
    def test_parses_normal_links(self, parser):
        result = parser.parse_chapter_list(CHAPTER_LIST_HTML)
        normal_chapters = [c for c in result.chapters if "/1368685" in c.url]
        assert len(normal_chapters) == 1
        assert normal_chapters[0].title == "第1章 這是高手"

    def test_parses_protected_chapters(self, parser):
        result = parser.parse_chapter_list(CHAPTER_LIST_HTML)
        protected = [c for c in result.chapters if "/1368686" in c.url]
        assert len(protected) == 1
        assert "禮貌" in protected[0].title

    def test_skips_title_and_more_rows(self, parser):
        result = parser.parse_chapter_list(CHAPTER_LIST_HTML)
        # Should have exactly 3 chapters (not title or more rows)
        assert len(result.chapters) == 3

    def test_pagination_next_page(self, parser):
        result = parser.parse_chapter_list(CHAPTER_LIST_HTML)
        assert result.next_page_url == "/indexlist/344710/2/"

    def test_pagination_total_pages(self, parser):
        result = parser.parse_chapter_list(CHAPTER_LIST_HTML)
        assert result.total_pages == 3

    def test_last_page_no_next(self, parser):
        result = parser.parse_chapter_list(CHAPTER_LIST_LAST_PAGE_HTML)
        assert result.next_page_url is None
        assert len(result.chapters) == 1


# ─── Chapter Content Tests ───

class TestParseChapterContent:
    def test_title_without_pagination_suffix(self, parser):
        result = parser.parse_chapter_content(CHAPTER_CONTENT_HTML)
        assert result.title == "第1章 這是高手，絕對是高手"
        assert "(1 / 1)" not in result.title

    def test_content_paragraphs(self, parser):
        result = parser.parse_chapter_content(CHAPTER_CONTENT_HTML)
        assert "永安城，吉利碼頭。" in result.content
        assert "夜幕。" in result.content
        assert "衝啊" in result.content
        assert "他不是這世界的人。" in result.content

    def test_ads_removed(self, parser):
        result = parser.parse_chapter_content(CHAPTER_CONTENT_HTML)
        assert "loadAdv" not in result.content
        assert "reader-ad" not in result.content

    def test_navigation_links(self, parser):
        result = parser.parse_chapter_content(CHAPTER_CONTENT_HTML)
        assert result.prev_url == "/book/344710/"
        assert result.next_url == "/read/344710/1368686"

    def test_scripts_removed(self, parser):
        result = parser.parse_chapter_content(CHAPTER_CONTENT_NO_NAV_HTML)
        assert "bad_script" not in result.content
        assert "一段內容。" in result.content
        assert "另一段。" in result.content

    def test_title_pagination_suffix_removed(self, parser):
        result = parser.parse_chapter_content(CHAPTER_CONTENT_NO_NAV_HTML)
        assert result.title == "只有標題"

    def test_no_nav_returns_none(self, parser):
        result = parser.parse_chapter_content(CHAPTER_CONTENT_NO_NAV_HTML)
        assert result.prev_url is None
        assert result.next_url is None


# ─── Hot Stories Tests ───

class TestParseHotStories:
    def test_finds_hot_section(self, parser):
        result = parser.parse_hot_stories(HOT_STORIES_HTML)
        # Should find stories from 熱門書籍 section only (not 玄幻)
        assert len(result) >= 3

    def test_featured_story_has_cover(self, parser):
        result = parser.parse_hot_stories(HOT_STORIES_HTML)
        featured = result[0]
        assert featured.title == "熱門小說A"
        assert featured.cover_url is not None
        assert featured.cover_url.startswith("https://")

    def test_list_stories_parsed(self, parser):
        result = parser.parse_hot_stories(HOT_STORIES_HTML)
        titles = [s.title for s in result]
        assert "小說B" in titles
        assert "小說C" in titles

    def test_author_extracted_from_list(self, parser):
        result = parser.parse_hot_stories(HOT_STORIES_HTML)
        b_story = [s for s in result if s.title == "小說B"][0]
        assert b_story.author == "作者B"


# ─── Search Results Tests ───

class TestParseSearchResults:
    def test_finds_results(self, parser):
        result = parser.parse_search_results(SEARCH_RESULTS_HTML)
        assert len(result) == 2

    def test_result_fields(self, parser):
        result = parser.parse_search_results(SEARCH_RESULTS_HTML)
        assert result[0].title == "搜索結果A"
        assert result[0].url == "/book/111/"

    def test_author_extraction(self, parser):
        result = parser.parse_search_results(SEARCH_RESULTS_HTML)
        assert result[0].author == "作者X"
