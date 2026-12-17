# Smart Campus Parking user and maintainer guide

CS690 | Team 3 | Samarth Thakor and Nirmal Naik

The app helps LIU Post students choose a parking lot based on their permit and next class. Administrators record availability. The project uses simulated parking counts and permit rules for demonstrations.

[Website](https://smartcampusparking.34-233-200-219.sslip.io/) · [GitHub source](https://github.com/SamarthThakor/smart-campus-parking)

## Sign in and get started

1. Open the website. Students and administrators use the same sign-in form. For a new student account, choose **Create a student account**, enter an email you can access and a password of at least 12 characters, and select **Send verification code**. Enter the six-digit email code in the same browser and select **Verify and create account**.
2. As a student, open **Your parking permit**, choose a permit, and select **Save permit**.
3. Open **Account > Class schedule**. Under **Add a class**, enter the class name, weekday, building, start time and end time. The dropdown has 12 LIU Post destinations, including B. Davis Schwartz Library, Humanities Hall and Pell Hall. Select **Add class**. The end time must be later than the start time. The schedule repeats weekly in Eastern time.
4. Read your recommendation for the next class. **Be parked by** subtracts the estimated walk and a five-minute arrival buffer from class start. For a 10:00 a.m. class with a two-minute walk, it suggests 9:53 a.m. Alternatives appear when other eligible lots have recent reports of open spaces. An estimate does not reserve a space.
5. Use **Edit** or **Delete** beside a class in **Weekly schedule**. Use **Refresh parking** to update the recommendation.

## Campus map and profiles

The map appears below the student's parking recommendation and is shared with administrators. Green means recently reported spaces, red means full or closed, and a plain P marks a lot whose current count is unavailable. Reports expire after 24 hours. Use the bottom-right controls to zoom or reset. When zoomed in, drag, scroll, or use the arrow keys with the map focused. Open **Campus buildings** for the directory.

Select a lot and use **Directions** to open Google Maps. The link defaults to the recommended lot or LIU Post when no lot is selected. The map lists Lot A through Lot D, then Staff Parking A and B. Parking positions are approximate.

Open **Account** in the top-right corner and choose **My profile** to edit or clear your display name. Select **Save profile** to keep the change. Your sign-in email is read-only. To change your password, enter your current password and the new password twice, then select **Send verification code**. The new password must be different and contain 12–128 characters. Enter the emailed code and select **Verify and change password**. After success, sign in again with your new password. Existing sessions for that account expire immediately. Use **Account > Dashboard** to return to your student or administrator home screen, or **Account > Sign out** to end your session.

Students can use **My profile > Your data** to download their account and class information as a JSON file. To delete an account, enter the current password, select **Send deletion code**, and then enter the emailed code and choose **Verify and delete account**. This removes the account, permit selection, and saved classes from the active database.

## Administrator workflow

1. Sign in with the administrator account. Administrator accounts are provided by the project team.
2. Find the lot card. Enter **Reported spaces** from 0 to 100 and select **open** or **closed**.
3. If you verified an unchanged count, select **Confirm this count is still accurate** before saving. Select **Save lot** and look for the confirmation. Open **Account > History** to view **Recent administrator changes** and use **Refresh** to load the latest entries.
4. For a demonstration, record the original count and status. Compare the student map using a separate browser session, then restore the original values. Setting a lot to closed makes recommendations omit it.

## Troubleshooting

| Problem | What to do |
|---|---|
| Invalid email or password | Check the account email and Caps Lock. If you forget your password, contact Team 3. The app has no self-service password reset. |
| Too many attempts | Wait for the temporary sign-in limit to clear. Avoid repeated retries and contact Team 3 if it persists. |
| Signed out suddenly | Sign in again. Sessions expire after one hour, and a password change signs the account out on all devices. |
| No recommendation | Save a permit and an upcoming class. Check that eligible lots are open and have reported spaces. |
| Map shows old counts | Keep the tab visible or select **Refresh map**. Check the report time and your connection. |
| Save timed out | Refresh and check whether the change was saved before trying again. |
| Display name did not save | Keep the name within 80 characters and remove line breaks. Reconnect if offline, then retry. |
| Password confirmation failed | Enter the current password and repeat the same new password in both fields. |
| Verification email is missing | Check the address and Spam or Junk folder. Resend after one minute and use the latest code in the same browser. Codes expire after 10 minutes. |
| A demonstration address cannot receive a code | The existing demo student can sign in. Use an account with a reachable inbox to test account creation, password changes, or deletion. |
| Website unreachable | Check your network and reopen the website. Tell Team 3 the time, action, and reference ID if shown. Keep credentials out of the report. |

## Source and maintenance

The accompanying source ZIP contains the app, migrations, tests and developer documentation. [README](../README.md) covers prerequisites, environment variables, startup and tests. [API reference](API.md) describes the browser-to-server requests. [MS6 release procedure](DEPLOYMENT_MS6.md) covers backup, database migration and verification.

**Glossary.** A permit is a category that determines which lots are eligible. Capacity is the total number of spaces recorded for a lot. A session is the browser's signed-in state. An audit entry records a parking change. SQLite stores application data in a database file on the server. An API is the set of requests the browser uses to read and change data.

## What Team 3 built and learned

We built the project in stages. The first working version connected student sign-in, permits and weekly schedules to parking recommendations. The alpha added administrator updates, history, privacy controls and cloud hosting. The beta added a campus map and automatic availability refresh. For MS6, we redesigned sign-in and added display-name and password editing in response to the professor's MS4 feedback.

Splitting the application into account, schedule and parking modules made it easier to work on one feature at a time. Tests with disposable databases let us check the complete workflow repeatedly. We learned that passing local tests and deploying to the cloud are separate steps. A fresh browser session and checks against the actual website provide stronger evidence of release readiness.

HTML, CSS, JavaScript and Flask kept the app understandable for our two-person team. SQLite simplified setup, while inspecting the database remotely and planning for multiple web servers took more effort. SQLAlchemy and Alembic helped us manage changes to stored data. In a future project, we would agree on data sources sooner, ship a small end-to-end workflow earlier, and reserve time to rehearse database backups and recoveries before the final release.

## Scope limits

The map uses real campus geometry and simulated parking counts. Verified walking routes and official penalty rules were outside the semester scope because we lacked verified route data, a penalty policy and arrival tracking. We deferred sign-in email changes until the app can verify a new address. Staff permits exist within the student workflow. A separate staff dashboard was outside the semester scope.

## Professor access and release status

Course demonstration credentials are provided privately. Keep them out of GitHub, public slides, and the source ZIP. Target availability is through December 25, 2026.

The AWS Lightsail app is live. The [December 17 map release](https://github.com/SamarthThakor/smart-campus-parking/pull/14) followed the [email verification release](https://github.com/SamarthThakor/smart-campus-parking/pull/13). The separate MS5 deliverables remain the record of that milestone.
