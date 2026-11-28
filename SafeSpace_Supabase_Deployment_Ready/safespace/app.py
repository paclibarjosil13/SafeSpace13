"""SafeSpace - Flask application factory.

Browser (HTML/CSS/JS)  ->  Flask REST API  ->  Supabase PostgreSQL
The browser never talks directly to Supabase.
"""
import logging
from types import SimpleNamespace

from flask import Flask, jsonify, render_template, request
from werkzeug.exceptions import HTTPException
from werkzeug.middleware.proxy_fix import ProxyFix

import supabase_config
from config import Config
from routes import auth_routes, dashboard_routes, intervention_routes, report_routes
from services.auth_provider import SupabaseAuthProvider
from services.dashboard_service import DashboardService
from services.intervention_service import InterventionService
from services.report_service import ReportService
from services.user_service import UserService
from utils.ratelimit import RateLimiter
from utils.responses import ApiError, fail

CSP = ("default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; "
       "frame-ancestors 'none'; base-uri 'self'; form-action 'self'; object-src 'none'")


def create_app(test_config=None, db=None, auth_provider=None):
    app = Flask(__name__)
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)
    if app.config["TRUST_PROXY"]:
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)
    logging.basicConfig(level=logging.INFO)

    # --- wire services (dependency injection keeps tests off production data) ---
    db = db if db is not None else supabase_config.get_db()
    auth_provider = auth_provider or SupabaseAuthProvider(app.config["SESSION_HOURS"])
    users = UserService(db, auth_provider)
    reports = ReportService(db, users, app.config["MAX_SCAN"])
    interventions = InterventionService(db, users, app.config["MAX_SCAN"])
    app.extensions["safespace"] = SimpleNamespace(
        db=db, auth=auth_provider, users=users, reports=reports, interventions=interventions,
        dashboard=DashboardService(reports, interventions, app.config["APP_TIMEZONE"]), limiter=RateLimiter())

    for bp in (auth_routes.bp, report_routes.bp, intervention_routes.bp, dashboard_routes.bp):
        app.register_blueprint(bp)

    # --- pages (static shells; no report data is ever rendered server-side) ---
    @app.get("/")
    def index():
        return render_template("index.html")

    @app.get("/report")
    def report_page():
        return render_template("report.html")

    @app.get("/status")
    def status_page():
        return render_template("status.html")

    @app.get("/privacy")
    def privacy_page():
        return render_template("privacy.html")

    @app.get("/staff/login")
    def login_page():
        return render_template("login.html")

    @app.get("/staff")
    def staff_page():
        return render_template("staff.html")

    @app.get("/api/health")
    def health():
        try:
            # Verify that the configured Supabase database is reachable, not merely that Flask booted.
            db.collection("users").limit(1).stream()
            return jsonify({"status": "ok", "database": "connected"})
        except Exception:
            app.logger.exception("Supabase health check failed")
            return jsonify({"status": "error", "database": "unavailable"}), 503

    # --- errors: consistent JSON, never stack traces ---
    @app.errorhandler(ApiError)
    def handle_api_error(err):
        resp, status = fail(err.status, err.message, err.details)
        if getattr(err, "retry_after", None):
            resp.headers["Retry-After"] = str(err.retry_after)
        return resp, status

    @app.errorhandler(HTTPException)
    def handle_http(err):
        if request.path.startswith("/api/"):
            msg = {404: "Resource not found.", 405: "Method not allowed.", 413: "Request too large."}.get(
                err.code, err.description)
            return fail(err.code, msg)
        return render_template("error.html", code=err.code), err.code

    @app.errorhandler(Exception)
    def handle_unexpected(err):
        app.logger.exception("Unhandled error")  # server log only; never returned to the client
        if request.path.startswith("/api/"):
            return fail(500, "Something went wrong on our side. Please try again.")
        return render_template("error.html", code=500), 500

    @app.after_request
    def security_headers(resp):
        resp.headers["Content-Security-Policy"] = CSP
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["X-Frame-Options"] = "DENY"
        resp.headers["Referrer-Policy"] = "no-referrer"
        if request.path.startswith("/api/") or request.path.startswith("/staff"):
            resp.headers["Cache-Control"] = "no-store"
        if app.config["COOKIE_SECURE"]:
            resp.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        return resp

    return app


if __name__ == "__main__":  # local development only; production uses Gunicorn (see Procfile)
    import os
    create_app().run(host="127.0.0.1", port=int(os.environ.get("PORT", 5000)), debug=False)
