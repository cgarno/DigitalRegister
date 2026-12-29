# Digitales Register for Home Assistant

Unofficial Home Assistant integration for the [Digitales Register](https://www.digitalesregister.it),
the electronic class register used by schools in South Tyrol (Italy).
It brings timetable, homework, exams, grades, observations, absences and messages into Home Assistant
and fires events for new entries, so you can build automations and notifications.

> Not affiliated with the provider of the Digitales Register. The web API used here is not officially documented.

![Example dashboard with made-up demo data](docs/images/dashboard.png)

*The example dashboard from [`examples/dashboard_schule.yaml`](examples/dashboard_schule.yaml) (German Home Assistant, dark theme). All data in the screenshot is made up.*

## Repository contents

| Path | Contents |
| --- | --- |
| `custom_components/digitales_register/` | Home Assistant integration (HACS compatible) |
| `tests/` | Integration tests (`pytest`) |
| `examples/` | Example automations and dashboards |
| `docs/API_DIGITALES_REGISTER.md` | Reverse-engineered API notes (all sample values are made up) |
| `app/` | Flutter app "Klassenbuch" for Android and iOS, see [app/README.md](app/README.md) |
| `CHANGELOG.md` | Integration changelog |

The integration lives at the repository root because HACS expects `custom_components/` there.

Requirement: Home Assistant 2025.1 or newer (own icon in the integration list from 2026.3).

## Installation

**HACS (custom repository)**
1. HACS → ⋮ → Custom repositories → `https://github.com/cgarno/DigitalRegister`, type "Integration".
2. Install "Digitales Register" and restart Home Assistant.

**Manual:** copy the folder `custom_components/digitales_register` to `config/custom_components/` and restart.

## Setup
Settings → Devices & services → Add integration → "Digitales Register".

1. **School**, username and password. For "School" the name in front of `.digitalesregister.it` is enough,
   e.g. `meineschule`. A full address such as `https://meineschule.digitalesregister.it/v2` works too.
2. **Child's name** (suggested from the profile for parent logins). The **student ID** is detected
   automatically and pre-filled. Without it there are no grades, observations or averages.

**Several children:** the register gives parents a separate login per child. For another child, choose
"Add entry" on the integration page and enter that child's login. Each child gets its own device.

**Configure** (gear icon on the entry): name, student ID, polling interval for day and night,
less frequent polling on days without lessons (weekends, holidays), exam reminder.
**Reconfigure** (⋮ on the entry): change school, username or password.
If the password has expired, Home Assistant asks for the new one by itself.

## Entities (per child)
- **Sensors:** unread/total messages, notifications, latest message, latest grade (including points, e.g. 5/6),
  latest observation, latest entry, absences (total, unexcused, late arrivals, percentage), total grades,
  semester and year average, next homework and exam (text and date), next lesson, today's lessons,
  today's lesson contents, 5-day timetable. Numeric sensors keep long-term statistics.
- **Average per subject:** one sensor per subject, disabled by default (enable it in the entity list if needed).
- **Calendars:** timetable (5 days), homework & exams, exams only, absences.
- **Event entities:** new message, grade, observation, homework, absence, exam reminder, timetable change.
  They can be picked as triggers in the automation editor without knowing the event names.

Entity names follow the Home Assistant language (German and English translations are included).

## Events
| Event | When |
|---|---|
| `digitales_register_message` | new unread message (once per message) |
| `digitales_register_grade` | new grade (including points/competences) |
| `digitales_register_observation` | new observation, fields `rating`, `rating_numeric`, `competences` |
| `digitales_register_homework` | new homework |
| `digitales_register_exam_reminder` | exam in N days (option, default 2) |
| `digitales_register_absence` | new absence recorded (date, lessons, minutes, status) |
| `digitales_register_schedule_change` | substitution, cancellation, extra lesson, subject/room change |

Examples: `examples/automations_digitales_register.yaml`, dashboard: `examples/dashboard_schule.yaml`,
family overview across all children: `examples/familie_uebersicht.yaml`.
In the examples, `anna` stands for the child's name in the entity IDs; replace it with your own.

## Services
- `digitales_register.mark_message_read` (`config_entry_id`, `message_id`): mark a message as read.
  The old field `entry_id` still works.
- `digitales_register.refresh` (`config_entry_id` optional): fetch everything now, including all subject details.

## Polling and server load
Each poll fetches dashboard, calendar, absences, messages and notifications.
Subject details (grades, observations) are only requested again when the subject overview changes,
a new grade or observation is reported, or the data is older than 60 minutes.
At night and on days without lessons the night interval applies (default 60 minutes).
Every request has a 30-second timeout and is retried once on server errors.

## Troubleshooting
- Diagnostics: Devices & services → Digitales Register → ⋮ → "Download diagnostics". Credentials, the school
  address, person IDs, names of the child, teachers and senders, as well as remarks and other free texts
  (titles, descriptions, absence reasons) are redacted. Still, check the file before sharing it.
- After 6 failed polls in a row a notice appears under Settings → Repairs.
- Debug log:
  ```yaml
  logger:
    logs:
      custom_components.digitales_register: debug
  ```

## Development
```bash
pip install -r requirements_test.txt
ruff check custom_components tests
pytest
```
The tests use anonymised API responses (`tests/conftest.py`) and never contact the register.
On every push GitHub Actions checks the package with hassfest, the HACS validation and the tests.

## License
MIT, see [LICENSE](LICENSE).
