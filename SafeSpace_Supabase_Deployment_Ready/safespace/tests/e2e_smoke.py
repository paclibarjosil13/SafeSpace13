"""Optional browser smoke test (needs `pip install playwright && playwright install chromium`).
Runs the real Flask app + real frontend against an IN-MEMORY fake database - never production.
    python tests/e2e_smoke.py
"""
import logging, os, sys, threading
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from werkzeug.serving import make_server  # noqa: E402
from app import create_app  # noqa: E402
from tests.fakes import FakeAuth, FakeDB  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

db, fa = FakeDB(), FakeAuth()
for uid, email, role, name in (("a1", "admin@test.local", "admin", "Alex Admin"), ("s1", "staff@test.local", "guidance_staff", "Sam Staff")):
    fa.add_account(email, "correct-horse-1", uid)
    db.store.setdefault("users", {})[uid] = {"display_name": name, "email": email, "role": role, "active": True,
                                             "created_at": datetime.now(timezone.utc), "updated_at": datetime.now(timezone.utc)}
app = create_app({"COOKIE_SECURE": False, "RATELIMIT_ENABLED": False}, db=db, auth_provider=fa)
srv = make_server("127.0.0.1", 5055, app, threaded=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()
logging.getLogger("werkzeug").setLevel(logging.ERROR)
import re
# 401/404 network errors are produced on purpose by the negative-path steps below; CSP violations etc. still fail the run
EXPECTED = re.compile(r"status of (401|404)")
BASE, problems, steps = "http://127.0.0.1:5055", [], []


def step(msg):
    steps.append(msg); print("OK  ", msg)


with sync_playwright() as p:
    browser = p.chromium.launch()
    ctx = browser.new_context(viewport={"width": 1100, "height": 900})
    page = ctx.new_page()
    page.on("console", lambda m: problems.append(f"console {m.type}: {m.text}") if m.type in ("error", "warning") and not EXPECTED.search(m.text) else None)
    page.on("pageerror", lambda e: problems.append(f"pageerror: {e}"))

    # --- public: validation, anonymous submit, confirmation ---
    page.goto(BASE + "/report")
    page.click("#submit-btn")
    assert page.inner_text("#err-reporter_type"), "client validation should flag reporter type"
    step("client-side validation blocks an empty form")
    page.select_option("#reporter_type", "student")
    page.check("#is_anonymous")
    assert not page.is_visible("#name-field")
    page.fill("#incident_date", datetime.now(timezone.utc).date().isoformat())
    page.select_option("#incident_category", "cyberbullying")
    page.fill("#description", "Repeated hurtful messages in a group chat over two weeks.")
    page.click("#submit-btn")
    page.wait_for_selector("#confirm-panel:not([hidden])")
    code = page.inner_text("#ref-code")
    assert code.startswith("SS-") and "SS-" not in page.url, page.url
    step(f"anonymous report submitted, code shown once, not in URL ({code})")
    doc = next(iter(db.store["bullying_reports"].values()))
    assert doc["reporter_name"] is None and doc["reporter_contact"] is None
    step("anonymous report stored with no name/contact")

    # --- public: status lookup ---
    page.goto(BASE + "/status")
    page.fill("#reference_code", code.lower())
    page.click("#status-btn")
    page.wait_for_selector("#status-result:not([hidden])")
    assert "Cyberbullying" not in page.inner_text("#status-result") and "New" in page.inner_text("#status-result")
    step("status lookup shows limited status only")
    page.fill("#reference_code", "SS-AAAAA-BBBBB"); page.click("#status-btn")
    page.wait_for_selector("#err-reference_code:not(:empty)")
    step("unknown code shows a friendly error")

    # --- staff: unauthenticated redirect, bad login, login ---
    page.goto(BASE + "/staff")
    page.wait_for_url("**/staff/login")
    step("unauthenticated /staff redirects to login")
    page.fill("#email", "staff@test.local"); page.fill("#password", "wrong"); page.click("#login-btn")
    page.wait_for_selector("#form-error:not(:empty)")
    step("bad password shows error")
    page.fill("#password", "correct-horse-1"); page.click("#login-btn")
    page.wait_for_url("**/staff")
    page.wait_for_selector("#stat-cards .stat")
    assert "1" in page.inner_text("#stat-cards")
    step("staff login works; dashboard shows real counts")

    # --- reports: list, filter, view, edit, intervention ---
    page.click("a[data-view=reports]")
    page.wait_for_selector("#reports-body tr")
    page.select_option("#f-status", "closed"); page.click("#filter-form button[type=submit]")
    page.wait_for_selector("#reports-empty:not([hidden])")
    step("filter with no matches shows empty state")
    page.click("#filter-reset")
    page.wait_for_selector("#reports-body tr")
    page.fill("#f-q", code[3:8]); page.click("#filter-form button[type=submit]")
    page.wait_for_selector("#reports-body tr")
    page.click("#reports-body button")
    page.wait_for_selector("#report-dialog[open] .detail")
    assert "Anonymous" in page.inner_text("#rd-body")
    step("search by reference code + single-record view")
    page.click("text=Edit report")
    assert page.input_value("#e-status") == "new"
    step("edit form pre-filled")
    page.select_option("#e-status", "under_review"); page.select_option("#e-assigned_staff_id", "s1")
    page.click("text=Save changes")
    page.wait_for_selector(".detail .b-under_review")
    step("update saved and detail refreshed")
    page.click("text=Edit report"); page.click("text=Cancel")
    page.wait_for_selector(".detail")
    step("cancel returns without saving")
    page.select_option("#e-action_type", "counseling_session")
    page.fill("#e-action_notes", "Met with the student and agreed on a plan.")
    page.click("text=Add action")
    page.wait_for_selector(".iv")
    assert "Met with the student" in page.inner_text(".iv")
    step("intervention created and listed")
    assert len(db.store["interventions"]) == 1
    page.click("#rd-close")
    page.click("a[data-view=analytics]")
    page.wait_for_selector("#summary .card")
    step("analytics summary renders")
    page.click("a[data-view=settings]")
    page.wait_for_selector("#p-email:not(:empty)")
    assert page.input_value("#p-name") == "Sam Staff" and not page.is_visible("#admin-panel")
    step("settings: profile shown, admin panel hidden for guidance staff")
    page.click("#logout-btn"); page.wait_for_url("**/staff/login")

    # --- admin: delete with confirmation ---
    page.fill("#email", "admin@test.local"); page.fill("#password", "correct-horse-1"); page.click("#login-btn")
    page.wait_for_url("**/staff")
    page.click("a[data-view=reports]"); page.wait_for_selector("#reports-body tr")
    page.click("#reports-body button"); page.wait_for_selector("#report-dialog[open] .detail")
    page.click("text=Delete report")
    page.click("#cd-no")
    assert len(db.store["bullying_reports"]) == 1
    step("delete cancelled -> record kept")
    page.click("text=Delete report"); page.click("#cd-yes")
    page.wait_for_selector("#reports-empty:not([hidden])")
    assert not db.store["bullying_reports"] and not db.store["interventions"]
    step("delete confirmed -> report + interventions removed, list refreshed")
    page.click("a[data-view=settings]"); page.wait_for_selector("#users-body tr")
    step("admin sees staff accounts")

    # --- mobile layout: no horizontal page scroll ---
    m = browser.new_context(viewport={"width": 375, "height": 800}).new_page()
    for path in ("/", "/report", "/status", "/staff/login"):
        m.goto(BASE + path)
        assert m.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1"), "h-scroll on " + path
    step("mobile (375px) layout has no horizontal overflow on public pages")
    if os.environ.get("SHOTS"):
        os.makedirs(os.environ["SHOTS"], exist_ok=True)
        for name, path in (("home", "/"), ("report", "/report"), ("login", "/staff/login")):
            page.goto(BASE + path); page.screenshot(path=f"{os.environ['SHOTS']}/{name}.png", full_page=True)
    browser.close()

srv.shutdown()
print("\nConsole/page problems:", problems or "none")
sys.exit(1 if problems else 0)
