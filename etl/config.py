"""Shared config — reads .env (tiny parser, no extra dependency)."""

import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load_env(path=None):
    """Load KEY=VALUE pairs from .env into os.environ (no override)."""
    path = path or os.path.join(BASE_DIR, ".env")
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip())


load_env()


class Config:
    MYSQL_HOST = os.environ.get("MYSQL_HOST", "localhost")
    MYSQL_PORT = int(os.environ.get("MYSQL_PORT", "3306"))
    MYSQL_USER = os.environ.get("MYSQL_USER", "etl_user")
    MYSQL_PASSWORD = os.environ.get("MYSQL_PASSWORD", "change_me_strong_password")
    MYSQL_DATABASE = os.environ.get("MYSQL_DATABASE", "food_orders")
    SQLITE_PATH = os.environ.get(
        "SQLITE_PATH", os.path.join(BASE_DIR, "data", "food_orders.db"))
    RAW_DIR = os.path.join(BASE_DIR, "data", "raw")
    LOG_DIR = os.path.join(BASE_DIR, "logs")
