"""Configuration and defaults for Amazon.sa Price Tracker."""

from __future__ import annotations

import os
import ssl
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
STATIC_DIR = BASE_DIR / "static"


def _load_dotenv(env_path: Path) -> None:
    """Load key=value pairs from a local .env file without overriding existing env vars."""
    if not env_path.is_file():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key:
            os.environ.setdefault(key, value)


_load_dotenv(BASE_DIR / ".env")

DB_PATH = Path(os.environ.get("PRICE_TRACKER_DB", str(DATA_DIR / "price_tracker.db")))

DEFAULT_TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
DEFAULT_TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "")

DEFAULT_LLM_MODEL = os.environ.get("CRAWL4AI_LLM_MODEL", "replicate/openai/gpt-5.6-sol")
DEFAULT_REPLICATE_API_TOKEN = os.environ.get("REPLICATE_API_TOKEN", "")

DEFAULT_HOST = os.environ.get("PRICE_TRACKER_HOST", "127.0.0.1")
DEFAULT_PORT = int(os.environ.get("PRICE_TRACKER_PORT", "8765"))
DEFAULT_INTERVAL_SECONDS = int(os.environ.get("SCRAPE_INTERVAL_SECONDS", "1800"))

DEFAULT_PRODUCTS = [
    {
        "asin": "B0HJB12K5S",
        "url": "https://www.amazon.sa/-/en/Apple-iPhone-Pro-Max-256/dp/B0HJB12K5S",
        "title": "Apple iPhone 18 Pro Max 256 GB – Burgundy",
        "target_price": 5899.0,
        "drop_threshold_pct": 1.0,
    },
    {
        "asin": "B0FMS51B6M",
        "url": "https://www.amazon.sa/-/en/ASUS-DisplayPort-2-5-slot-Axial-tech-technology/dp/B0FMS51B6M",
        "title": "ASUS Dual GeForce RTX 5060 8GB GDDR7 White OC Edition",
        "target_price": 2250.0,
        "drop_threshold_pct": 1.0,
    },
]


def create_ssl_context() -> ssl.SSLContext:
    """Return an SSL context backed by the OS certificate store (works on Windows)."""
    return ssl.create_default_context()
