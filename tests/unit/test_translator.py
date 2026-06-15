"""Unit tests for translate.py.

Tests Chinese detection, text splitting, and translation with mocked APIs.
"""
import pytest
from unittest.mock import patch, MagicMock, AsyncMock
from crawler.infrastructure.translator.translate import (
    is_chinese,
    translate_zh_to_vi,
    _split_text,
)


# ─── is_chinese Tests ───

class TestIsChinese:
    def test_pure_chinese(self):
        assert is_chinese("你好世界") is True

    def test_mixed_chinese_english(self):
        assert is_chinese("Hello 世界") is True

    def test_pure_english(self):
        assert is_chinese("Hello World") is False

    def test_pure_numbers(self):
        assert is_chinese("12345") is False

    def test_empty_string(self):
        assert is_chinese("") is False

    def test_japanese_kanji_shared(self):
        # Japanese kanji that overlap with CJK range
        assert is_chinese("漢字") is True

    def test_punctuation_only(self):
        assert is_chinese("，。！？") is False


# ─── _split_text Tests ───

class TestSplitText:
    def test_short_text_no_split(self):
        result = _split_text("短文本", 100)
        assert result == ["短文本"]

    def test_split_by_paragraphs(self):
        text = "段落一\n段落二\n段落三"
        result = _split_text(text, 10)
        # Each paragraph is short enough, should split into separate chunks
        assert len(result) >= 2

    def test_very_long_paragraph_force_split(self):
        text = "a" * 100
        result = _split_text(text, 30)
        assert len(result) == 4  # 100/30 = 3.33 → 4 chunks
        assert all(len(c) <= 30 for c in result)

    def test_preserves_content(self):
        text = "段落一\n段落二\n段落三"
        result = _split_text(text, 10)
        combined = "\n".join(result)
        assert "段落一" in combined
        assert "段落二" in combined
        assert "段落三" in combined


# ─── translate_zh_to_vi Tests ───

class TestTranslateZhToVi:
    @pytest.mark.asyncio
    async def test_empty_string_returns_empty(self):
        result = await translate_zh_to_vi("")
        assert result == ""

    @pytest.mark.asyncio
    async def test_non_chinese_returns_as_is(self):
        result = await translate_zh_to_vi("Hello World 123")
        assert result == "Hello World 123"

    @pytest.mark.asyncio
    @patch("crawler.infrastructure.translator.translate.GoogleTranslator")
    async def test_google_translate_success(self, mock_translator_class):
        mock_instance = MagicMock()
        mock_instance.translate.return_value = "Xin chào thế giới"
        mock_translator_class.return_value = mock_instance

        result = await translate_zh_to_vi("你好世界")
        assert result == "Xin chào thế giới"
        mock_translator_class.assert_called_once_with(source="zh-CN", target="vi")

    @pytest.mark.asyncio
    @patch("crawler.infrastructure.translator.translate.config")
    @patch("crawler.infrastructure.translator.translate.GoogleTranslator")
    async def test_google_fail_mimo_fallback(self, mock_translator_class, mock_config):
        # Google fails
        mock_instance = MagicMock()
        mock_instance.translate.side_effect = Exception("Google API error")
        mock_translator_class.return_value = mock_instance

        # Mimo config
        mock_config.MIMO_API_KEY = "test-key"
        mock_config.MIMO_BASE_URL = "https://api.mimo.test/v1"
        mock_config.MIMO_MODEL = "mimo-v2.5-pro"

        # Mock Mimo API response
        with patch("crawler.infrastructure.translator.translate.httpx.AsyncClient") as mock_httpx:
            mock_response = MagicMock()
            mock_response.json.return_value = {
                "choices": [{"message": {"content": "Bản dịch từ Mimo"}}]
            }
            mock_response.raise_for_status = MagicMock()
            
            mock_client = AsyncMock()
            mock_client.post.return_value = mock_response
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=False)
            mock_httpx.return_value = mock_client

            result = await translate_zh_to_vi("你好世界")
            assert result == "Bản dịch từ Mimo"

    @pytest.mark.asyncio
    @patch("crawler.infrastructure.translator.translate.config")
    @patch("crawler.infrastructure.translator.translate.GoogleTranslator")
    async def test_all_fail_returns_original(self, mock_translator_class, mock_config):
        # Google fails
        mock_instance = MagicMock()
        mock_instance.translate.side_effect = Exception("Google fail")
        mock_translator_class.return_value = mock_instance

        # No Mimo key
        mock_config.MIMO_API_KEY = None

        result = await translate_zh_to_vi("你好世界")
        assert result == "你好世界"  # Returns original

    @pytest.mark.asyncio
    @patch("crawler.infrastructure.translator.translate.GoogleTranslator")
    async def test_long_text_split_and_translate(self, mock_translator_class):
        mock_instance = MagicMock()
        mock_instance.translate.side_effect = lambda t: f"translated:{t[:10]}"
        mock_translator_class.return_value = mock_instance

        # Create text longer than _GOOGLE_MAX_CHARS
        long_text = "\n".join(["段落" + str(i) + "的內容" for i in range(1000)])

        result = await translate_zh_to_vi(long_text)
        assert "translated:" in result
