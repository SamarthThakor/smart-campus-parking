# MS6 deployment preparation — not executed

The profile change adds a database column. `scripts/release_beta.py` correctly
refuses this release because it was designed only for schema-free upgrades.
Do not remove that guard or run the fresh-host installer over the live system.

Before deployment:

1. Review and merge the final changes after CI passes. Record the exact main
   commit and successful workflow. Receive/process MS5 feedback or accurately
   document that none has been received.
2. Check the existing Lightsail account's current free-credit/billing state.
   Only free credits are authorized; no paid upgrades/new resources.
3. Verify the host checkout is clean; identify its installed release and service.
   Inspect logs/health and record the pre-change state without printing secrets.
4. Rehearse `0003_alpha_security` → `0004_profile_name` on a private SQLite backup
   or disposable fixture. Check counts and relationships, existing login and lot
   data, migration idempotence, and the application's rollback compatibility.
5. During a short maintenance window, stop application writers and take a
   timestamped SQLite-consistent backup (Python's backup API), outside the public
   repo. Protect the backup and preserve ownership. Record its path privately.
6. Check out the verified commit. Load the existing private environment without
   printing it; run the normal Flask `init-db` command as the application user.
   Run `init-catalog` in that same environment to add Humanities Hall and Hillwood
   Commons with their illustrative walks. It preserves existing lot counts,
   accounts, schedules and catalog entries. Never run `seed-demo` against
   production. Start the service and verify health.
7. Verify HTTPS, existing student/admin workflows, profile save/reload, direct
   read-only database persistence, password change/re-login and old-session
   rejection using a temporary account. Remove the temporary account. For real
   admin testing, use the owner's private sign-in and restore changed lot counts.
8. Record deployed commit, migration version, timestamps, CI and live results.
   Only then label the MS6 profile feature as live.

If migration/verification fails, keep writes stopped while assessing recovery.
The name column is additive: old code can ignore it, but an older Alembic checkout
does not know revision `0004_profile_name`. Do not blindly restart old code
against that revision. Validate the recovery using the MS6 migration code or
restore the paired pre-upgrade backup and old commit. A backup restore discards
post-backup writes; do not restore after reopening writes without reconciliation.
No failed-production rollback has been exercised or claimed.

This document is a reviewed-work checklist, not an automated release result.
