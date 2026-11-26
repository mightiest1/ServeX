"""Environment-backed application settings."""
from __future__ import annotations

import os
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parents[1]
load_dotenv(ROOT_DIR / ".env")


def _float_env(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw is None:
        return default
    try:
        value = float(raw)
    except ValueError as exc:
        raise RuntimeError(f"{name} must be a number") from exc
    if not 0 <= value <= 1:
        raise RuntimeError(f"{name} must be between 0 and 1")
    return value


DATABASE_PATH = Path(os.getenv("SERVEX_DATABASE_PATH", str(ROOT_DIR / "servex.db")))
if not DATABASE_PATH.is_absolute():
    DATABASE_PATH = (ROOT_DIR / DATABASE_PATH).resolve()
ADMIN_KEY = os.getenv("SERVEX_ADMIN_KEY", "dev-servex-key-change-me")
TAX_RATE = _float_env("SERVEX_TAX_RATE", 0.0)
RESTAURANT_SLUG = os.getenv("SERVEX_RESTAURANT_SLUG", "servex-demo")
RESTAURANT_NAME = os.getenv("SERVEX_RESTAURANT_NAME", "The Copper Table")
CURRENCY = os.getenv("SERVEX_CURRENCY", "INR")
PUBLIC_BASE_URL = os.getenv("SERVEX_PUBLIC_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
TIMEZONE_NAME = os.getenv("SERVEX_TIMEZONE", "Asia/Kolkata")
try:
    APP_TIMEZONE = ZoneInfo(TIMEZONE_NAME)
except ZoneInfoNotFoundError as exc:
    raise RuntimeError(f"Unknown timezone: {TIMEZONE_NAME}") from exc
