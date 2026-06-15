# 📚 Crawler Service

A Telegram-bot-driven novel crawler that fetches, stores, and exports Vietnamese light novels from multiple sources into MongoDB.

---

## ✨ Features

- **Multi-source crawling** — supports 69shuba and 52shuku parsers with a unified source router
- **Discovery & scheduling** — auto-discovers hot novels and checks ongoing stories on a configurable interval
- **Fuzzy search & aggregation** — cross-source search with `rapidfuzz` ranking
- **Chinese → Vietnamese translation** — integrated with Mimo API and OpenCC traditional/simplified conversion
- **Telegram bot interface** — browse, search, trigger crawls, and export stories directly from Telegram
- **Export to EPUB/text** — packaged story export with chapter-level granularity

---

## 🗂️ Project Structure

```
crawler-service/
├── crawler/
│   ├── bot/                # Telegram bot app, handlers, keyboards, middleware
│   ├── domain/             # Core entities and enums
│   ├── dto/                # Data transfer objects
│   ├── infrastructure/     # HTTP client, parsers (69shuba, 52shuku, …)
│   ├── repository/         # MongoDB data-access layer
│   ├── scripts/            # CLI scripts (crawl, export, discovery, search)
│   ├── services/           # Business logic (crawl, discovery, scheduler, search)
│   ├── utils/              # Shared helpers
│   └── config.py           # Centralised configuration (reads from .env)
├── tests/                  # Pytest test suite
├── .env.example            # Required env var template
├── requirements.txt        # Python dependencies
└── README.md
```

---

## 🚀 Getting Started

### 1. Clone & create a virtual environment

```bash
git clone <repo-url>
cd crawler-service
python -m venv venv
# Windows
venv\Scripts\activate
# macOS / Linux
source venv/bin/activate
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure environment variables

```bash
cp .env.example .env
# Fill in MONGODB_URI, TELEGRAM_BOT_TOKEN, etc.
```

### 4. Run the Telegram bot

```bash
python -m crawler.bot.app
```

---

## ⚙️ Configuration

All settings are read from `.env` (never commit this file).  
See [`.env.example`](.env.example) for the full list of required and optional keys.

| Variable | Description |
|---|---|
| `MONGODB_URI` | MongoDB Atlas connection string |
| `DB_NAME` | Target database name |
| `TELEGRAM_BOT_TOKEN` | Bot token from @BotFather |
| `ALLOWED_USER_IDS` | Comma-separated Telegram user IDs |
| `REQUEST_DELAY_SECONDS` | Delay between HTTP requests (default `1.5`) |
| `MAX_RETRIES` | HTTP retry count (default `3`) |
| `ONGOING_CHECK_INTERVAL_HOURS` | Scheduler interval for ongoing novels |
| `SHU69_BASE_URL` | Base URL for 69shuba source |
| `MIMO_API_KEY` | *(Optional)* Mimo translation API key |

---

## 🧪 Testing

```bash
pytest tests/ -v
```

---

## 📦 Scripts

Run ad-hoc tasks from the `crawler/scripts/` layer:

```bash
# Crawl a single story by URL
python -m crawler.scripts.crawl_story

# Export a story to file
python -m crawler.scripts.export_story

# Discover hot novels
python -m crawler.scripts.crawl_hot_novels
```

---

## 🛠️ Tech Stack

| Layer | Library |
|---|---|
| HTTP | `httpx` |
| Parsing | `beautifulsoup4`, `lxml` |
| Database | `motor` (async), `pymongo` |
| Validation | `pydantic v2` |
| Scheduling | `apscheduler` |
| Bot | `python-telegram-bot` |
| Fuzzy search | `rapidfuzz` |
| Translation | `deep-translator`, `opencc-python-reimplemented` |
| Browser automation | `DrissionPage` |

---

## 📝 Git Conventions

```
feat: add new source parser
fix: handle empty chapter response
refactor: extract search logic to aggregator
chore: update dependencies
docs: update README
```
