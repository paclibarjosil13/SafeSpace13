"""Sign-in/out, own profile, staff directory and (admin) user management."""
from flask import Blueprint, current_app, g, jsonify, request

from routes.report_routes import _json_body
from services.auth_provider import AuthError
from utils.auth import check_csrf, require_auth
from utils.privacy import staff_directory_view, user_view
from utils.ratelimit import rate_limit
from utils.responses import ApiError, ok
from utils.validators import validate_login, validate_user_payload

bp = Blueprint("auth", __name__, url_prefix="/api")


def _sp():
    return current_app.extensions["safespace"]


@bp.post("/auth/login")
@rate_limit("login", "RL_LOGIN")
def login():
    check_csrf()
    email, password = validate_login(_json_body())
    sp = _sp()
    try:
        signed = sp.auth.sign_in(email, password)
        user = sp.users.get(signed["uid"])
        if not user or not user.get("active") or user.get("role") not in ("admin", "guidance_staff"):
            raise ApiError(403, "This account is not authorised for SafeSpace staff access.")
        cookie = sp.auth.create_session_cookie(signed["id_token"])
    except AuthError as exc:
        raise ApiError(503 if exc.unavailable else 401, str(exc))
    resp, _ = ok(user_view(user), "Signed in.")
    resp.set_cookie(current_app.config["SESSION_COOKIE_NAME"], cookie,
                    max_age=current_app.config["SESSION_HOURS"] * 3600, httponly=True,
                    secure=current_app.config["COOKIE_SECURE"], samesite="Strict", path="/")
    return resp


@bp.post("/auth/logout")
def logout():
    check_csrf()
    resp, _ = ok(message="Signed out.")
    resp.delete_cookie(current_app.config["SESSION_COOKIE_NAME"], path="/")
    return resp


@bp.get("/auth/me")
@require_auth()
def me():
    return ok(user_view(g.user))


@bp.put("/auth/me")
@require_auth()
def update_me():
    body = _json_body()
    if not isinstance(body, dict) or set(body) - {"display_name"}:
        raise ApiError(400, "Only the display name can be changed here.")
    changes = validate_user_payload(body, creating=False)
    return ok(user_view(_sp().users.update(g.user["id"], changes, g.user["id"])), "Profile updated.")


@bp.get("/staff-directory")
@require_auth()
def staff_directory():
    return ok({"items": [staff_directory_view(u) for u in _sp().users.list(active_only=True)]})


@bp.get("/users")
@require_auth("admin")
def list_users():
    return ok({"items": [user_view(u) for u in _sp().users.list()]})


@bp.post("/users")
@require_auth("admin")
def create_user():
    data = validate_user_payload(_json_body(), creating=True)
    return ok(user_view(_sp().users.create(data)), "Staff account created.", 201)


@bp.put("/users/<uid>")
@require_auth("admin")
def update_user(uid):
    changes = validate_user_payload(_json_body(), creating=False)
    return ok(user_view(_sp().users.update(uid, changes, g.user["id"])), "Staff account updated.")
