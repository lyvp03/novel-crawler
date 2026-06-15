import os
import importlib
import pytest
import pytest_asyncio
from datetime import datetime, timezone
from bson import ObjectId
from pymongo.errors import DuplicateKeyError

@pytest.fixture(scope="module", autouse=True)
def setup_integration_env():
    # Clean any mock values left in environment variables by previous unit tests
    for key in ["MONGODB_URI", "DB_NAME", "TELEGRAM_BOT_TOKEN", "REQUEST_DELAY_SECONDS", "MAX_RETRIES", "ONGOING_CHECK_INTERVAL_HOURS", "ALLOWED_USER_IDS"]:
        os.environ.pop(key, None)

    # Force reload config so that it reads the real .env file from disk at test run time
    import crawler.config
    importlib.reload(crawler.config)

    # Also reload connection to ensure it binds to the freshly loaded config
    import crawler.infrastructure.db.connection
    importlib.reload(crawler.infrastructure.db.connection)

from crawler.infrastructure.db.connection import get_db, close_db, create_indexes

# Cleanup database connection after each integration test
@pytest_asyncio.fixture(autouse=True)
async def cleanup_db_connection():
    yield
    await close_db()

@pytest.mark.asyncio
async def test_mongodb_connection_and_indexes():
    # 1. Verify DB is connected and not None
    db = get_db()
    assert db is not None
    
    # 2. Re-create indexes
    await create_indexes()
    
    # Verify indexes on chapters_raw
    chapters_raw_indexes = await db["chapters_raw"].index_information()
    assert "story_id_1_chapter_no_1" in chapters_raw_indexes
    assert chapters_raw_indexes["story_id_1_chapter_no_1"].get("unique") is True
    
    # Verify indexes on crawl_jobs
    crawl_jobs_indexes = await db["crawl_jobs"].index_information()
    assert "story_id_1" in crawl_jobs_indexes
    assert crawl_jobs_indexes["story_id_1"].get("unique") is True
    assert "next_crawl_at_1" in crawl_jobs_indexes

@pytest.mark.asyncio
async def test_chapters_raw_unique_constraint():
    db = get_db()
    collection = db["chapters_raw"]
    
    # Clear test collection to ensure fresh state
    await collection.delete_many({})
    
    story_id = ObjectId()
    doc1 = {
        "story_id": story_id,
        "chapter_no": 1,
        "title_zh": "Ch 1",
        "content_zh": "Content 1",
        "source_url": "url1",
        "status": "pending",
        "crawled_at": datetime.now(timezone.utc)
    }
    
    # Insert first chapter
    await collection.insert_one(doc1)
    
    # Try to insert identical key copy (should raise DuplicateKeyError)
    doc2 = doc1.copy()
    if "_id" in doc2:
        del doc2["_id"]
        
    with pytest.raises(DuplicateKeyError):
        await collection.insert_one(doc2)
        
    # Cleanup inserts
    await collection.delete_many({"story_id": story_id})

@pytest.mark.asyncio
async def test_crawl_jobs_unique_constraint():
    db = get_db()
    collection = db["crawl_jobs"]
    
    # Clean up collection first
    await collection.delete_many({})
    
    story_id = ObjectId()
    doc1 = {
        "story_id": story_id,
        "status": "idle",
        "last_chapter_no": 0,
        "next_crawl_at": datetime.now(timezone.utc),
        "consecutive_errors": 0
    }
    
    # Insert first job
    await collection.insert_one(doc1)
    
    # Try to insert duplicate story_id job
    doc2 = doc1.copy()
    if "_id" in doc2:
        del doc2["_id"]
        
    with pytest.raises(DuplicateKeyError):
        await collection.insert_one(doc2)
        
    # Cleanup inserts
    await collection.delete_many({"story_id": story_id})
