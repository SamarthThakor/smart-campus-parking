# Smart Campus Parking

CS690 — Team 3: Samarth Thakor and Nirmal Naik.

Smart Campus Parking connects a student's permit and weekly class schedule to
parking recommendations. Administrators update reported lot availability and
review an audit history. A self-hosted OpenStreetMap campus map refreshes those
reported counts every 15 seconds while visible. It does not measure occupancy.

Website: https://smartcampusparking.34-233-200-219.sslip.io/

Repository: https://github.com/SamarthThakor/smart-campus-parking

## Release status

Smart Campus Parking is live on AWS Lightsail. The December 17, 2026 app release includes email verification, 12 LIU Post class destinations, and six demonstration lots with a capacity of 100 spaces each. See the [deployed source](https://github.com/SamarthThakor/smart-campus-parking/tree/f6c19637675dce3d924cffcc8d73fb6d79782541) and [release checks](https://github.com/SamarthThakor/smart-campus-parking/actions/runs/50134020507). The [MS6 release record](docs/MS6_RELEASE_STATUS.md) documents the earlier December 13 deployment.

Start with the [user and maintainer guide](docs/MS6_USER_GUIDE.md) for student
and administrator workflows, troubleshooting and definitions. The
[presentation talk track](docs/MS6_TALK_TRACK.md) includes a 19-minute demo and
presentation, followed by Q&A.

## Features and boundaries

- Student registration, sign-in, permit choice, weekly class editing, parking
  recommendation, alternatives, suggested parking time, export and deletion.
- Administrator lot updates and transactional audit history.
- Shared campus map with building and lot labels, accessible text lot buttons, and report timestamps that remain visible if an update fails.
- My profile: optional display name and current-password-confirmed password
  change. Password changes revoke all sessions for that account.
- Name editing supports both roles. Email and role cannot be edited through
  the profile form. Configure email verification to require a code for new
  student accounts, password changes, and student account deletion.

Counts, capacities, labels, permit rules and walking estimates are fictional
test data. The map geometry comes from OpenStreetMap. No separate staff account
role, reservations, sensors, GPS tracking, walking route or overtime charges are
implemented. See [map sources](docs/MAP_SOURCES.md) and [known issues](docs/MS6_PREPARATION.md).

## Prerequisites

- Git and Python 3.12 with `venv` and `pip`.
- A current browser; installed Chrome or Playwright Chromium for browser tests.
- SQLite is included with Python; no database server is required locally.
- Network access for the initial dependency download. Runtime map geometry is local.

The supported database is SQLite. The historical MySQL design and optional
driver are not a claim of a tested MySQL release.

## Clone and configure

```text
git clone https://github.com/SamarthThakor/smart-campus-parking.git
cd smart-campus-parking
python -m venv .venv
```

Activate on Windows PowerShell: `.venv\Scripts\Activate.ps1`.
On Linux/macOS: `source .venv/bin/activate`.
If activation is restricted, invoke `.venv\Scripts\python.exe` directly on Windows.

```text
python -m pip install -r requirements-dev.txt
python -c "import shutil; shutil.copyfile('.env.example', '.env')"
python -c "import secrets; print(secrets.token_hex(32))"
```

Copy the generated value into `.env` as `SECRET_KEY=your-generated-value`.
Do not commit `.env` or share the secret. Configure:

| Variable | Local value / meaning |
|---|---|
| `SECRET_KEY` | A locally generated random secret; keep stable across restarts |
| `APP_ENV` | `development` locally; `production` on the host |
| `CAMPUS_TIMEZONE` | `America/New_York` |
| `DATABASE_URL` | Omit to use `instance/parking.db`; a distinct SQLite path for isolated testing |
| `APP_HTTPS` | Omit locally; `1` only when HTTPS is actually configured |
| `TRUSTED_HOSTS` | Omit locally; exact deployed hostname in production |

### Enable email verification

Set `EMAIL_VERIFICATION_REQUIRED=1` in the server environment and configure
`SMTP_HOST`, `SMTP_PORT` (default 587), `SMTP_FROM`, `SMTP_USERNAME`, and
`SMTP_PASSWORD` for an authenticated SMTP sender that supports STARTTLS.
Use a sender address the SMTP service has authorized. Store the SMTP
password in the server environment file. Recipients can use Gmail or
any supported email provider.

Use an inbox you can access. The form rejects reserved sample addresses
such as `student@example.test`. The first submission emails a six-digit
code. Enter it in the same browser
to create the account, change a password, or confirm student account deletion. Codes expire after
10 minutes and can be resent after one minute. Existing accounts continue
to use their current credentials for ordinary sign-in. Test delivery to a
real inbox before enabling verification on a shared deployment.

## Start locally

```text
python -m flask --app app:create_app init-db
python -m flask --app app:create_app seed-demo
python -m flask --app app:create_app run
```

Open http://127.0.0.1:5000/. Local demo users are `alex@example.test` (student)
and `jordan@example.test` (administrator), with password `DemoParking123!`.
These are local-only fixtures. Production disables demo seeding.
Automatic migrations run at startup; do not point a development process at the
live database. Existing populated databases are not reset by seeding.

For a local environment without demo users, use `init-catalog` instead of
`seed-demo`, register students through the UI, and run
`python -m flask --app app:create_app create-admin` to create an administrator
through hidden password prompts. This cannot promote an existing student.

## Run verification

```text
python scripts/check.py
python -m playwright install chromium
python scripts/browser_demo.py
```

Alternatively set `BROWSER_CHANNEL=chrome` to use installed Chrome (PowerShell:
`$env:BROWSER_CHANNEL='chrome'`). Tests use disposable SQLite files and never
require production credentials. The first command runs compilation, pytest and
the 85% Python statement-coverage gate. Browser tests exercise real HTTP/SQLite,
restart persistence, map updates, network failures and profile/password controls.
Evidence is saved under `artifacts/` and `artifacts/browser/`.

GitHub Actions runs both suites on push/PR; a failed check must be corrected
before merge/release. Publishing source is not deployment. The old beta release
script deliberately rejects schema changes; do not bypass that guard for MS6.

## Architecture and maintenance

Browser HTML/CSS/JavaScript → same-origin Flask JSON API → SQLAlchemy → SQLite.
On AWS, nginx terminates HTTPS and forwards to Gunicorn on loopback.

| Location | Responsibility |
|---|---|
| `app/auth.py`, `app/security.py` | Authentication, CSRF, role checks, throttling, sessions |
| `app/profile.py` | Owner profile/permit changes, password changes, export/deletion |
| `app/schedules.py`, `app/validators.py` | Owner schedule CRUD and input validation |
| `app/parking.py`, `app/services.py` | Lot APIs, audit writes, map snapshots, ranking |
| `app/http.py` | JSON errors, request IDs and private error logging |
| `app/models.py`, `migrations/` | Database model and versioned schema changes |
| `app/static/`, `app/templates/` | UI, map geometry and client-side failure recovery |

Read the [current API reference](docs/API.md), [security/privacy notes](SECURITY.md),
[profile change design](docs/PROFILE_EDITING.md), and [MS6 release procedure](docs/DEPLOYMENT_MS6.md).

The live SQLite file is private at `/var/lib/smart-campus-parking/parking.db`.
There is no public database URL. Never commit production data, session cookies,
secrets, or database backups. Use the database read-only for demonstrations.
Historical milestone reports/evidence remain under `docs/`; they describe their
recorded releases, not the status of later changes.

The deployed map release passed 115 automated tests and 51 browser workflow checks. Python statement coverage was 95.28% in the release checkout. Earlier MS6 evidence remains under `docs/ms6-evidence/`.
