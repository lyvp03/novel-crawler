import certifi

from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from crawler import config
from crawler.utils.logger import get_logger

logger = get_logger(__name__)

_client: AsyncIOMotorClient | None = None
_db: AsyncIOMotorDatabase | None = None

def get_db() -> AsyncIOMotorDatabase:
    """Return the database client singleton instance."""
    global _client, _db
    if _db is None:
        if not config.MONGODB_URI:
            raise ValueError("MONGODB_URI is not configured")
        if not config.DB_NAME:
            raise ValueError("DB_NAME is not configured")
        
        logger.info(f"Connecting to MongoDB database: {config.DB_NAME}")
        _client = AsyncIOMotorClient(
            config.MONGODB_URI,
            tlsCAFile=certifi.where(),
        )
        _db = _client[config.DB_NAME]
    return _db

async def close_db() -> None:
    """Close the database client singleton connection."""
    global _client, _db
    if _client is not None:
        logger.info("Closing MongoDB connection")
        _client.close()
        _client = None
        _db = None

async def create_indexes() -> None:
    """Create unique indexes and search indexes in MongoDB."""
    db = get_db()
    
    # 1. chapters_raw: unique on (story_id, chapter_no)
    logger.info("Creating index for chapters_raw: unique(story_id, chapter_no)")
    await db["chapters_raw"].create_index(
        [("story_id", 1), ("chapter_no", 1)],
        unique=True
    )
    
    # 2. crawl_jobs: unique on story_id
    logger.info("Creating index for crawl_jobs: unique(story_id)")
    await db["crawl_jobs"].create_index(
        [("story_id", 1)],
        unique=True
    )
    
    # 3. crawl_jobs: index on next_crawl_at
    logger.info("Creating index for crawl_jobs: next_crawl_at")
    await db["crawl_jobs"].create_index(
        [("next_crawl_at", 1)]
    )
    logger.info("MongoDB indexes created successfully")
