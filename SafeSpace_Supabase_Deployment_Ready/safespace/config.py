"""Application configuration, read from environment variables (never hard-coded secrets)."""
import os

try:  # optional: load a local .env during development
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:  # pragma: no cover
    pass


def _bool(name, default):
    return os.environ.get(name, str(default)).strip().lower() in ("1", "true", "yes", "on")


class Config:
    APP_ENV = os.environ.get("APP_ENV", "production")
    DEBUG = False

    # Authentication / session cookie
    SUPABASE_URL = os.environ.get("SUPABASE_URL", "")
    SUPABASE_SERVICE_ROLE_KEY = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")
    SESSION_COOKIE_NAME = "safespace_session"
    SESSION_HOURS = int(os.environ.get("SESSION_HOURS", "1"))
    COOKIE_SECURE = _bool("COOKIE_SECURE", os.environ.get("APP_ENV", "production") != "development")

    # Deployment behind Render's proxy
    TRUST_PROXY = _bool("TRUST_PROXY", False)

    # Rate limiting (per client IP, in-memory)
    RATELIMIT_ENABLED = _bool("RATELIMIT_ENABLED", True)
    RL_SUBMIT = (5, 600)    # 5 report submissions / 10 min
    RL_STATUS = (10, 300)   # 10 status lookups / 5 min
    RL_LOGIN = (10, 300)    # 10 login attempts / 5 min

    # Limits
    MAX_CONTENT_LENGTH = 64 * 1024
    MAX_SCAN = 5000  # max documents read for list/aggregate queries (see README)
    APP_TIMEZONE = os.environ.get("APP_TIMEZONE", "Asia/Manila")
