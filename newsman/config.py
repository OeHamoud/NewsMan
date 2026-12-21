import os
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

DEFAULT_SETTINGS = {
    "style": "bullet-points",
    "length": "medium",
    "language": "English",
    "max_articles_per_feed": "10",
    "instructions": "",
}

STYLE_DESCRIPTIONS = {
    "bullet-points": "concise bullet points grouped by theme",
    "paragraphs": "flowing prose paragraphs",
    "executive-brief": "a high-level executive brief focused on the most important stories",
    "detailed-analysis": "a deeper analysis of each story with context",
}

LENGTH_DESCRIPTIONS = {
    "short": "under 150 words",
    "medium": "around 300-500 words",
    "long": "700+ words with more detail",
}


def load_env():
    load_dotenv(BASE_DIR / ".env")


def get_db_path():
    return Path(os.getenv("NEWSMAN_DB", BASE_DIR / "newsman.db"))


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def get_llm_config():
    load_env()
    return {
        "api_key": os.getenv("DEEPSEEK_API_KEY", "").strip(),
        "base_url": os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com").strip(),
        "model": os.getenv("DEEPSEEK_MODEL", "deepseek-chat").strip(),
    }
