# Milestone 5 release status

The beta was deployed on December 2, 2026 to the existing AWS Lightsail host at https://smartcampusparking.34-233-200-219.sslip.io/ . Deployed commit: `1f8d3710331d097b2c597e2038f6670e1ca4b59d`.

PR #6 passed [workflow #33](https://github.com/SamarthThakor/smart-campus-parking/actions/runs/46775811167) before merge. The merged commit passed [workflow #34](https://github.com/SamarthThakor/smart-campus-parking/actions/runs/46996995745). The release gate verified that exact commit, created a private SQLite backup, updated the existing service and passed its health check. No schema, dependency, hosting-plan or firewall changes were made. Rollback was not triggered or live-tested.

Seventeen external HTTPS checks passed; see [live evidence](ms5-evidence/live-beta-result.json). A disposable student was registered, tested and removed. No real credentials or user records are included in the evidence. Administrator saves and automatic propagation were verified by the local browser suite, not repeated with the live administrator account.

## Original backlog reconciliation

The original four-page `CS690_Milestone1.pdf` contains 15 stories. US-01 through US-12 are implemented; US-11 permit-rule management is available through the administrator API. US-14 suggested parking time and US-15 up to two alternate eligible lots are implemented. US-13 is partial: the campus map and automatically refreshed administrator-reported availability are delivered, but a recommended-lot-to-class walking route is cut from semester scope. Verified pedestrian routing and destination data are unavailable, and the original Google Routes approach required billing setup outside the authorized hosting scope. Existing walking estimates support arrival planning without claiming navigation accuracy.

Overtime penalties remain excluded because no approved timing/charge policy and no arrival/departure tracking exist. No separate staff login role is implemented. Map positions are sourced from OpenStreetMap, while lot labels, counts, capacities, permit rules and walking estimates remain demonstration data.

## Submission status

A local five-page report draft includes the features, test strategy, reliability practices, map screenshot, scope reconciliation and cloud verification. The fourth section remains pending actual peer-review findings for another team's application, assigned to Samarth Thakor. A blank worksheet is not a completed peer review. The report must be completed before submission.
