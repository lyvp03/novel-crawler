from telegram import InlineKeyboardButton, InlineKeyboardMarkup
from crawler.dto.story_dto import StorySearchResultDTO

def search_results_keyboard(results: list[StorySearchResultDTO]) -> InlineKeyboardMarkup:
    """Create a keyboard for selecting a search result (1-5 + Cancel)."""
    keyboard = []
    row = []
    
    number_emojis = ["1️⃣", "2️⃣", "3️⃣", "4️⃣", "5️⃣"]
    
    for i in range(min(len(results), 5)):
        row.append(InlineKeyboardButton(text=number_emojis[i], callback_data=f"select:{i}"))
        
    if row:
        keyboard.append(row)
        
    # Cancel button
    keyboard.append([InlineKeyboardButton(text="❌ Hủy", callback_data="cancel")])
    
    return InlineKeyboardMarkup(keyboard)

def story_confirm_keyboard(index: int) -> InlineKeyboardMarkup:
    """Create a keyboard to confirm crawling a story by index."""
    keyboard = [
        [
            InlineKeyboardButton(text="✅ Crawl về", callback_data=f"crawl_confirm:{index}"),
            InlineKeyboardButton(text="❌ Bỏ qua", callback_data="cancel")
        ]
    ]
    return InlineKeyboardMarkup(keyboard)

def genre_keyboard() -> InlineKeyboardMarkup:
    """Create a keyboard with 8 genres."""
    genres = [
        ("NgonTinh", "Ngôn Tình"),
        ("TienHiep", "Tiên Hiệp"),
        ("KiemHiep", "Kiếm Hiệp"),
        ("XuyenKhong", "Xuyên Không"),
        ("DiNang", "Dị Năng"),
        ("HuyenHuyen", "Huyền Huyễn"),
        ("DoThi", "Đô Thị"),
        ("KhoaHuyen", "Khoa Huyễn")
    ]
    
    keyboard = []
    for i in range(0, len(genres), 2):
        row = [
            InlineKeyboardButton(text=genres[i][1], callback_data=f"genre:{genres[i][0]}"),
            InlineKeyboardButton(text=genres[i+1][1], callback_data=f"genre:{genres[i+1][0]}")
        ]
        keyboard.append(row)
        
    return InlineKeyboardMarkup(keyboard)

def crawl_progress_keyboard(story_id: str) -> InlineKeyboardMarkup:
    """Create a keyboard for an ongoing crawl job."""
    keyboard = [
        [InlineKeyboardButton(text="⏸ Dừng crawl", callback_data=f"stop:{story_id}")]
    ]
    return InlineKeyboardMarkup(keyboard)
