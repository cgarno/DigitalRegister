# Changelog – Digitales Register

## 1.0.1 (2026-12-29)
- **Diagnostics redact more:** the raw API data in the diagnostics download now also hides
  person IDs (`studentId`, `student`, `userId`, `fromUserId`, `toUserId`, `teacherId`),
  `created` ("Von … eingetragen"), free texts in `title`, `subTitle`, `subtitle`, `description`
  and `cancelledDescription`, the absence fields `reason_signature` and `selfdecl_input`,
  and the school address (`base_url`). Thanks to the HACS review.

## 1.0.0 (2026-12-16)
- First release on GitHub (https://github.com/cgarno/DigitalRegister), installable through HACS
  as a custom repository.
- Setup dialog: the "School" field is no longer pre-filled.
- Examples and API notes only use made-up sample values.

## 0.10.1 (2026-12-11)
- **Automatic student ID:** after login the student ID is read from the register's subjects page
  (`/v2/student/subjects`, `ng-init='init(12345)'`) and pre-filled in the setup dialog.
- Existing entries without a student ID add it on their own at the next start. Grades, observations
  and averages then appear without any further action.

## 0.10.0 (2026-12-07)

**Please read before updating:** Home Assistant 2025.1 or newer is required. Existing entries are
migrated automatically; entity IDs, history and automations are kept.

### Setup
- For "School" the short name is now enough, e.g. `meineschule`. Addresses with or without `/v2`, with `http`,
  `#student/...` or `/login` at the end are corrected automatically.
- New, shorter flow: login → child's name (suggested from the parent profile) and optional student ID.
  The student ID is checked for digits.
- New: **Reconfigure** (⋮ on the entry) changes school, username or password without setting up again.
- Password fields are masked.

### Several children
- One entry per parent login. This matches how the register handles parent accounts (one login per child).
  Another child is added with "Add entry".
- Removed: switching child via `/api/main/setChild`, child discovery via `/api/main/getConfig` (both never confirmed),
  the options "Switch to this child before every poll" and "Fire message events for this account",
  and the shared lock per account. Every entry reports its own messages.
- A login can no longer be set up twice.
- New: `examples/familie_uebersicht.yaml` with sensors across all children (unread messages,
  exams in the next 7 days, next exam, unexcused absences).

### Settings
- Settings are now stored in the entry's options instead of with the credentials. After saving,
  the entry is renamed and reloaded automatically.
- New option "Poll less often on days without lessons" (default on): weekends and holidays are detected
  from the timetable, then the night interval applies.

### Fewer requests, more robust
- Subject details are only fetched again when the subject overview changes, a new grade or
  observation is reported, or the data is older than 60 minutes. This usually saves all
  `subject_detail` requests per poll.
- Every request has a 30-second timeout. On server errors (5xx), timeouts or dropped connections
  the request is retried once after 3 seconds.

### Sensors, calendars, events
- Numeric sensors have a state class and therefore long-term statistics. Semester and year averages
  are now real numbers (previously text such as `8,00`).
- New: "Next homework on" and "Next exam on" as dates. The existing text sensors stay.
- New: average per subject as its own sensor, disabled by default.
- Entity names come from the translations (German/English).
- New calendars "Exams" (without homework) and "Absences".
- New: event entities for message, grade, observation, homework, absence, exam reminder and
  timetable change. The existing events are unchanged.

### Services and diagnostics
- `mark_message_read`: the child is selected via `config_entry_id` (list in the UI). `entry_id` still works.
- New service `digitales_register.refresh`.
- Services are registered once at startup and no longer disappear when an entry is unloaded.
- Diagnostics now also redact names of child, teachers and senders, remarks, reasons and subjects.

### HACS and code
- Icon in the `brand/` folder (shown from Home Assistant 2026.3).
- GitHub Actions: hassfest, HACS validation, Ruff and tests on every push.
- `coordinator.py` split into `parsers.py` (pure parsing), `event_tracker.py` (events) and
  `coordinator.py` (polling). New files `services.py` and `event.py`.
- 40 automated tests with anonymised API responses.

## 0.9.2 (2026-11-20)
- Confirmed via `getGrade`: points are in `competences[].grade` (e.g. `"5.00"`), parsing is correct.
- New: if a reported grade is not yet in the subject details, it is fetched directly via
  `/api/student/entry/getGrade` (`{"gradeId": …}`) so the points are in the event right away.

## 0.9.1 (2026-11-20)
- Setup: if no list of children is found, the manual input suggests the child's name from the
  parent profile (`/api/profile/get`, field `name` = "Eltern-Account 1 …").
  Only `roleName`, `role`, `name` and `language` are read from the profile. The 2FA secret,
  tax code and e-mail are neither stored nor logged.

## 0.9.0 (2026-11-20) – adapted to real API responses
- **Point ratings:** the points shown in the register (e.g. 5 of 6) are not observations
  but grades with `grade: null` and competences (`grades[].competences[].grade = "5.00"`).
  They are now parsed:
  - Events `digitales_register_grade`: `value` = `5/6`, new fields `points`, `points_text`,
    `max_points`, `competences[]` with `name`, `points`, `points_text`, `note`.
  - Sensor "Latest grade": state e.g. `Weitsprung: 5/6`, attributes `titel`,
    `punkte`, `punkte_text`, `kompetenzen`.
  - New sensor "Latest entry": newest entry across grades and observations, like the
    subject view in the register.
  - Scale of 6 points (derived from a screenshot, constant `COMPETENCE_MAX_POINTS`).
- **Absences** based on the real response of `/api/student/dashboard/absences`:
  - "Absences" = `statistics.counter`, "Unexcused absences" = `statistics.notJustified`,
    "Late arrivals" = `statistics.delayed`, new "Absence percentage" = `statistics.percentage`.
  - Attributes with a list of days (date, status, lessons, minutes, remark) and planned absences.
  - New event `digitales_register_absence` for newly recorded absences.
  - `justified: 2` = excused (confirmed). 1/3 not yet confirmed.
- `mark_message_read` checks the register's response (`success`).
- Calendar: structure confirmed, no change needed.
- Examples added (grade with points, absence), dashboard addition with new sensors.

## 0.8.0 (2026-11-19)
- **Re-authentication:** if login fails (e.g. new password), Home Assistant starts the
  "Re-authenticate" dialog. The password is updated for all children of the same account.
- **Repair notice:** after 6 failed polls in a row a notice appears under
  Settings → Repairs. It disappears by itself once polling works again.
- **Diagnostics download** with raw API data, username and password redacted.
- **Configurable polling interval:** daytime (default 10 min) and night (default 60 min, 22–6 h).
- **Event `digitales_register_schedule_change`:** substitution, cancellation, extra lesson,
  subject or room change in the timetable of the next 5 days. Fields: `change`, `date`, `hour`,
  `start`, `end`, `subject`, `subject_before`, `teachers`, `teachers_before`, `before`, `after`.
  After a restart the first poll serves as the baseline.
- **Event `digitales_register_exam_reminder`:** once per exam, N days before (option,
  default 2, `-1` = off). Fields: `subject`, `title`, `description`, `date`, `days_until`, …
- Options extended (polling intervals, night time, exam reminder).
- **HACS ready:** `hacs.json`, `README.md`, manifest sorted according to HA rules.
  (Placeholder for the GitHub user, replaced by `cgarno` in 1.0.0.)
- Examples: `examples/automations_digitales_register.yaml` (6 automations) and
  `examples/dashboard_schule_ergaenzung.yaml`.

## 0.7.1 (2026-11-19)
- Subject details (`subject_detail`) are fetched in parallel, at most 4 at a time.
  With several children this happens inside the account lock, i.e. always for the
  currently active child.
- `api.py`: login is protected against parallel requests (no repeated re-login when
  the session expires). New methods `async_get_config` and `async_set_child`.
- One HTTP session per entry without a shared cookie jar, because `api.py` manages the
  session cookie itself. This keeps logins of several children/accounts apart.
- Checked: `markAsRead` sends `{"messageId": <number>}`. Since 0.6.0 the ID arrives as a number.

## 0.7.0 (2026-11-19)

### Automatic student ID and several children
- Setup only asks for URL, username and password. The account's children are then
  looked up via `/api/main/getConfig` and offered for selection (multiple choice).
- Every selected child becomes its own integration entry with its own device and its own
  sensors. Another child can also be added later via "Add integration".
- If no child is found, the manual input follows as before (name + optional student ID).
- If several children of the same account are set up, the integration switches to the right
  child via `/api/main/setChild` before every poll. Polls of the same account run one after
  another so the children don't get in each other's way.
- Every entry now has its own HTTP session (own login cookie).
- Messages belong to the parent account: only one entry per account fires
  `digitales_register_message` (option "Message events").
- Notifications about grades/observations are reported, with several children, only by the
  entry whose child they belong to.
- New options dialog ("Configure"): name, student ID, message events, child switching.
- Existing entries are migrated automatically (version 3), nothing has to be set up again.

**Note:** the endpoints `getConfig`/`setChild` are not yet confirmed via DevTools.
The `getConfig` response is written to the debug log (`custom_components.digitales_register: debug`).

## 0.6.0 (2026-11-19)

### Observations and grades with numbers
- Observation events created from a notification now also call `getObservation` and merge
  the data with `subject_detail`. Previously only the notification's title and `subTitle`
  arrived and the number was lost.
- New event fields for `digitales_register_observation`: `rating` (e.g. `8`, `7/10`, `+`),
  `rating_numeric` (number or `null`), `rating_field` (which API field the rating came from),
  `competences` (list with `name`/`rating`/`note`) and `raw` with all three sources
  (`notification`, `subject_detail`, `observation`).
- Grade events from notifications take the real grade from `subject_detail` when the
  dashboard reports `grade: null`. New fields `rating_numeric`, `competences`.
- Sensor "Latest observation": state is now e.g. `Mitarbeit: 8` when a rating exists.
  New attributes `bewertung`, `bewertung_numerisch`, `bewertung_feld`, `kompetenzen`, `rohdaten`.
- Sensor "Latest grade": new attributes `note`, `note_numerisch`, `art`, `gewicht`, `kompetenzen`.
- Fixed: an observation/grade reported via notification was fired as an event a second time
  on the next poll via `subject_detail`.

### Duplicate messages
- `digitales_register_message` is now fired only **once** per message ID
  (stored in the HA store, survives restarts). Previously the event came again on every poll
  as long as the message was unread.
- On the first start of 0.6.0, currently unread messages are taken over as already sent
  (0.5.x had forwarded them already).
- `mark_message_read`: `message_id` is converted to a number (templates deliver `"123"`),
  errors are reported as a clear message, and the message is remembered locally as read.
  The immediate re-poll after marking was removed; with delayed processing in the register
  it fired the event a second time.

### Automation
- See the first automation in `examples/automations_digitales_register.yaml`: only the event trigger,
  `mode: queued`.
