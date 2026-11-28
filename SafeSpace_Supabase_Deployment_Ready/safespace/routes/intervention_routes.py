"""Staff-only follow-up actions (never exposed publicly)."""
from flask import Blueprint, current_app, g, request

from routes.report_routes import _json_body
from utils.auth import require_auth
from utils.privacy import intervention_view
from utils.responses import ApiError, ok
from utils.validators import validate_intervention

bp = Blueprint("interventions", __name__, url_prefix="/api")


def _sp():
    return current_app.extensions["safespace"]


@bp.get("/interventions")
@require_auth()
def list_interventions():
    rows, names = _sp().interventions.list(request.args.get("report_id") or None)
    return ok({"items": [intervention_view(r, names.get(r.get("handled_by_user_id"))) for r in rows]})


@bp.post("/interventions")
@require_auth()
def create_intervention():
    data = validate_intervention(_json_body())
    doc = _sp().interventions.create(data, g.user["id"])
    return ok(intervention_view(doc, g.user.get("display_name")), "Follow-up action saved.", 201)


@bp.get("/interventions/<iid>")
@require_auth()
def get_intervention(iid):
    doc = _sp().interventions.get(iid)
    return ok(intervention_view(doc, _sp().users.names([doc.get("handled_by_user_id")]).get(doc.get("handled_by_user_id"))))


@bp.put("/interventions/<iid>")
@require_auth()
def update_intervention(iid):
    changes = validate_intervention(_json_body(), partial=True)
    doc = _sp().interventions.update(iid, changes, g.user)
    return ok(intervention_view(doc), "Follow-up action updated.")


@bp.delete("/interventions/<iid>")
@require_auth()
def delete_intervention(iid):
    _sp().interventions.delete(iid, g.user)
    return ok(message="Follow-up action deleted.")
