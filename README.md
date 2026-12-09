# School Results System — by Innovista Prime

**Live app:** https://school-results-system-drab.vercel.app

Results processing for Tanzanian secondary schools (works like the SARPS Excel workbook):
students, marks, grades, best-7 points, NECTA divisions, positions, subject GPA and ranking,
general results, summaries, best/poor students, best & last 10, subject best/last 10,
combination analysis, Kiswahili report cards, attendance lists (ISAL) and parent SMS.

- **Accounts and online saving** (same design as the Subject Teacher System): sign in with email and password; your results are saved on the device at once and in your private online account whenever there is internet, so the same data appears on your phone and computer.
- Works **offline**; changes are sent online automatically when the internet returns.
- **Online history:** one copy a day (the newest 30), plus copies before imports/restores and when two devices changed the data. Any copy can be restored.
- The same email and password work for the Subject Teacher System and Laboratory Ledgers (shared `lab-ledgers` Supabase project).
- Import students and marks from Excel/CSV, including an existing SARPS workbook (REGISTRATION sheet).

## Files
| File | What it is |
|---|---|
| `index.html` | The whole app |
| `manifest.webmanifest` | App name, colours and icons (for installing) |
| `sw.js` | Offline support |
| `lib/xlsx.full.min.js` | Excel reading/writing (SheetJS 0.18.5) |
| `icons/` | App icons |
| `vercel.json` | Makes updates reach users quickly |

## Put it on GitHub and Vercel
1. On GitHub, create a new repository (for example `school-results`).
2. Click **Add file → Upload files**, drag in **everything in this folder** (keep the `icons` and `lib` folders), then **Commit changes**.
3. On Vercel: **Add New → Project → Import** the repository → Framework preset **Other** → **Deploy**.
4. Your app is live at `https://<project-name>.vercel.app`. Every new commit on GitHub updates it automatically.

When you change any file later, also change `VERSION` in `sw.js` (for example `results-v1.0.1`) so phones pick up the new version.

## Install on a phone
Open the Vercel link in Chrome → menu (⋮) → **Install app** / **Add to Home screen**.

## Make an Android APK
1. Go to **https://www.pwabuilder.com**, paste your Vercel link and click **Start**.
2. Choose **Android → Generate package**, fill in the app name (*School Results*) and package id (for example `com.innovistaprime.results`).
3. Download the zip — it contains the `.apk` (to install directly) and the `.aab` (for Google Play).

## Online saving (Supabase)
Project `lab-ledgers` (`fdfezzqqzdqoxbkweffo`), tables used only by this app:

```sql
srs_data(user_id uuid pk -> auth.users, data jsonb, rev int, device text, updated_at timestamptz)
  -- RLS: each account reads/writes only its own row
  -- trigger: rev must be old rev + 1 (an older copy can never overwrite newer data)
srs_snapshots(id, user_id -> auth.users, data jsonb, note text, created_at)
  -- RLS: own rows only; trigger keeps the newest 30 per account
```

**One-time setting:** Supabase → project `lab-ledgers` → Authentication → URL Configuration → Redirect URLs → add `https://school-results-system-drab.vercel.app/**`, so password-reset and confirmation emails open this app.

A free Supabase project pauses after about a week without use. If the app keeps saying "Not saved online", open supabase.com and click **Restore** on the project; nothing is lost.

## Roles: owner, school admins, teachers
| Role | Who | Can do |
|---|---|---|
| **System owner** | rlyebu05@gmail.com | See every teacher's results; correct them when needed (a copy goes into the teacher's Online history first and the teacher sees a note); add schools, school codes and admins |
| **School admin** | set by the owner (Admin page) | View, print and download the results of teachers who joined their school — cannot change anything |
| **Teacher** | everyone else | Own results only. Joins a school with its code (Import, backup & restore → School); can leave at any time |

The rules are enforced by the database (`srs_owners`, `srs_admins`, `srs_members`, `srs_schools` and row-level security), not by the app. An owner edit is also refused if the teacher saved a newer version first.

## Status at the top
**Saved online** · **Saving…** · **Offline — saved on device** · **Not saved online** · **Sign in again** (tap it). Your work is always kept on the device first.

## Tests

- `python3 tests/roles_test.py` — owner, admin and teacher: school codes, view-only admin with printing and downloads, owner edits with history copy and note, conflicts, leaving a school.
- `python3 tests/cloud_test.py` — sign-up, two devices, offline edits, conflicting edits, online history, sign-out (Playwright, stand-in server with the same rules as the database).

## Version history
- **2.1.0** — Roles: system owner, school admins (view, print, download) and school codes for teachers.
- **2.0.0** — Accounts and online saving with sync between devices, online history, security headers.
- **1.0.0** — First standalone version (data on the device only).

## Innovista Shule (one sign-in for all school apps)

School Results also opens at **https://innovista-shule.vercel.app/results/**, where it shares one sign-in with the other Innovista Prime school apps. There it reads the Hub's session (`sb-fdfezzqqzdqoxbkweffo-auth-token`), writes every token refresh back to it (refresh tokens work only once), and signing out signs out of every app on the Hub. On the app's own address nothing changes.

Test: `python3 tests/hub_test.py` (7 checks in a real browser, the app served at `/results/` and at its own address).

### One staff list (December 2026)

Schools and staff are now one list shared by every Innovista Shule app (`schools` and `members`). A **Results admin** is `members.results_admin = true`; only the system owner can set it (database guard). Teachers join a school with its code (the same code as Lab Ledgers and Mapokezi) and **wait for the school admin to approve them** before its Results admins can see their results. The database functions (`srs_my_access`, `srs_join_school`, `srs_list_teachers`, …) keep their names and answers; `srs_leave_school` is new. The old tables `srs_schools`, `srs_admins` and `srs_members` are retired and read-only; copies are kept in the `backup_20261209` schema.
