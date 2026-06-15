import os
import importlib
import pytest
import pytest_asyncio
from datetime import datetime, timezone, timedelta
from bson import ObjectId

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

from crawler.infrastructure.db.connection import get_db, close_db
from crawler.repository.story_repo import StoryRepository
from crawler.repository.chapter_repo import ChapterRepository
from crawler.repository.crawl_job_repo import CrawlJobRepository
from crawler.domain.entities import Story, ChapterRaw, CrawlJob
from crawler.domain.enums import StoryStatus, ChapterStatus, CrawlStatus
from crawler.dto.chapter_dto import ChapterCreateDTO

@pytest_asyncio.fixture(autouse=True)
async def cleanup_db():
    db = get_db()
    await db["stories"].delete_many({})
    await db["chapters_raw"].delete_many({})
    await db["crawl_jobs"].delete_many({})
    yield
    await db["stories"].delete_many({})
    await db["chapters_raw"].delete_many({})
    await db["crawl_jobs"].delete_many({})
    await close_db()

@pytest.mark.asyncio
async def test_story_repo_operations():
    db = get_db()
    repo = StoryRepository(db["stories"])
    
    story = Story(
        title_zh="Legendary Story",
        source_url="http://example.com/story/123",
        status=StoryStatus.ONGOING
    )
    
    # 1. Upsert new story
    story_id = await repo.upsert_story(story)
    assert isinstance(story_id, ObjectId)
    
    # 2. Find by URL
    found = await repo.find_by_source_url("http://example.com/story/123")
    assert found is not None
    assert found["title_zh"] == "Legendary Story"
    assert found["status"] == "ongoing"
    
    # 3. Find by status
    ongoing_stories = await repo.find_by_status(StoryStatus.ONGOING)
    assert len(ongoing_stories) == 1
    completed_stories = await repo.find_by_status(StoryStatus.COMPLETED)
    assert len(completed_stories) == 0
    
    # 4. Upsert modify existing story fields
    story.id = str(story_id)
    story.title_vi = "Truyen Huyen Thoai"
    story.status = StoryStatus.COMPLETED
    story_id_2 = await repo.upsert_story(story)
    assert story_id_2 == story_id
    
    updated = await repo.find_by_id(str(story_id))
    assert updated["title_vi"] == "Truyen Huyen Thoai"
    assert updated["status"] == "completed"
    
    # 5. Update total chapters
    await repo.update_total_chapters(story_id, 150)
    final_story = await repo.find_by_id(str(story_id))
    assert final_story["total_chapters"] == 150
    
    # 6. Find all
    all_stories = await repo.find_all()
    assert len(all_stories) == 1

@pytest.mark.asyncio
async def test_chapter_repo_operations():
    db = get_db()
    repo = ChapterRepository(db["chapters_raw"])
    story_id = str(ObjectId())
    
    # 1. Upsert chapters
    dto1 = ChapterCreateDTO(
        story_id=story_id,
        chapter_no=1,
        title_zh="Ch 1",
        content_zh="Content 1",
        source_url="http://example.com/ch/1",
        status=ChapterStatus.PENDING
    )
    await repo.upsert_chapter(dto1)
    
    dto2 = ChapterCreateDTO(
        story_id=story_id,
        chapter_no=2,
        title_zh="Ch 2",
        content_zh="Content 2",
        source_url="http://example.com/ch/2",
        status=ChapterStatus.TRANSLATED
    )
    await repo.upsert_chapter(dto2)
    
    # 2. Verify duplicate upsert updates fields instead of duplicating
    dto2_modified = ChapterCreateDTO(
        story_id=story_id,
        chapter_no=2,
        title_zh="Ch 2 Modified",
        content_zh="Content 2",
        source_url="http://example.com/ch/2",
        status=ChapterStatus.PENDING # changed status back to pending
    )
    await repo.upsert_chapter(dto2_modified)
    
    # 3. Count
    count = await repo.count_by_story(story_id)
    assert count == 2
    
    # 4. Max chapter
    max_no = await repo.find_max_chapter_no(story_id)
    assert max_no == 2
    
    # 5. Find pending (should return both now sorted by chapter_no)
    pending = await repo.find_pending(story_id)
    assert len(pending) == 2
    assert pending[0]["chapter_no"] == 1
    assert pending[1]["chapter_no"] == 2
    assert pending[1]["title_zh"] == "Ch 2 Modified"

@pytest.mark.asyncio
async def test_crawl_job_repo_operations_and_pause():
    db = get_db()
    repo = CrawlJobRepository(db["crawl_jobs"])
    story_id = ObjectId()
    
    # 1. Insert job
    job = CrawlJob(
        story_id=str(story_id),
        status=CrawlStatus.IDLE,
        next_crawl_at=datetime.now(timezone.utc) - timedelta(minutes=1)
    )
    from crawler.infrastructure.db.mongo_models import crawl_job_to_doc
    job_id = await repo.insert(crawl_job_to_doc(job))
    
    # 2. Find by story
    found = await repo.find_by_story(story_id)
    assert found is not None
    assert str(found["_id"]) == str(job_id)
    
    # 3. Find due
    due_jobs = await repo.find_due()
    assert len(due_jobs) == 1
    assert str(due_jobs[0]["_id"]) == str(job_id)
    
    # 4. Set running
    await repo.set_running(job_id)
    running_job = await repo.find_by_id(str(job_id))
    assert running_job["status"] == "running"
    
    # Due jobs should now be empty (since status is running)
    due_jobs_after = await repo.find_due()
    assert len(due_jobs_after) == 0
    
    # 5. Set done
    await repo.set_done(job_id, last_chapter_no=45)
    done_job = await repo.find_by_id(str(job_id))
    assert done_job["status"] == "idle"
    assert done_job["last_chapter_no"] == 45
    assert done_job["consecutive_errors"] == 0
    assert done_job["next_crawl_at"] is not None
    
    # 6. Set error and auto-pause check
    # Call error 4 times (should keep state as ERROR)
    for i in range(4):
        await repo.set_error(job_id, f"Error {i}")
        err_job = await repo.find_by_id(str(job_id))
        assert err_job["consecutive_errors"] == i + 1
        assert err_job["status"] == "error"
        
    # The 5th error triggers PAUSE and schedules +24h
    await repo.set_error(job_id, "Fifth fatal error")
    paused_job = await repo.find_by_id(str(job_id))
    assert paused_job["consecutive_errors"] == 5
    assert paused_job["status"] == "paused"
    
    # Verify next_crawl_at is roughly 24 hours away
    now = datetime.now(timezone.utc)
    delta = paused_job["next_crawl_at"].replace(tzinfo=timezone.utc) - now
    assert 23 < delta.total_seconds() / 3600 <= 24
