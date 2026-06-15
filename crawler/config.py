import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Required environment variables
MONGODB_URI = os.getenv("MONGODB_URI")
DB_NAME = os.getenv("DB_NAME")
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")

if not MONGODB_URI:
    raise ValueError("MONGODB_URI environment variable is required")
if not DB_NAME:
    raise ValueError("DB_NAME environment variable is required")
if not TELEGRAM_BOT_TOKEN:
    raise ValueError("TELEGRAM_BOT_TOKEN environment variable is required")

# Optional and Default configurations
REQUEST_DELAY_SECONDS = float(os.getenv("REQUEST_DELAY_SECONDS", "1.5"))
MAX_RETRIES = int(os.getenv("MAX_RETRIES", "3"))
ONGOING_CHECK_INTERVAL_HOURS = int(os.getenv("ONGOING_CHECK_INTERVAL_HOURS", "6"))

# Optional bot whitelist
ALLOWED_USER_IDS_RAW = os.getenv("ALLOWED_USER_IDS", "")
ALLOWED_USER_IDS = {int(uid.strip()) for uid in ALLOWED_USER_IDS_RAW.split(",") if uid.strip().isdigit()}

# Optional external URL/API configs
SHU69_BASE_URL = os.getenv("SHU69_BASE_URL", "https://69shuba.tw")
MIMO_API_KEY = os.getenv("MIMO_API_KEY")
MIMO_BASE_URL = os.getenv("MIMO_BASE_URL", "https://token-plan-sgp.xiaomimimo.com/v1")
MIMO_MODEL = os.getenv("MIMO_MODEL", "mimo-v2.5-pro")

# Situ (思兔文库) — multi-mirror support
SITU_BASE_URL = os.getenv("SITU_BASE_URL", "https://sto55.com")
# Mirrors are tried in order if primary is down
SITU_MIRRORS = [s.strip() for s in os.getenv(
    "SITU_MIRRORS", "sto55.com,sto9.com,sto66.com"
).split(",") if s.strip()]

# Source priority: which sources to try first when searching
# Situ first (cleaner text, no CF), 69shuba as backup
SOURCE_PRIORITY = [s.strip() for s in os.getenv(
    "SOURCE_PRIORITY", "situ,69shuba"
).split(",") if s.strip()]

# TXT download search keywords
TXT_SEARCH_KEYWORDS = ["txt 下载", "txt 百度网盘", "txt 全文"]

# Trans-Agent API
TRANS_AGENT_URL = os.getenv("TRANS_AGENT_URL", "http://127.0.0.1:8000")
