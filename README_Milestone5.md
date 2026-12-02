# Smart Campus Parking - Milestone 5 beta

CS690 | Samarth Thakor and Nirmal Naik

## Beta changes

- LIU Post map uses self-hosted OpenStreetMap roads, building footprints and parking geometry. Availability comes from the same SQLite records administrators edit and polls every 15 seconds while the page is visible.
- Markers and keyboard-accessible lot buttons show open/full/closed status, counts, permitted categories and report timestamps. Refresh failures preserve last-known counts and label them stale. The map drawing can fail independently while the text availability list remains usable.
- Twelve-second browser request deadlines, readable network/proxy errors, preserved administrator forms, and safe backend exception responses improve failure recovery. Mutations are never automatically retried.
- A CI-gated upgrade script verifies a successful main-branch CI run for the exact release SHA before touching the live service. It takes a SQLite backup and rolls code back if health verification fails. This narrow upgrade refuses schema/dependency changes.

Map geometry is real community-mapped campus geography, not university-certified surveying. Lot A/B/C and Staff Lot are demonstration labels assigned to mapped parking areas. Capacities, counts, permit rules and walking estimates remain fictional. No reservations, sensors, GPS collection, official penalties or measured travel-time savings are claimed.

## Run and test

Python 3.12:

```text
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m flask --app app:create_app seed-demo
python -m flask --app app:create_app run
```

Seed only a new local database. Live demo accounts are disabled.

```text
python scripts/check.py
python -m playwright install chromium
python scripts/browser_demo.py
```

Use `BROWSER_CHANNEL=chrome` if using installed Chrome. Tests use isolated databases. Backend results and statement coverage are saved under `artifacts/`; browser results and screenshots under `artifacts/browser/`. CI runs both suites on pushes and pull requests, with an 85% statement-coverage gate. See `.github/workflows/ci.yml`.

Current verified local evidence: 68 application/backend tests plus 12 release-policy tests; 30 browser workflow checks. See `docs/ms5-evidence/` for the final recorded run. Coverage measures application/migration Python statements, not JavaScript or the deployment script. Browser checks cover the JavaScript flows.

## Release and remaining submission work

See [beta operations](docs/DEPLOYMENT_BETA.md), [map sources](docs/MAP_SOURCES.md), and [beta error handling](docs/RELIABILITY_BETA.md).

The peer review is a separate report owned by Samarth Thakor. Findings about another team's application have not been supplied and must not be invented. A passing local beta is not proof of a completed cloud upgrade; record that separately after deployment.

Overtime penalties remain excluded because no approved duration, grace period or charge policy and no arrival/departure tracking exist. The map is now implemented; the alpha map deferral no longer applies.
