# Milestone 6 preparation — due December 17, 2026

## Status and feedback register

| Item | Status |
|---|---|
| MS4 professor feedback: editable profile data | Display-name and password editing implemented locally; local verification passed |
| MS5 feedback about Smart Campus Parking | Not yet received; no bugs invented |
| Team 3's review of LifeMap | Completed for MS5; not incoming feedback about this app |
| Final production release | Pending CI, reviewed migration and live verification |
| README / API / module documentation | Prepared for this candidate; verify against final code |
| Written MS6 report and presentation | Draft preparation; update after feedback and release |

The last recorded live application release is the December 2 beta. Local changes
do not update AWS. Local verification results and live results must stay distinct.

## December 10 app findings

These observations were supplied by the team while the official MS5 review was
pending. The MS6 candidate expires counts after 24 hours and leaves them out of
recommendations. The map displays the original report time on each lot button and
marks unknown availability in gray. Administrators can explicitly confirm an
unchanged count. The catalog adds Humanities Hall and Hillwood Commons with
simulated walking estimates. Recommendations explain the five-minute buffer.
Profile editing and the updated sign-in are part of the same candidate.

Run `init-catalog` during the MS6 deployment so the new destinations are added to
the existing server database. Confirm a recent count for each lot used during the
live demonstration.

## Known issues and final scope

- Availability is administrator-reported fictional test data, not sensed occupancy.
- Display name/password can be edited; email changes, recovery and MFA remain
  absent. Email-change verification is beyond this focused feedback fix.
- Walking-route navigation is excluded due to missing verified pedestrian and
  destination data. Stored estimates support the existing parking recommendation.
- Penalties are excluded because no policy or arrival/departure tracking exists.
- No separate staff account role; staff permit category is available.
- SQLite is single-host and not application-encrypted. Backups may retain deleted
  data; administrator history is retained. No penetration-test certification.
- A reverse proxy can group users under the IP throttle; test shared classroom
  access and avoid many rapid logins. Do not disable production throttling.

## Retrospective preparation

The following is grounded in the project artifacts; Samarth and Nirmal should
confirm their personal reflections and speaking assignments before submission.

What worked: shared API/database contracts connected schedule, permit and
recommendation workflows; incremental integration tests detected regression
risks; browser checks verified persistence across reload/restart; CI and evidence
made releases reviewable. Separating validation, services, profile and security
code reduced the amount of unrelated logic involved in later changes.

Friction: local success did not prove the cloud was running the new build;
deployment required explicit verification. Map accuracy/licensing, fictional
availability and missing penalty policy required scope decisions. Manual cloud
access complicated demonstrations. A profile request added late revealed that
account-maintenance needs should have been captured earlier.

Stack reflection: HTML/CSS/JavaScript and Flask kept the product understandable
for a small student team. SQLAlchemy and Alembic enabled tested, incremental
schema changes. SQLite simplified local setup and a single-host deployment but
made remote database browsing and multi-instance operation less convenient.
Historical MySQL diagrams are not evidence of a tested MySQL deployment.
Confirm original M1 technology decisions against its source before describing
every final tool as an original choice.

Lessons and next time: agree on acceptance criteria and data sources early;
include profile maintenance in the backlog; prioritize an end-to-end deployed
slice; maintain one current README; rehearse migrations/restores on copies;
budget time for peer feedback and repeat the demo from a clean browser session.
Use fewer last-minute changes and clear ownership for testing and documentation.

## Remaining work before final submission

1. Receive MS5 feedback and record each item, severity, resolution and retest.
2. Finalize local checks, publish/merge through CI, and deploy the verified release.
3. Record live verification and update the written report's release claims.
4. Confirm team retrospective and speaking roles; rehearse the 20-minute demo.
5. Replace pending text with actual evidence; produce the final PDF/slides.

Local MS6 evidence: 102 tests passed, 95.56% statement coverage, 39 browser checks. See docs/ms6-evidence/ (or ms6-evidence/ from this directory). Not deployed.
