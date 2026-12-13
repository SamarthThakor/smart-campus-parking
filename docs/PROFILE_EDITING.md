# Profile editing — MS4 feedback addressed in MS6

Feedback: “You may need to add an option for users to change their profile data
in the next release.”

## User experience

Both students and administrators open **My profile** on their dashboard.
An optional display name can be saved or cleared, with a nearby status message.
The header displays the name as plain text alongside the login email. Email is
read-only; role changes are not available. The existing permit workflow remains.

Password changes require the current password, a new password of 12–128
characters, and matching confirmation in the browser. The new password must
differ from the current one. On success all of that account's sessions are
revoked and the browser returns to sign-in. A password change is not a forgotten
password reset. Failed/ambiguous requests are never automatically retried.

## Data and security

Migration `0004_profile_name` adds `user.display_name` (80 characters, empty
default), preserving existing IDs, password hashes, roles, permits and schedules.
The optional name is included in account export and removed with account deletion.
Control characters and values longer than 80 characters are rejected. Names are
rendered with `textContent`, never as markup.

All updates derive the owner from the authenticated session. Unknown fields,
including user IDs, roles and emails, are rejected. CSRF is mandatory. Password
confirmation shares the existing persistent authentication rate limit. Password
hash replacement and session revocation commit in one transaction; if revocation
fails, the hash update rolls back. A conditional hash update rejects a competing
change based on an older password. No password is returned or written to logs.

## Validation

`tests/test_profile.py` covers both roles, owner isolation, forbidden fields,
authentication/CSRF, validation, password hashing, revocation, throttling,
transaction failure, and upgrade/restart preservation. The browser runner covers
name persistence, safe rendering, mobile layout, offline recovery, administrator
editing, confirmation mismatch, wrong password, multi-session revocation and
successful reauthentication. Actual run results are recorded after verification.

## Deliberate limits

Email editing is deferred until an address-verification process exists. No
profile photo, phone number, student ID or sensitive university record is added.
No new external service, paid plan or dependency is required.
