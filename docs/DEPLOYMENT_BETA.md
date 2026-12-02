# Beta release procedure for the existing AWS host

The existing HTTPS app responded 200 / {"status":"ok"} on December 1, 2026 before this beta upgrade. This confirms the old live service only, not the beta deployment.

1. Confirm the AWS account remains within the authorized free-credit plan. Do not upgrade or create paid resources. Use the existing Lightsail browser SSH access; no new credentials or firewall changes are required.
2. Merge only after the backend and browser CI checks pass. Wait for the merged main commit's own CI run to pass.
3. Obtain the reviewed `scripts/release_beta.py` from that exact public commit. Run `python3 release_beta.py FULL_SHA` to check CI without changing the host.
4. From the host, run `sudo python3 release_beta.py FULL_SHA --deploy`. The script verifies exact-SHA main-branch CI, remote identity, clean tracked files and main ancestry; refuses schema/dependency changes; stops the service, takes a private SQLite-consistent backup, changes code and starts the service. A failed health check restores the previous code. It does not restore an older database or discard new user writes. No schema changes are part of this beta.
5. Verify external HTTPS, beta footer, login, map loading, student/admin availability propagation, schedules, recommendations and health. Record deployed SHA, CI URL, backup location and result without credentials. If sign-in is needed, the account owner enters it privately.

The gate is enforced by this release script. A privileged operator can bypass any script, so this is not a claim of an immutable hosting policy or automatic deployment. CI runs automatically; deployment remains an explicit operational step. API errors, rate limits, absent or pending CI evidence fail closed before service changes.

Backups are private under `/var/backups/smart-campus-parking`; do not publish them. The existing application database stays at `/var/lib/smart-campus-parking/parking.db`. Do not rerun the fresh-host alpha installer.

CI API reference: https://docs.github.com/en/rest/actions/workflow-runs#list-workflow-runs-for-a-workflow
