import re
import httpx
from typing import Optional

from deep_translator import GoogleTranslator
from crawler.utils.logger import get_logger
from crawler import config

logger = get_logger(__name__)

# Regex to detect Chinese characters (CJK Unified Ideographs)
_CJK_REGEX = re.compile(r"[\u4e00-\u9fff\u3400-\u4dbf]")

# Maximum text length for Google Translate free API
_GOOGLE_MAX_CHARS = 4500

# Mimo API constants
_MIMO_TRANSLATE_PROMPT = (
    "Bạn là một dịch giả chuyên nghiệp tiếng Trung → tiếng Việt cho tiểu thuyết. "
    "Dịch đoạn văn sau sang tiếng Việt. Giữ nguyên tên riêng (người, địa danh) "
    "nếu không có bản dịch phổ biến. Chỉ trả về bản dịch, không giải thích.\n\n"
)


def is_chinese(text: str) -> bool:
    """Check if a string contains Chinese characters."""
    return bool(_CJK_REGEX.search(text))


async def translate_zh_to_vi(text: str, use_mimo_fallback: bool = True) -> str:
    """Translate Chinese text to Vietnamese.
    
    Strategy:
    1. Try Google Translate (free, via deep-translator)
    2. If Google fails AND Mimo API key is configured, fall back to Mimo API
    3. If both fail, return original text with a warning
    
    For long texts, splits into chunks to stay within API limits.
    
    Args:
        text: Chinese text to translate
        use_mimo_fallback: Whether to try Mimo API if Google fails
        
    Returns:
        Translated Vietnamese text, or original text if all methods fail
    """
    if not text or not text.strip():
        return text

    if not is_chinese(text):
        logger.debug("Text does not contain Chinese characters, returning as-is")
        return text

    # Try Google Translate first
    try:
        result = await _translate_google(text)
        if result and result.strip():
            return result
    except Exception as e:
        logger.warning(f"Google Translate failed: {e}")

    # Fallback to Mimo API
    if use_mimo_fallback and config.MIMO_API_KEY:
        try:
            result = await _translate_mimo(text)
            if result and result.strip():
                return result
        except Exception as e:
            logger.warning(f"Mimo API translation failed: {e}")

    logger.error(f"All translation methods failed for text (first 50 chars): {text[:50]}...")
    return text  # Return original as last resort


async def _translate_google(text: str) -> str:
    """Translate using Google Translate via deep-translator.
    
    Handles long text by splitting into chunks.
    deep-translator's GoogleTranslator is synchronous, 
    but wrapping it here for consistency.
    """
    if len(text) <= _GOOGLE_MAX_CHARS:
        translator = GoogleTranslator(source="zh-CN", target="vi")
        return translator.translate(text)

    # Split long text into chunks by paragraphs
    chunks = _split_text(text, _GOOGLE_MAX_CHARS)
    translated_chunks = []
    translator = GoogleTranslator(source="zh-CN", target="vi")
    
    for chunk in chunks:
        translated = translator.translate(chunk)
        if translated:
            translated_chunks.append(translated)
        else:
            translated_chunks.append(chunk)  # Keep original if chunk fails

    return "\n".join(translated_chunks)


async def _translate_mimo(text: str) -> str:
    """Translate using Mimo API (OpenAI-compatible endpoint).
    
    Uses the chat completions API with a translation prompt.
    """
    if not config.MIMO_API_KEY:
        raise ValueError("MIMO_API_KEY is not configured")

    url = f"{config.MIMO_BASE_URL}/chat/completions"
    headers = {
        "Authorization": f"Bearer {config.MIMO_API_KEY}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": config.MIMO_MODEL,
        "messages": [
            {"role": "system", "content": _MIMO_TRANSLATE_PROMPT},
            {"role": "user", "content": text},
        ],
        "temperature": 0.3,
        "max_tokens": len(text) * 3,  # Vietnamese text is typically longer
    }

    async with httpx.AsyncClient(timeout=60.0) as client:
        response = await client.post(url, json=payload, headers=headers)
        response.raise_for_status()
        data = response.json()

    # Extract translated text from the response
    choices = data.get("choices", [])
    if choices:
        content = choices[0].get("message", {}).get("content", "")
        return content.strip()

    raise ValueError("Empty response from Mimo API")


def _split_text(text: str, max_len: int) -> list[str]:
    """Split text into chunks, preferring paragraph boundaries.
    
    Tries to split on double newlines first, then single newlines,
    then by max_len if necessary.
    """
    if len(text) <= max_len:
        return [text]

    chunks: list[str] = []
    paragraphs = text.split("\n")
    current_chunk = ""

    for para in paragraphs:
        # If adding this paragraph exceeds the limit, save current and start new
        if current_chunk and len(current_chunk) + len(para) + 1 > max_len:
            chunks.append(current_chunk)
            current_chunk = para
        else:
            current_chunk = current_chunk + "\n" + para if current_chunk else para

    if current_chunk:
        chunks.append(current_chunk)

    # Handle case where a single paragraph is too long
    final_chunks: list[str] = []
    for chunk in chunks:
        if len(chunk) <= max_len:
            final_chunks.append(chunk)
        else:
            # Force split by max_len
            for i in range(0, len(chunk), max_len):
                final_chunks.append(chunk[i:i + max_len])

    return final_chunks
