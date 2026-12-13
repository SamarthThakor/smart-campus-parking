# Milestone 6 release

Smart Campus Parking was deployed on December 13, 2026 to the existing Lightsail instance. The deployed commit is `07cb708bc5f4cbb9ca10ec4f62a7de45bef4228a`. [Website](https://smartcampusparking.34-233-200-219.sslip.io/) and [passing CI](https://github.com/SamarthThakor/smart-campus-parking/actions/runs/49144524173).

The upgrade verified the existing beta, stopped writers, made a private SQLite backup and applied revision `0004_profile_name`. The catalog initializer added the new destinations. SQLite consistency, preserved account, class, lot and audit row counts, and HTTPS health were checked. The account was on the existing AWS Free plan at the time of deployment.

104 automated tests and 42 browser checks passed before release. Nineteen live checks verified public and student behavior, including the new catalog, display-name persistence, password change, session revocation and disposable account cleanup. The live checks used no instructor credentials. Admin workflows passed the local browser suite.

This release responds to MS4 profile feedback and the December 10 application findings. Formal MS5 feedback had not been received before deployment.
