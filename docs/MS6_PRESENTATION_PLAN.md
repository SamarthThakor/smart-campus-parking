# 20-minute final presentation — working plan

Suggested speaking split based on the earlier team-role summary; confirm together.
Both Samarth and Nirmal must speak. This is a plan, not a claim of a completed demo.

| Time | Speaker | Content |
|---|---|---|
| 0:00–2:00 | Samarth | Problem, student/admin personas, vision and value |
| 2:00–4:00 | Nirmal | Browser → Flask API → SQLAlchemy/SQLite; AWS HTTPS hosting |
| 4:00–6:00 | Samarth | Scope, map data sources, final profile-feedback improvement |
| 6:00–10:00 | Samarth | Live student workflow: sign-in, permit, schedule, recommendation, map, profile |
| 10:00–13:00 | Nirmal | Admin availability change, audit, student map refresh, actual DB row, restore |
| 13:00–15:00 | Nirmal | Tests, CI, migration and failure recovery; demonstrate safe validation |
| 15:00–17:00 | Both | Challenges, Agile lessons, received feedback and known limitations |
| 17:00–20:00 | Both | Audience technical questions and short closing |

## Demo preparation

- Verify the exact final deployed commit and HTTPS beforehand. Keep the final
  report and current repository open. A local fallback is not the required live demo.
- Use private approved demo accounts and fictional data; do not put credentials
  in slides. Use separate browser sessions for student/admin.
- Save starting values for any parking changes. Keep read-only database access
  limited to `parking_lot`; do not display user hashes or sessions.
- Prepare one future class using the campus time zone and a valid permit.
- Profile demo: change a fictional name, save, reload. Demonstrate password change
  only with a disposable account; it signs that user out on every device.
- Admin demo: adjust one available-space count; wait up to 15 seconds for the
  visible student map to refresh; query the parking table again; show audit; restore.
- Validation: use an end time earlier than a start time; explain why the unchanged
  schedule proves the invalid edit was rejected. Do not inject a live DB outage.
- Use screenshots of isolated failure tests to discuss timeout/offline recovery.

## Likely questions and short answers

- **Is the map live?** The counts refresh from admin reports every 15 seconds;
  the map is not connected to occupancy sensors.
- **Why SQLite?** It is simple for one small server and local tests. Multiple
  application instances would need a shared database and coordinated migrations.
- **How is a profile change protected?** The session supplies the owner, CSRF is
  required, fields are validated, and the user cannot submit a role or another ID.
- **What happens after a password change?** Its hash and session revocations commit
  together; every session for that account must sign in again.
- **What did peers find?** Answer only from received feedback about our app. Our
  LifeMap report is feedback we gave Team 5, not feedback they gave us.
- **How do you prove persistence?** Save through the UI, reload and read the actual
  database row. Tests also restart the server against the same SQLite file.
- **What remains limited?** Fictional manual counts, no verified routes or penalty
  policy, no email verification/recovery/MFA; explain the documented scope decisions.
