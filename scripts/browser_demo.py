"""Exercise the real browser -> HTTP -> persistent SQLite workflow and capture evidence."""

import json
import os
from pathlib import Path
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timedelta
from urllib.request import urlopen
from urllib.parse import parse_qs, urlparse
from zoneinfo import ZoneInfo
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "artifacts" / "browser"
OUT.mkdir(parents=True, exist_ok=True)
TMP = Path(tempfile.mkdtemp(prefix="browser-", dir=OUT))
DB = TMP / "parking.db"
env = os.environ.copy()
env.update(
    DATABASE_URL="sqlite:///" + DB.as_posix(), SECRET_KEY="browser-test-only-secret"
)
with socket.socket() as s:
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
URL = f"http://127.0.0.1:{port}"
log = (OUT / "startup.log").open("w", encoding="utf-8")
process = None


def start():
    p = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "flask",
            "--app",
            "app:create_app",
            "run",
            "--port",
            str(port),
        ],
        cwd=ROOT,
        env=env,
        stdout=log,
        stderr=log,
    )
    for _ in range(100):
        if p.poll() is not None:
            raise RuntimeError("Server failed; inspect startup.log")
        try:
            if urlopen(URL + "/api/health", timeout=1).status == 200:
                return p
        except OSError:
            time.sleep(0.1)
    p.terminate()
    raise RuntimeError("Server startup timed out")


def sign_in(page, email, password="DemoParking123!"):
    page.goto(URL)
    page.get_by_label("Email", exact=True).fill(email)
    page.get_by_label("Password", exact=True).fill(password)
    page.get_by_role("button", name="Sign in", exact=True).click()
    expect(page.locator("#dashboard")).to_be_visible()


def screenshot(page, name):
    page.screenshot(path=str(OUT / name), full_page=True)


def account_action(page, action):
    page.locator("#account-menu summary").click()
    page.get_by_role("navigation", name="Account navigation").get_by_role(
        "button", name=action, exact=True
    ).click()


try:
    subprocess.run(
        [sys.executable, "-m", "flask", "--app", "app:create_app", "seed-demo"],
        cwd=ROOT,
        env=env,
        stdout=log,
        stderr=log,
        check=True,
    )
    process = start()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            headless=True, channel=os.environ.get("BROWSER_CHANNEL") or None
        )
        context = browser.new_context(
            viewport={"width": 1100, "height": 900}, device_scale_factor=1
        )
        context.set_default_timeout(10000)
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(URL)
        page.get_by_role("button", name="Create a student account").click()
        page.get_by_label("Email", exact=True).fill("mvp@example.test")
        page.get_by_label("Password", exact=True).fill("DemoParking123!")
        page.get_by_role("button", name="Create account", exact=True).click()
        expect(page.locator("#dashboard")).to_be_visible()
        expect(page.locator("#campus-map svg")).to_be_visible()
        expect(page.locator("#map-lot-1")).to_contain_text("10 reported spaces")
        expect(page.locator("#map-lot-1")).to_contain_text("Count reported")
        expect(page.locator("#map-lot-5")).to_contain_text("Lot D: open (100 capacity)")
        expect(page.locator("#map-lot-5")).to_contain_text("No count reported yet")
        expect(page.locator("#map-lot-6")).to_contain_text("Staff Parking B")
        assert page.locator("#map-lot-list button").evaluate_all("(buttons) => buttons.map(button => button.id)") == [
            f"map-lot-{lot}" for lot in (1, 2, 3, 5, 4, 6)
        ]
        expect(page.locator("#campus-map .map-lot-label")).to_have_text(
            ["Lot A", "Lot B", "Lot C", "Lot D", "Staff Parking A", "Staff Parking B"]
        )
        expect(page.locator("#campus-map .map-building-label").get_by_text("Schwartz Library", exact=True)).to_be_visible()
        expect(page.locator("#schedule-panel")).to_be_hidden()
        expect(page.locator("#delete-account")).to_be_hidden()
        expect(page.locator("#building option").get_by_text("B. Davis Schwartz Library", exact=True)).to_have_count(1)
        expect(page.locator("#building option").get_by_text("Pell Hall (Life Sciences)", exact=True)).to_have_count(1)
        page.get_by_label("Permit type", exact=True).select_option("1")
        page.get_by_role("button", name="Save permit", exact=True).click()
        expect(page.locator("#message")).to_have_text("Permit saved.")
        account_action(page, "Class schedule")
        expect(page.get_by_role("heading", name="Class schedule", exact=True)).to_be_focused()
        expect(page.locator("#dashboard-home")).to_be_hidden()
        tomorrow = datetime.now(ZoneInfo("America/New_York")) + timedelta(days=1)
        form = page.locator("#class-form")
        form.get_by_label("Class name").fill("Database Systems")
        form.get_by_label("Day", exact=True).select_option(str(tomorrow.weekday()))
        form.get_by_label("Building", exact=True).select_option("1")
        form.get_by_label("Start time").fill("10:00")
        form.get_by_label("End time").fill("11:00")
        form.get_by_role("button", name="Add class", exact=True).click()
        expect(page.locator("#classes")).to_contain_text("Database Systems")
        page.locator("#classes").screenshot(path=str(OUT / "saved-schedule.png"))
        page.locator("#class-form").screenshot(path=str(OUT / "class-form.png"))
        account_action(page, "Dashboard")
        expect(page.locator("#recommendation h3")).to_have_text("Lot B")
        expect(page.locator("#recommendation")).to_contain_text("5-minute arrival buffer")
        expect(page.locator("#map-directions")).to_have_text("Directions to Lot B")
        screenshot(page, "01-student-saved.png")
        page.locator("#recommendation").screenshot(path=str(OUT / "student-plan.png"))
        with sqlite3.connect(DB) as conn:
            row = conn.execute(
                "SELECT c.title,u.email,u.permit_id FROM class_session c JOIN user u ON u.user_id=c.user_id WHERE u.email=?",
                ("mvp@example.test",),
            ).fetchone()
            assert row == ("Database Systems", "mvp@example.test", 1)
        # Restart the actual server process against the same file, then sign in again.
        process.terminate()
        process.wait(timeout=10)
        process = start()
        context.clear_cookies()
        sign_in(page, "mvp@example.test")
        account_action(page, "Class schedule")
        expect(page.locator("#classes")).to_contain_text("Database Systems")
        account_action(page, "Dashboard")
        expect(page.locator("#recommendation h3")).to_have_text("Lot B")
        screenshot(page, "02-after-restart.png")
        admin_context = browser.new_context(viewport={"width": 1100, "height": 900})
        admin_context.set_default_timeout(10000)
        admin = admin_context.new_page()
        sign_in(admin, "jordan@example.test")
        expect(admin.locator("#history-panel")).to_be_hidden()
        expect(admin.get_by_role("form", name="Staff Parking A", exact=True)).to_be_visible()
        expect(admin.get_by_role("form", name="Staff Parking B", exact=True)).to_be_visible()
        expect(admin.get_by_role("form", name="Lot D", exact=True)).to_be_visible()
        expect(admin.locator("#campus-map .map-lot-label")).to_have_text(
            ["Lot A", "Lot B", "Lot C", "Lot D", "Staff Parking A", "Staff Parking B"]
        )
        expect(admin.get_by_role("form", name="Lot D", exact=True).locator('input[type="number"]')).to_have_attribute("max", "100")
        lot = admin.get_by_role("form", name="Lot B", exact=True)
        status = lot.get_by_label("Lot status")
        spaces = lot.locator('input[type="number"]')
        original_spaces = spaces.input_value()
        spaces.fill("0")
        expect(status).to_have_value("closed")
        status.select_option("open")
        spaces.fill(original_spaces)
        status.select_option("closed")
        expect(spaces).to_have_value("0")
        lot.get_by_role("button", name="Save lot").click()
        expect(admin.locator("#message")).to_contain_text("Lot B saved")
        expect(
            admin.get_by_role("form", name="Lot B", exact=True).get_by_label(
                "Lot status"
            )
        ).to_have_value("closed")
        screenshot(admin, "03-admin-closed.png")
        admin.get_by_role("form", name="Lot B", exact=True).screenshot(
            path=str(OUT / "admin-lot.png")
        )
        page.get_by_role("button", name="Refresh parking").click()
        expect(page.locator("#recommendation h3")).to_have_text("Lot A")
        screenshot(page, "04-student-updated.png")
        page.locator("#recommendation").screenshot(path=str(OUT / "updated-plan.png"))
        with sqlite3.connect(DB) as conn:
            closed = conn.execute(
                "SELECT status FROM parking_lot WHERE lot_id=2"
            ).fetchone()[0]
            audit = conn.execute(
                "SELECT lot_id,actor_id,changes_json FROM lot_update"
            ).fetchall()
            revision = conn.execute(
                "SELECT version_num FROM alembic_version"
            ).fetchone()[0]
        assert closed == "closed" and len(audit) == 1
        # Exercise editing, server-side validation, and deletion through the UI.
        account_action(page, "Class schedule")
        page.locator("#classes").get_by_role("button", name="Edit", exact=True).click()
        form.get_by_label("End time").fill("09:00")
        form.get_by_role("button", name="Save changes").click()
        expect(page.locator("#message")).to_contain_text("end time after start time")
        form.get_by_label("End time").fill("11:00")
        form.get_by_label("Class name").fill("Database Systems Revised")
        form.get_by_role("button", name="Save changes").click()
        expect(page.locator("#classes")).to_contain_text("Database Systems Revised")
        page.on("dialog", lambda dialog: dialog.accept())
        page.locator("#classes").get_by_role(
            "button", name="Delete", exact=True
        ).click()
        expect(page.locator("#classes")).to_contain_text("Your schedule is empty")
        page.set_viewport_size({"width": 390, "height": 844})
        assert page.evaluate(
            "document.documentElement.scrollWidth <= window.innerWidth"
        )
        # Alpha privacy, audit, and stored-XSS regressions in a real browser.
        account_action(admin, "History")
        expect(admin.get_by_role("heading", name="Recent administrator changes")).to_be_focused()
        expect(admin.locator("#dashboard-home")).to_be_hidden()
        admin.locator("#history-panel").get_by_role("button", name="Refresh", exact=True).click()
        expect(admin.locator("#audit-history")).to_contain_text("closed")
        export = page.request.get(URL + "/api/me/export")
        assert export.ok and export.json()["account"]["email"] == "mvp@example.test"
        assert "password_hash" not in export.text()
        payload = "<img src=x onerror=alert(1)>"
        form.get_by_label("Class name").fill(payload)
        form.get_by_label("Day", exact=True).select_option(str(tomorrow.weekday()))
        form.get_by_label("Building", exact=True).select_option("1")
        form.get_by_label("Start time").fill("10:00")
        form.get_by_label("End time").fill("11:00")
        form.get_by_role("button", name="Add class", exact=True).click()
        expect(page.locator("#classes")).to_contain_text(payload)
        assert page.locator("#classes img").count() == 0
        assert page.evaluate(
            "document.documentElement.scrollWidth <= window.innerWidth"
        )
        screenshot(page, "05-alpha-student-mobile.png")
        screenshot(admin, "06-alpha-admin-history.png")
        account_action(admin, "Dashboard")
        account_action(page, "Dashboard")
        privacy = page.request.get(URL + "/privacy")
        assert privacy.ok and "What this beta stores" in privacy.text()
        # Beta fault injection: keep existing content and recover without re-login.
        previous_plan = page.locator("#recommendation").inner_text()
        context.set_offline(True)
        page.locator("#refresh").click()
        expect(page.locator("#message")).to_contain_text("Cannot reach the server")
        assert page.locator("#recommendation").inner_text() == previous_plan
        context.set_offline(False)
        page.route("**/api/recommendations", lambda route: route.fulfill(
            status=502, content_type="text/html", body="<h1>Proxy unavailable</h1>"))
        page.locator("#refresh").click()
        expect(page.locator("#message")).to_contain_text("unreadable response")
        page.unroute("**/api/recommendations")
        stalled_routes = []
        page.route("**/api/recommendations", lambda route: stalled_routes.append(route))
        page.locator("#refresh").click()
        expect(page.locator("#message")).to_contain_text("timed out", timeout=16000)
        for stalled_route in stalled_routes:
            stalled_route.abort()
        page.unroute("**/api/recommendations")
        page.locator("#refresh").click()
        expect(page.locator("#recommendation")).to_contain_text("Lot A")
        old_lots = admin.locator("#lots").inner_text()
        admin.route("**/api/admin/lots", lambda route: route.fulfill(
            status=503, content_type="application/json",
            body='{"error":{"message":"Parking data is temporarily unavailable."}}'))
        admin.evaluate("refreshAdmin().catch(report)")
        expect(admin.locator("#message")).to_contain_text("temporarily unavailable")
        assert admin.locator("#lots").inner_text() == old_lots
        admin.unroute("**/api/admin/lots")
        admin.evaluate("refreshAdmin()")
        # The student map must change automatically after an administrator save.
        lot_a_form=admin.get_by_role("form", name="Lot A", exact=True)
        lot_a_form.locator('input[type="number"]').fill("7")
        lot_a_form.get_by_role("button", name="Save lot").click()
        expect(page.locator("#map-lot-1")).to_contain_text("7 reported spaces",timeout=20000)
        page.locator("#map-lot-1").click()
        expect(page.locator("#map-details")).to_contain_text("Count reported")
        directions = urlparse(page.locator("#map-directions").get_attribute("href"))
        assert directions.netloc == "www.google.com"
        assert parse_qs(directions.query)["destination"] == ["40.816396,-73.594931"]
        viewport = page.locator("#campus-map")
        viewport.scroll_into_view_if_needed()
        svg = viewport.locator("svg")
        page.get_by_role("button", name="Zoom in campus map").click()
        zoomed = svg.get_attribute("viewBox")
        area = viewport.bounding_box()
        assert area
        x, y = area["x"] + area["width"] * 0.5, area["y"] + area["height"] * 0.3
        page.mouse.move(x, y)
        page.mouse.wheel(0, 40)
        expect(svg).not_to_have_attribute("viewBox", zoomed)
        scrolled = svg.get_attribute("viewBox")
        page.mouse.move(x, y)
        page.mouse.down()
        page.mouse.move(x + 40, y, steps=4)
        page.mouse.up()
        expect(svg).not_to_have_attribute("viewBox", scrolled)
        dragged = svg.get_attribute("viewBox")
        viewport.press("ArrowRight")
        expect(svg).not_to_have_attribute("viewBox", dragged)
        page.get_by_role("button", name="Reset map").click()
        expect(svg).to_have_attribute("viewBox", "0 0 1000 850")
        page.route("**/api/map/lots", lambda route: route.fulfill(status=503,
            content_type="application/json",body='{"error":{"message":"Database temporarily unavailable."}}'))
        page.locator("#map-refresh").click()
        expect(page.locator("#map-status")).to_contain_text("last report times")
        expect(page.locator("#map-lot-1")).to_contain_text("Count reported")
        expect(page.locator("#map-lot-1")).not_to_contain_text("reported spaces")
        page.unroute("**/api/map/lots")
        page.locator("#map-refresh").click()
        expect(page.locator("#map-status")).to_contain_text("Connected")
        expect(page.locator("#map-lot-1")).to_contain_text("7 reported spaces")
        screenshot(page,"07-beta-campus-map-mobile.png")
        screenshot(admin,"08-beta-campus-map-admin.png")
        # Real browser profile controls use the same persisted owner record.
        page.locator("#account-menu summary").press("Enter")
        expect(page.get_by_role("button", name="Sign out", exact=True)).to_be_visible()
        page.get_by_role("button", name="My profile", exact=True).press("Escape")
        expect(page.get_by_role("navigation", name="Account navigation")).to_be_hidden()
        expect(page.locator("#account-menu summary")).to_be_focused()
        account_action(page, "My profile")
        expect(page.get_by_role("heading", name="My profile", exact=True)).to_be_focused()
        expect(page.locator("#dashboard-home")).to_be_hidden()
        account_action(page, "Dashboard")
        expect(page.locator("#student")).to_be_visible()
        expect(page.locator("#profile-panel")).to_be_hidden()
        account_action(page, "My profile")
        profile = page.locator('#profile-form')
        profile.get_by_label('Display name', exact=True).fill('Taylor <img src=x onerror=alert(1)>')
        profile.get_by_role('button', name='Save profile').click()
        expect(page.locator('#profile-message')).to_have_text('Profile saved.')
        expect(page.locator('#account')).to_contain_text('Taylor <img')
        assert page.locator('#account img').count() == 0
        page.reload()
        account_action(page, "My profile")
        expect(profile.get_by_label('Display name', exact=True)).to_have_value('Taylor <img src=x onerror=alert(1)>')
        with sqlite3.connect(DB) as conn:
            assert conn.execute('SELECT display_name FROM user WHERE email=?', ('mvp@example.test',)).fetchone()[0].startswith('Taylor <img')
        profile.get_by_label('Display name', exact=True).fill('Taylor Student')
        context.set_offline(True)
        profile.get_by_role('button', name='Save profile').click()
        expect(page.locator('#profile-message')).to_contain_text('Cannot reach')
        expect(profile.get_by_label('Display name', exact=True)).to_have_value('Taylor Student')
        expect(profile.get_by_role('button', name='Save profile')).to_be_enabled()
        context.set_offline(False)
        profile.get_by_role('button', name='Save profile').click()
        expect(page.locator('#profile-message')).to_have_text('Profile saved.')
        account_action(admin, "My profile")
        expect(admin.locator("#dashboard-home")).to_be_hidden()
        account_action(admin, "Dashboard")
        expect(admin.locator("#admin")).to_be_visible()
        expect(admin.locator("#student")).to_be_hidden()
        account_action(admin, "My profile")
        admin.locator('#profile-form').get_by_label('Display name', exact=True).fill('Parking Administrator')
        admin.get_by_role('button', name='Save profile', exact=True).click()
        expect(admin.locator('#profile-message')).to_have_text('Profile saved.')
        assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
        screenshot(page, '09-profile-student-mobile.png')
        screenshot(admin, '10-profile-admin.png')
        page.locator("#account-menu summary").click()
        page.evaluate("window.scrollTo(0, 0)")
        page.screenshot(path=str(OUT / "11-account-menu-mobile.png"))
        page.locator("#account-menu summary").press("Escape")
        admin.locator("#account-menu summary").click()
        admin.evaluate("window.scrollTo(0, 0)")
        admin.screenshot(path=str(OUT / "12-account-menu-admin.png"))
        admin.locator("#account-menu summary").press("Escape")
        second_context = browser.new_context()
        second_page = second_context.new_page()
        sign_in(second_page, 'mvp@example.test')
        password_form = page.locator('#password-form')
        password_form.get_by_label('Current password', exact=True).fill('DemoParking123!')
        password_form.get_by_label('New password', exact=True).fill('UpdatedParking456!')
        password_form.get_by_label('Confirm new password', exact=True).fill('DoesNotMatch456!')
        password_form.get_by_role('button', name='Change password').click()
        expect(page.locator('#password-message')).to_have_text('New passwords do not match.')
        password_form.get_by_label('Current password', exact=True).fill('wrong-password')
        password_form.get_by_label('Confirm new password', exact=True).fill('UpdatedParking456!')
        password_form.get_by_role('button', name='Change password').click()
        expect(page.locator('#password-message')).to_have_text('Current password is incorrect.')
        password_form.get_by_label('Current password', exact=True).fill('DemoParking123!')
        password_form.get_by_label('New password', exact=True).fill('UpdatedParking456!')
        password_form.get_by_label('Confirm new password', exact=True).fill('UpdatedParking456!')
        password_form.get_by_role('button', name='Change password').click()
        expect(page.locator('#login-panel')).to_be_visible()
        expect(page.locator('#message')).to_contain_text('Password changed.')
        second_page.reload()
        expect(second_page.locator('#login-panel')).to_be_visible()
        second_context.close()
        sign_in(page, 'mvp@example.test', 'UpdatedParking456!')
        expect(page.locator('#account')).to_contain_text('Taylor Student')
        expect(admin.locator('#dashboard')).to_be_visible()
        expect(admin.locator("#student-account-data")).to_be_hidden()
        account_action(page, "My profile")
        delete_form = page.locator("#delete-account")
        delete_form.get_by_label("Confirm your password to delete your account").fill(
            "UpdatedParking456!"
        )
        delete_form.get_by_role("button", name="Delete my account").click()
        expect(page.locator("#login-panel")).to_be_visible()
        with sqlite3.connect(DB) as conn:
            assert (
                conn.execute(
                    "SELECT count(*) FROM user WHERE email=?", ("mvp@example.test",)
                ).fetchone()[0]
                == 0
            )
            assert (
                conn.execute(
                    "SELECT count(*) FROM auth_session WHERE user_id NOT IN (SELECT user_id FROM user)"
                ).fetchone()[0]
                == 0
            )
        assert not errors, errors
        account_action(admin, "Sign out")
        expect(admin.locator("#login-panel")).to_be_visible()
        expect(admin.locator("#account-menu")).to_be_hidden()
        report = {
            "result": "passed",
            "checks": [
                "student registration",
                "permit persistence",
                "class creation",
                "Lot B recommendation",
                "database row verified",
                "server restart persistence",
                "admin closure",
                "Lot A after refresh",
                "audit transaction",
                "invalid edit rejected",
                "valid edit",
                "delete",
                "mobile no overflow",
                "no JavaScript errors",
                "admin history visible",
                "owner export without credentials",
                "stored XSS rendered as text",
                "mobile layout with hostile text",
                "privacy notice",
                "account deletion through UI",
                "no orphan sessions",
                "offline error preserves parking plan",
                "HTML proxy error is readable",
                "request timeout provides save-status guidance",
                "student refresh recovers after network failure",
                "admin outage preserves lot forms and recovers",
                "campus map displays local OSM geometry",
                "student map automatically reflects administrator save",
                "map details include report timestamp",
                "map outage preserves report times and recovers",
                "profile saves and persists in SQLite after reload",
                "profile name renders markup as text",
                "offline profile save preserves input and recovers",
                "administrator profile editing",
                "mobile profile without overflow",
                "password confirmation mismatch rejected",
                "incorrect current password rejected",
                "password change signs out current and second browser sessions",
                "new password login retains display name",
                "lot buttons show the original report time",
                "class form offers LIU Post destinations",
                "parking recommendation explains the arrival buffer",
                "student account menu opens the profile and returns to the student dashboard",
                "administrator account menu returns to the administrator dashboard",
                "account menu supports keyboard dismissal and focus restoration",
                "sign out through the account menu returns to sign-in",
                "schedule and history occupy their own role-specific views",
                "account deletion is accessible from the student profile",
                "three updated lot names are represented in the live browser fixtures",
                "directions follow the recommended or selected lot",
                "zoomed map pans by wheel, drag and keyboard and resets",
            ],
            "schema_revision": revision,
            "saved_class_before_deletion": list(row),
            "admin_change": {"lot_id": 2, "status": closed, "audit_rows": len(audit)},
            "database_type": "file-backed SQLite",
            "timezone": "America/New_York",
        }
        (OUT / "result.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(json.dumps(report, indent=2))
        browser.close()
finally:
    if process and process.poll() is None:
        process.terminate()
        process.wait(timeout=10)
    log.close()
