"""讀取環境變數與全域設定。"""

import os
from pathlib import Path


def get_groq_api_key() -> str:
    """從環境變數讀取 GROQ_API_KEY，絕不寫死在程式中。"""
    return os.environ.get("GROQ_API_KEY", "").strip()


def get_groq_model() -> str:
    """從環境變數讀取 GROQ_MODEL，預設為 openai/gpt-oss-20b。"""
    return os.environ.get("GROQ_MODEL", "openai/gpt-oss-20b").strip() or "openai/gpt-oss-20b"


def get_wiki_dir() -> Path:
    """從環境變數讀取 WIKI_DIR，預設為 ./wiki。"""
    wiki_path = os.environ.get("WIKI_DIR", "./wiki").strip() or "./wiki"
    return Path(wiki_path)


def get_cache_dir() -> Path:
    """取得翻譯快取資料夾路徑（位於 WIKI_DIR/.cache）。"""
    cache_dir = get_wiki_dir() / ".cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    return cache_dir
