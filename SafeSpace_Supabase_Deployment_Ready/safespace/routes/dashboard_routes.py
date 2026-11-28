"""Staff-only statistics and exports."""
from flask import Blueprint, Response, current_app, request

from utils.auth import require_auth
from utils.responses import ok
from utils.validators import parse_report_filters

bp = Blueprint("dashboard", __name__, url_prefix="/api")


def _sp():
    return current_app.extensions["safespace"]


def _range():
    f = parse_report_filters({"date_from": request.args.get("date_from"), "date_to": request.args.get("date_to"),
                              "status": request.args.get("status")})
    return f["date_from"], f["date_to"], f["status"]


@bp.get("/dashboard/stats")
@require_auth()
def stats():
    return ok(_sp().dashboard.stats())


@bp.get("/reports/summary")
@require_auth()
def summary():
    return ok(_sp().dashboard.summary(*_range()))


@bp.get("/reports/export")
@require_auth()
def export():
    csv_text = _sp().dashboard.export_csv(*_range())
    return Response(csv_text, mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=safespace_summary.csv"})
