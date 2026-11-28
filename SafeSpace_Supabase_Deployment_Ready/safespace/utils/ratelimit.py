"""Small in-memory sliding-window rate limiter (per client IP, per bucket).

Note: state is per process. The provided Procfile runs a single Gunicorn worker so
the limit is accurate; use a shared store (e.g. Redis) if you scale to many workers.
"""
import threading
import time
from functools import wraps

from flask import current_app, request

from utils.responses import ApiError


class RateLimiter:
    def __init__(self):
        self._hits, self._lock = {}, threading.Lock()

    def reset(self):
        with self._lock:
            self._hits.clear()

    def allow(self, key, limit, window):
        now = time.monotonic()
        with self._lock:
            hits = [t for t in self._hits.get(key, []) if now - t < window]
            if len(hits) >= limit:
                self._hits[key] = hits
                return False, int(window - (now - hits[0])) + 1
            hits.append(now)
            self._hits[key] = hits
            return True, 0


def rate_limit(bucket, config_key):
    def deco(fn):
        @wraps(fn)
        def wrapper(*a, **kw):
            if current_app.config.get("RATELIMIT_ENABLED", True):
                limit, window = current_app.config[config_key]
                allowed, retry = current_app.extensions["safespace"].limiter.allow(
                    f"{bucket}:{request.remote_addr}", limit, window)
                if not allowed:
                    err = ApiError(429, "Too many requests. Please wait a few minutes and try again.")
                    err.retry_after = retry
                    raise err
            return fn(*a, **kw)
        return wrapper
    return deco
