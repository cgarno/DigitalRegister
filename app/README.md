# Klassenbuch

Unofficial parent app for the Digitales Register (South Tyrol), for Android and iOS, built with Flutter.
"Klassenbuch" is a working title and may change before release.

## Status (version 0.2.0, in line with integration 0.9.2)

- **One login per child:** the register gives parents a separate login per child ("Eltern-Account 1", "Eltern-Account 2" …). The app manages several logins; the switcher at the top changes between children. The child's name comes from the profile (`/api/profile/get`); sensitive profile fields are neither read nor stored.
- **Student ID:** needed for grades and observations. The app tries to find it via `getConfig` (not confirmed). If that fails, enter it under Settings for the child, as in the Home Assistant integration.
- **Grades:** classic grades with weighted average (`7+`, `7-`, `7/8`) and **point ratings** (`grade: null`, points in `competences[].grade`, scale 6), shown as "5/6" with the competence. Observations per subject, subjects sorted by latest entry.
- **Absences:** count, percentage, unexcused, late arrivals (`statistics`), list of days and planned absences.
- **Homework** in the real dashboard format (task in `subtitle`, subject in `label`, due date in `deadline`), exams.
- **Timetable** for 14 days including substitutions.
- **Messages**; "Mark as read" only by pressing the button, the response (`success`) is checked.
- **Notifications (Android):** about every 30 minutes for all children; for new grades with points from `getGrade`.
- Offline storage, demo mode with two made-up children.

The API layer (`lib/api/`) mirrors `api.py`, `discovery.py` and the parsers of the Home Assistant integration, see [`docs/API_DIGITALES_REGISTER.md`](../docs/API_DIGITALES_REGISTER.md) in the repository root.

## Project structure

| Path | Contents |
| --- | --- |
| `lib/api/dr_api.dart` | HTTP client: login, session cookie, automatic re-login, all endpoints |
| `lib/api/parsers.dart` | Robust parsing of the responses (children, homework, timetable, grades, messages) |
| `lib/data/repository.dart` | Live and demo data source, offline cache |
| `lib/data/credentials.dart` | Secure storage of the credentials |
| `lib/background.dart` | Background polling and notifications |
| `lib/ui/` | Screens |
| `test/` | Tests (parsers, cookie handling, re-login, grade average) |
| `docs/` | Store checklist, draft privacy policy, app plan (German) |
| `../.github/workflows/app_build.yml` | Automatic builds: tests, Android APK + AAB, iOS compile check |

## Run locally

```
cd app
flutter pub get
flutter test
flutter run            # Android device or emulator
```

The web version (`flutter run -d chrome`) only works in demo mode: the browser blocks direct requests to the register (CORS).

## Steps to publication

The full list with costs and duration is in [STORE_CHECKLISTE.md](docs/STORE_CHECKLISTE.md), a draft privacy policy in [DATENSCHUTZ.md](docs/DATENSCHUTZ.md) (both German). Summary:

### 1. GitHub repository (done)
The code lives under `app/` in https://github.com/cgarno/DigitalRegister. GitHub Actions builds an APK on every change in `app/` (Actions → "App build" → latest run → artifact "android").

### 2. Decide on name and app ID
The app ID is permanent once the app is in a store. Suggestion: `io.github.<github-name>.klassenbuch` or your own domain reversed. Don't use `digitalesregister` in the name or ID, because the app is unofficial. The ID then has to be changed everywhere (currently `com.example.klassenbuch`).

### 3. Test with a real account
Install the APK, log in, check the child switcher and grades. If something is missing or wrong, a screenshot or a DevTools capture helps (never commit real captures to this repository).

### 4. Android: Google Play
1. Create a [Google Play Console](https://play.google.com/console) account (USD 25 once, identity verification).
2. Create an upload key (once, keep it safe, never put it in the repository):
   ```
   keytool -genkey -v -keystore upload-keystore.jks -keyalg RSA -keysize 2048 -validity 10000 -alias upload
   base64 -w0 upload-keystore.jks > keystore.txt
   ```
3. In GitHub under Settings → Secrets and variables → Actions create these secrets: `ANDROID_KEYSTORE_BASE64` (contents of keystore.txt), `ANDROID_KEYSTORE_PASSWORD`, `ANDROID_KEY_ALIAS` (`upload`), `ANDROID_KEY_PASSWORD`.
4. New personal developer accounts must run a **closed test with at least 12 testers for 14 days** before publishing. Invite testers by e-mail.
5. Store listing: texts, screenshots and privacy policy. Upload and press "Publish".

### 5. iOS: App Store
1. Join the [Apple Developer Program](https://developer.apple.com/programs/) (USD 99 per year).
2. Create the app in App Store Connect and generate an API key. The workflow can then be extended with signing and TestFlight upload. No Mac of your own is needed.
3. Test on an iPhone via TestFlight, then submit for review. The demo mode is there for the review.

## Open points

- Detect the student ID automatically (the integration already does this via `/v2/student/subjects`; not yet ported).
- Download attachments, submit excuses.
- Reliable notifications on iOS need a push server (iOS rarely lets apps run in the background).
- App icon and store graphics.
- Translations (Italian, English).
- Mark notifications as read (endpoint URL still unknown).

## Note

Unofficial project, not affiliated with the provider of the Digitales Register. The app only talks to the server of the respective school; there is no server of its own and no tracking.
