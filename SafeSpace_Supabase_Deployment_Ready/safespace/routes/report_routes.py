"""Report endpoints. Public: submit + status lookup. Everything else is staff-only."""
from flask import Blueprint, current_app, request

from utils.auth import require_auth
from utils.privacy import staff_report_list_view, staff_report_view
from utils.ratelimit import rate_limit
from utils.responses import ApiError, ok
from utils.validators import (parse_page, parse_report_filters, validate_new_report,
                              validate_report_update)

bp = Blueprint("reports", __name__, url_prefix="/api")


def _sp():
    return current_app.extensions["safespace"]


def _json_body():
    if not request.is_json:
        raise ApiError(400, "Send the request as JSON (Content-Type: application/json).")
    data = request.get_json(silent=True)
    if data is None:
        raise ApiError(400, "Request body is not valid JSON.")
    return data


@bp.post("/reports")
@rate_limit("submit", "RL_SUBMIT")
def create_report():
    data, key = validate_new_report(_json_body())
    return ok(_sp().reports.create(data, key), "Report received.", 201)


@bp.post("/report-status")
@rate_limit("status", "RL_STATUS")
def report_status():
    """POST (not GET) so the private code never appears in URLs, logs or browser history."""
    body = _json_body()
    return ok(_sp().reports.public_status(body.get("reference_code") if isinstance(body, dict) else None))


@bp.get("/reports")
@require_auth()
def list_reports():
    page, size = parse_page(request.args)
    rows, total = _sp().reports.list(parse_report_filters(request.args), page, size)
    return ok({"items": [staff_report_list_view(r) for r in rows], "page": page, "page_size": size,
               "total": total, "total_pages": max(1, -(-total // size))})


@bp.get("/reports/<report_id>")
@require_auth()
def get_report(report_id):
    return ok(staff_report_view(_sp().reports.get(report_id)))


@bp.put("/reports/<report_id>")
@require_auth()
def update_report(report_id):
    changes = validate_report_update(_json_body())
    return ok(staff_report_view(_sp().reports.update(report_id, changes)), "Report updated.")


@bp.delete("/reports/<report_id>")
@require_auth("admin")
def delete_report(report_id):
    removed = _sp().reports.delete(report_id)
    return ok({"deleted_interventions": removed}, "Report deleted.")
