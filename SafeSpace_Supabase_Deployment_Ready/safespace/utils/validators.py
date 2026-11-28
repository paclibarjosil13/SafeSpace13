"""Server-side validation. Every function returns cleaned data or raises ApiError(400)."""
import re
from datetime import date, datetime, timedelta, timezone

from utils.responses import ApiError

CATEGORIES = ("physical", "verbal", "social_exclusion", "cyberbullying",
              "harassment", "discrimination", "property_damage", "other")
REPORTER_TYPES = ("student", "parent_guardian", "staff", "other")
URGENCY_LEVELS = ("low", "medium", "high")
STATUSES = ("new", "under_review", "action_planned", "resolved", "closed")
ROLES = ("admin", "guidance_staff")
ACTION_TYPES = ("counseling_session", "parent_contact", "mediation", "monitoring",
                "check_in", "referral", "policy_review", "other")

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_RE = re.compile(r"^[0-9+()\-\s]{7,20}$")
URL_RE = re.compile(r"(https?://|www\.)", re.I)
KEY_RE = re.compile(r"^[A-Za-z0-9_-]{16,64}$")
CTRL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def _fail(errors):
    raise ApiError(400, "Please correct the highlighted fields.", errors)


def clean_text(value):
    """Trim and strip control characters. Output is escaped by the frontend on display."""
    return CTRL_RE.sub("", value).strip()


def _text(payload, field, errors, *, required=False, min_len=0, max_len=200, label=None):
    label = label or field.replace("_", " ")
    raw = payload.get(field)
    if raw is None or (isinstance(raw, str) and not raw.strip()):
        if required:
            errors[field] = f"{label.capitalize()} is required."
        return None
    if not isinstance(raw, str):
        errors[field] = f"{label.capitalize()} must be text."
        return None
    val = clean_text(raw)
    if required and not val:
        errors[field] = f"{label.capitalize()} is required."
        return None
    if len(val) < min_len:
        errors[field] = f"{label.capitalize()} must be at least {min_len} characters."
    elif len(val) > max_len:
        errors[field] = f"{label.capitalize()} must be at most {max_len} characters."
    return val


def _choice(payload, field, allowed, errors, *, required=False, default=None):
    val = payload.get(field)
    if val is None or val == "":
        if required:
            errors[field] = f"{field.replace('_', ' ').capitalize()} is required."
            return None
        return default
    if not isinstance(val, str) or val not in allowed:
        errors[field] = f"Must be one of: {', '.join(allowed)}."
        return None
    return val


def parse_date(value, field, errors, *, required=False, allow_future=False, max_years=10):
    if value is None or value == "":
        if required:
            errors[field] = f"{field.replace('_', ' ').capitalize()} is required."
        return None
    if not isinstance(value, str) or not DATE_RE.match(value):
        errors[field] = "Use the date format YYYY-MM-DD."
        return None
    try:
        d = date.fromisoformat(value)
    except ValueError:
        errors[field] = "That is not a valid calendar date."
        return None
    today = datetime.now(timezone.utc).date()
    if not allow_future and d > today + timedelta(days=1):  # +1 day tolerates time zones
        errors[field] = "The date cannot be in the future."
    elif d < today - timedelta(days=365 * max_years):
        errors[field] = f"The date cannot be more than {max_years} years ago."
    return value


def _contact(payload, errors):
    val = _text(payload, "reporter_contact", errors, max_len=120, label="contact")
    if val and "reporter_contact" not in errors and not (EMAIL_RE.match(val) or PHONE_RE.match(val)):
        errors["reporter_contact"] = "Enter a valid email address or phone number, or leave it blank."
    return val


def _no_urls(val, field, errors):
    if val and URL_RE.search(val):
        errors[field] = "Please do not paste links. Describe the evidence instead."


def validate_new_report(payload):
    if not isinstance(payload, dict):
        raise ApiError(400, "Request body must be a JSON object.")
    errors = {}
    if payload.get("website"):  # honeypot: real users never fill this hidden field
        raise ApiError(400, "Submission rejected.")
    anon = payload.get("is_anonymous", False)
    if not isinstance(anon, bool):
        errors["is_anonymous"] = "Must be true or false."
        anon = False
    data = {
        "reporter_type": _choice(payload, "reporter_type", REPORTER_TYPES, errors, required=True),
        "is_anonymous": anon,
        "incident_date": parse_date(payload.get("incident_date"), "incident_date", errors, required=True),
        "incident_location": _text(payload, "incident_location", errors, max_len=100, label="location"),
        "incident_category": _choice(payload, "incident_category", CATEGORIES, errors, required=True),
        "description": _text(payload, "description", errors, required=True, min_len=10, max_len=4000),
        "people_involved": _text(payload, "people_involved", errors, max_len=500),
        "witness_details": _text(payload, "witness_details", errors, max_len=500),
        "evidence_file_metadata": _text(payload, "evidence_file_metadata", errors, max_len=500,
                                        label="evidence description"),
        "urgency_level": _choice(payload, "urgency_level", URGENCY_LEVELS, errors, default="medium"),
    }
    _no_urls(data["evidence_file_metadata"], "evidence_file_metadata", errors)
    if anon:
        data["reporter_name"] = None  # anonymous: a name is never stored
        data["reporter_contact"] = _contact(payload, errors)  # optional, only if the reporter chooses
    else:
        data["reporter_name"] = _text(payload, "reporter_name", errors, required=True, max_len=100,
                                      label="name (or choose anonymous)")
        data["reporter_contact"] = _contact(payload, errors)
    key = payload.get("submission_key")
    if key is not None and (not isinstance(key, str) or not KEY_RE.match(key)):
        errors["submission_key"] = "Invalid submission key."
    if errors:
        _fail(errors)
    return data, key


UPDATABLE_REPORT_FIELDS = ("status", "urgency_level", "incident_category", "incident_location",
                           "incident_date", "people_involved", "witness_details", "assigned_staff_id")


def validate_report_update(payload):
    if not isinstance(payload, dict) or not payload:
        raise ApiError(400, "Provide at least one field to update.")
    unknown = [k for k in payload if k not in UPDATABLE_REPORT_FIELDS]
    if unknown:
        raise ApiError(400, "Some fields cannot be changed.", {k: "This field is not editable." for k in unknown})
    errors, out = {}, {}
    if "status" in payload:
        out["status"] = _choice(payload, "status", STATUSES, errors, required=True)
    if "urgency_level" in payload:
        out["urgency_level"] = _choice(payload, "urgency_level", URGENCY_LEVELS, errors, required=True)
    if "incident_category" in payload:
        out["incident_category"] = _choice(payload, "incident_category", CATEGORIES, errors, required=True)
    if "incident_date" in payload:
        out["incident_date"] = parse_date(payload["incident_date"], "incident_date", errors, required=True)
    for f, n in (("incident_location", 100), ("people_involved", 500), ("witness_details", 500)):
        if f in payload:
            out[f] = _text(payload, f, errors, max_len=n)
    if "assigned_staff_id" in payload:
        v = payload["assigned_staff_id"]
        if v in (None, ""):
            out["assigned_staff_id"] = None
        elif isinstance(v, str) and 1 <= len(v) <= 128 and "/" not in v:
            out["assigned_staff_id"] = v
        else:
            errors["assigned_staff_id"] = "Invalid staff id."
    if errors:
        _fail(errors)
    return out


def validate_intervention(payload, *, partial=False):
    if not isinstance(payload, dict):
        raise ApiError(400, "Request body must be a JSON object.")
    errors, out = {}, {}
    req = not partial
    if not partial:
        rid = payload.get("report_id")
        if not isinstance(rid, str) or not rid or "/" in rid or len(rid) > 128:
            errors["report_id"] = "A valid report is required."
        out["report_id"] = rid
    if req or "action_type" in payload:
        out["action_type"] = _choice(payload, "action_type", ACTION_TYPES, errors, required=True)
    if req or "action_notes" in payload:
        out["action_notes"] = _text(payload, "action_notes", errors, required=True, min_len=3,
                                    max_len=3000, label="notes")
    if req or "action_date" in payload:
        out["action_date"] = parse_date(payload.get("action_date"), "action_date", errors, required=True)
    if "next_follow_up_date" in payload:
        out["next_follow_up_date"] = parse_date(payload.get("next_follow_up_date"), "next_follow_up_date",
                                                errors, allow_future=True)
    elif not partial:
        out["next_follow_up_date"] = None
    if partial:
        unknown = [k for k in payload if k not in ("action_type", "action_notes", "action_date", "next_follow_up_date")]
        for k in unknown:
            errors[k] = "This field is not editable."
        if not payload:
            raise ApiError(400, "Provide at least one field to update.")
    if (out.get("next_follow_up_date") and out.get("action_date")
            and "next_follow_up_date" not in errors and "action_date" not in errors
            and out["next_follow_up_date"] < out["action_date"]):
        errors["next_follow_up_date"] = "Follow-up date cannot be before the action date."
    if errors:
        _fail(errors)
    return out


def validate_login(payload):
    if not isinstance(payload, dict):
        raise ApiError(400, "Request body must be a JSON object.")
    email, pw = payload.get("email"), payload.get("password")
    errors = {}
    if not isinstance(email, str) or not EMAIL_RE.match(email.strip()) or len(email) > 254:
        errors["email"] = "Enter a valid email address."
    if not isinstance(pw, str) or not (1 <= len(pw) <= 256):
        errors["password"] = "Password is required."
    if errors:
        _fail(errors)
    return email.strip().lower(), pw


def validate_user_payload(payload, *, creating):
    if not isinstance(payload, dict):
        raise ApiError(400, "Request body must be a JSON object.")
    errors, out = {}, {}
    if creating or "display_name" in payload:
        out["display_name"] = _text(payload, "display_name", errors, required=True, min_len=2, max_len=80,
                                    label="display name")
    if creating:
        email = payload.get("email")
        if not isinstance(email, str) or not EMAIL_RE.match(email.strip()) or len(email) > 254:
            errors["email"] = "Enter a valid email address."
        else:
            out["email"] = email.strip().lower()
        pw = payload.get("password")
        if not isinstance(pw, str) or not (10 <= len(pw) <= 128):
            errors["password"] = "Password must be 10-128 characters."
        else:
            out["password"] = pw
    if creating or "role" in payload:
        out["role"] = _choice(payload, "role", ROLES, errors, required=True)
    if "active" in payload:
        if not isinstance(payload["active"], bool):
            errors["active"] = "Must be true or false."
        else:
            out["active"] = payload["active"]
    if errors:
        _fail(errors)
    if not out:
        raise ApiError(400, "Provide at least one field to update.")
    return out


def parse_page(args, default_size=10, max_size=50):
    try:
        page = int(args.get("page", 1))
        size = int(args.get("page_size", default_size))
    except ValueError:
        raise ApiError(400, "page and page_size must be integers.")
    if page < 1 or size < 1 or size > max_size:
        raise ApiError(400, f"page must be >= 1 and page_size between 1 and {max_size}.")
    return page, size


def parse_report_filters(args):
    errors = {}
    f = {
        "status": _choice(args, "status", STATUSES, errors),
        "category": _choice(args, "category", CATEGORIES, errors),
        "urgency": _choice(args, "urgency", URGENCY_LEVELS, errors),
        "date_from": parse_date(args.get("date_from"), "date_from", errors, allow_future=True, max_years=30),
        "date_to": parse_date(args.get("date_to"), "date_to", errors, allow_future=True, max_years=30),
        "q": clean_text(args.get("q", ""))[:40],
    }
    if f["date_from"] and f["date_to"] and f["date_from"] > f["date_to"]:
        errors["date_from"] = "Start date must not be after the end date."
    if errors:
        _fail(errors)
    return f
