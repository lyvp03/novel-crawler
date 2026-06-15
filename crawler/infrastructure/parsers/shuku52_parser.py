"""Parser for 52shuku (52书库) novel pages.

URL patterns:
    Book detail & chapter list: https://www.52shuku.net/yanqing/18_b/bkc2N.html
    Chapter content:            https://www.52shuku.net/yanqing/18_b/bkc2N_2.html
"""
from bs4 import BeautifulSoup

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


class Shuku52Parser(BaseParser):
    def _make_soup(self, html: str) -> BeautifulSoup:
        return BeautifulSoup(html, "html.parser")
        
    def parse_story_info(self, html: str) -> ParsedStoryInfo:
        soup = self._make_soup(html)
        title_zh = "Unknown"
        author = "Unknown"
        
        h1 = soup.find('h1', class_='article-title')
        if h1:
            full_title = h1.text.strip()
            if '_' in full_title:
                title_zh = full_title.split('_')[0]
                rest = full_title.split('_', 1)[1]
                if '【' in rest:
                    author = rest.split('【')[0]
                else:
                    author = rest
            else:
                title_zh = full_title
                
        genre = ""
        breadcrumbs = soup.find('div', class_='breadcrumbs')
        if breadcrumbs:
            a_tags = breadcrumbs.find_all('a')
            if len(a_tags) >= 2:
                genre = a_tags[1].text.replace('小说推荐', '').strip()
                
        status_raw = "完結"
        
        description = None
        article = soup.find('article', class_='article-content')
        if article:
            desc_lines = []
            for p in article.find_all('p', recursive=False):
                if p.get('class') and 'con_pc' in p.get('class'):
                    break
                text = p.text.strip()
                if text.startswith('所属专题：') or text.startswith('Tips：'):
                    continue
                if text:
                    desc_lines.append(text)
            if desc_lines:
                description = '\n'.join(desc_lines)
                
        return ParsedStoryInfo(
            title_zh=title_zh,
            author=author,
            genre=genre,
            status_raw=status_raw,
            cover_url=None,
            description=description,
        )

    def parse_chapter_list(self, html: str) -> ParsedChapterListPage:
        soup = self._make_soup(html)
        chapters = []
        
        chap_list = soup.find('ul', class_='list') or soup.find('div', class_='list')
        if chap_list:
            for a in chap_list.find_all('a'):
                title = a.text.strip()
                url = a.get('href', '')
                if url and title:
                    chapters.append(ParsedChapter(title=title, url=url))
                    
        return ParsedChapterListPage(
            chapters=chapters,
            next_page_url=None,
            total_pages=1,
        )

    def parse_chapter_content(self, html: str) -> ParsedChapterContent:
        soup = self._make_soup(html)
        title = ""
        h1 = soup.find('h1', class_='article-title')
        if h1:
            title = h1.text.strip()
            
        content = ""
        article = soup.find('article', class_='article-content')
        if article:
            paragraphs = []
            for p in article.find_all('p'):
                text = p.get_text().strip()
                if "52书库" in text and "www.52shuku.net" in text:
                    continue
                if text:
                    paragraphs.append(text)
            content = "\n".join(paragraphs)
            
        prev_url = None
        next_url = None
        prev_span = soup.find('span', class_='article-nav-prev')
        if prev_span:
            a = prev_span.find('a')
            if a: prev_url = a.get('href')
            
        next_span = soup.find('span', class_='article-nav-next')
        if next_span:
            a = next_span.find('a')
            if a: next_url = a.get('href')
            
        return ParsedChapterContent(
            title=title,
            content=content,
            prev_url=prev_url,
            next_url=next_url,
        )

    def parse_search_results(self, html: str) -> list[ParsedSearchResult]:
        soup = self._make_soup(html)
        results = []
        
        for article in soup.find_all('article', class_='excerpt'):
            h2 = article.find('h2')
            if not h2:
                continue
            a = h2.find('a')
            if not a:
                continue
                
            title = a.text.strip()
            # Remove the "1. " prefix if it exists
            if '. ' in title:
                title = title.split('. ', 1)[1]
                
            url = a.get('href', '')
            
            author = "Unknown"
            # Author is usually in the title like "Title_Author" or "Title_Author【完结】"
            if '_' in title:
                author_part = title.split('_', 1)[1]
                author = author_part.split('【')[0]
                title = title.split('_', 1)[0]
                
            results.append(ParsedSearchResult(
                title=title,
                url=url,
                author=author
            ))
            
        return results

    def parse_hot_stories(self, html: str) -> list[ParsedHotStory]:
        return []

    def parse_genre_stories(self, html: str) -> list[ParsedGenreStory]:
        return []
