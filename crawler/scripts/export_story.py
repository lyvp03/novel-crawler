import asyncio
import os
import argparse
from motor.motor_asyncio import AsyncIOMotorClient
from bson import ObjectId
import re

from crawler import config
from crawler.utils.logger import get_logger

logger = get_logger("export_story")

def sanitize_filename(name: str) -> str:
    """Loại bỏ các ký tự không hợp lệ cho tên file/thư mục trên Windows/Linux."""
    return re.sub(r'[\\/*?:"<>|]', "", name).strip()

async def export_story(story_id_str: str):
    """Xuất nội dung truyện (bản dịch) ra cấu trúc thư mục."""
    try:
        story_id = ObjectId(story_id_str)
    except Exception:
        logger.error(f"ID truyện không hợp lệ: {story_id_str}")
        return

    # Kết nối MongoDB
    client = AsyncIOMotorClient(config.MONGODB_URI)
    db = client[config.DB_NAME]
    
    # 1. Lấy thông tin truyện
    story = await db["stories"].find_one({"_id": story_id})
    if not story:
        logger.error(f"Không tìm thấy truyện với ID: {story_id_str}")
        client.close()
        return

    # Ưu tiên title_vi, nếu không có thì lấy title_zh
    story_name = story.get("title_vi") or story.get("title_zh") or "Unknown Story"
    folder_name = sanitize_filename(story_name)
    
    # Thư mục gốc xuất file
    base_export_dir = os.path.join(os.getcwd(), "exports", folder_name)
    os.makedirs(base_export_dir, exist_ok=True)
    
    logger.info(f"Start export: {story_name} -> {base_export_dir}")
    
    # 2. Lấy danh sách các chương đã dịch
    cursor = db["chapters_translated"].find({"story_id": story_id}).sort("chapter_no", 1)
    
    exported_count = 0
    async for chapter in cursor:
        chap_no = chapter.get("chapter_no", 0)
        content_vi = chapter.get("content_vi", "")
        
        if not content_vi:
            continue
            
        # Tạo thư mục cho chương
        chap_folder_name = f"Chương {chap_no}"
        chap_folder_path = os.path.join(base_export_dir, chap_folder_name)
        os.makedirs(chap_folder_path, exist_ok=True)
        
        # Ghi nội dung vào chapter-content.txt
        file_path = os.path.join(chap_folder_path, "chapter-content.txt")
        
        # Thêm tiêu đề tiếng việt vào đầu file (tùy chọn, hiện tại chỉ ghi nội dung)
        # title_vi = chapter.get("title_vi", f"Chương {chap_no}")
        # full_content = f"{title_vi}\n\n{content_vi}"
        
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(content_vi)
            
        exported_count += 1
        if exported_count % 50 == 0:
            logger.info(f"Exported {exported_count} chapters...")
            
    logger.info(f"Done! Exported {exported_count} chapters to: {base_export_dir}")
    client.close()

def main():
    parser = argparse.ArgumentParser(description="Export truyện đã dịch ra thư mục")
    parser.add_argument("story_id", help="ID của truyện cần export (VD: 6a1ea504533a52de7d36fe25)")
    args = parser.parse_args()
    
    asyncio.run(export_story(args.story_id))

if __name__ == "__main__":
    main()
