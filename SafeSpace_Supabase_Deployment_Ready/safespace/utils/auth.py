"""Authentication / authorisation decorators enforced on the server for every staff route."""
from functools import wraps

from flask import current_app, g, request

from services.auth_provider import AuthError
from utils.responses import ApiError

CSRF_HEADER, CSRF_VALUE = "X-Requested-With", "SafeSpace"
SAFE_METHODS = ("GET", "HEAD", "OPTIONS")


def check_csrf():
    """Cookie-based sessions need CSRF defence: SameSite=Strict plus a custom header
    that cross-site forms cannot set."""
    if request.method not in SAFE_METHODS and request.headers.get(CSRF_HEADER) != CSRF_VALUE:
        raise ApiError(403, "Request blocked (missing security header).")


def _authenticate():
    sp = current_app.extensions["safespace"]
    cookie = request.cookies.get(current_app.config["SESSION_COOKIE_NAME"])
    if not cookie:
        raise ApiError(401, "Please sign in.")
    try:
        claims = sp.auth.verify_session_cookie(cookie)
    except AuthError:
        raise ApiError(401, "Your session has expired. Please sign in again.")
    user = sp.users.get(claims["uid"])
    if not user or not user.get("active") or user.get("role") not in ("admin", "guidance_staff"):
        raise ApiError(403, "Your account is not authorised for SafeSpace staff access.")
    g.user = user
    return user


def require_auth(*roles):
    """require_auth() -> any active staff; require_auth('admin') -> admins only."""
    def deco(fn):
        @wraps(fn)
        def wrapper(*a, **kw):
            user = _authenticate()
            if roles and user["role"] not in roles:
                raise ApiError(403, "You do not have permission to do that.")
            check_csrf()
            return fn(*a, **kw)
        return wrapper
    return deco
