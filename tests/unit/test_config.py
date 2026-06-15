import os
import importlib
import pytest
import dotenv
import crawler.config

@pytest.fixture(autouse=True)
def mock_dotenv(monkeypatch):
    # Mock load_dotenv so it does not read the actual .env file from disk during tests
    monkeypatch.setattr(dotenv, "load_dotenv", lambda *args, **kwargs: None)

def test_config_defaults(monkeypatch):
    # Set required environment variables so it doesn't fail import validation
    monkeypatch.setenv("MONGODB_URI", "mongodb://localhost:27017")
    monkeypatch.setenv("DB_NAME", "test_db")
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "123:token")
    
    # Remove optional variables if they were already in the environment to test defaults
    monkeypatch.delenv("REQUEST_DELAY_SECONDS", raising=False)
    monkeypatch.delenv("MAX_RETRIES", raising=False)
    monkeypatch.delenv("ONGOING_CHECK_INTERVAL_HOURS", raising=False)
    monkeypatch.delenv("ALLOWED_USER_IDS", raising=False)
    
    # Reload config module
    importlib.reload(crawler.config)
    
    # Verify defaults
    assert crawler.config.MONGODB_URI == "mongodb://localhost:27017"
    assert crawler.config.DB_NAME == "test_db"
    assert crawler.config.TELEGRAM_BOT_TOKEN == "123:token"
    assert crawler.config.REQUEST_DELAY_SECONDS == 1.5
    assert crawler.config.MAX_RETRIES == 3
    assert crawler.config.ONGOING_CHECK_INTERVAL_HOURS == 6
    assert crawler.config.ALLOWED_USER_IDS == set()

def test_config_loads_custom_env(monkeypatch):
    monkeypatch.setenv("MONGODB_URI", "mongodb://localhost:27017/custom")
    monkeypatch.setenv("DB_NAME", "custom_db")
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "456:custom_token")
    monkeypatch.setenv("REQUEST_DELAY_SECONDS", "2.5")
    monkeypatch.setenv("MAX_RETRIES", "5")
    monkeypatch.setenv("ONGOING_CHECK_INTERVAL_HOURS", "12")
    monkeypatch.setenv("ALLOWED_USER_IDS", "111,222, 333")
    
    importlib.reload(crawler.config)
    
    assert crawler.config.MONGODB_URI == "mongodb://localhost:27017/custom"
    assert crawler.config.DB_NAME == "custom_db"
    assert crawler.config.TELEGRAM_BOT_TOKEN == "456:custom_token"
    assert crawler.config.REQUEST_DELAY_SECONDS == 2.5
    assert crawler.config.MAX_RETRIES == 5
    assert crawler.config.ONGOING_CHECK_INTERVAL_HOURS == 12
    assert crawler.config.ALLOWED_USER_IDS == {111, 222, 333}

def test_config_raises_on_missing_mongodb_uri(monkeypatch):
    # Set others but delete MONGODB_URI
    monkeypatch.delenv("MONGODB_URI", raising=False)
    monkeypatch.setenv("DB_NAME", "test_db")
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "123:token")
    
    with pytest.raises(ValueError, match="MONGODB_URI"):
        importlib.reload(crawler.config)

def test_config_raises_on_missing_db_name(monkeypatch):
    monkeypatch.setenv("MONGODB_URI", "mongodb://localhost:27017")
    monkeypatch.delenv("DB_NAME", raising=False)
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "123:token")
    
    with pytest.raises(ValueError, match="DB_NAME"):
        importlib.reload(crawler.config)

def test_config_raises_on_missing_telegram_bot_token(monkeypatch):
    monkeypatch.setenv("MONGODB_URI", "mongodb://localhost:27017")
    monkeypatch.setenv("DB_NAME", "test_db")
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    
    with pytest.raises(ValueError, match="TELEGRAM_BOT_TOKEN"):
        importlib.reload(crawler.config)
