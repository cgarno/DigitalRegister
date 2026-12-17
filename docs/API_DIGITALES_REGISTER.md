# Digitales Register – reverse-engineered API endpoints

Status: 2026-11-20 (extended with DevTools captures from 2026-11-20)  
Basis-URL: `https://<schule>.digitalesregister.it/v2`

> All sample values (IDs, names, texts, numbers) are made up or replaced. Only the structure comes from real responses. Text values are German because the register answers in German.

> This document only contains endpoints and data structures observed in browser network traffic or used by the Home Assistant integration. Fields or responses that were not observed are not invented.

## General

The web application mostly works with JSON and an authenticated session (cookie). The Home Assistant integration logs in via `/api/auth/login` and then uses the session cookie for further requests.

---

## 1. Login

**Method:** `POST`  
**Endpoint:** `/api/auth/login`

### Payload

```json
{
  "username": "<username>",
  "password": "<password>"
}
```

### Known response structure

```json
{
  "loggedIn": true
}
```

On errors a field `error` may be present. On successful login a session cookie is set as well.

---

## 2. Dashboard

**Method:** `POST`  
**Endpoint:** `/api/student/dashboard/dashboard`

### Payload used by the integration

```json
{
  "viewFuture": true
}
```

### Response structure

```json
[
  {
    "items": [],
    "date": "2026-09-29"
  }
]
```

The dashboard contains grades and homework, among other things.

### Example: grade

```json
{
  "id": 2001,
  "type": "grade",
  "title": "Bewertung",
  "subtitle": "Thema der Bewertung",
  "grade": null,
  "label": "ITA",
  "checkable": false,
  "checked": true,
  "deleteable": false,
  "warning": true,
  "category": 214,
  "online": 0,
  "submission": null,
  "gradeGroupSubmissions": null
}
```

**Important:** `grade` can be `null`. The actual descriptive text of the grade may then be in the notification under `subTitle`.

### Example: homework

```json
{
  "id": 127,
  "category": 127,
  "type": "gradeGroup",
  "title": "Hausaufgabe",
  "subtitle": "Seite 12 lesen und Übung 3 lösen",
  "label": "GU",
  "warning": false,
  "0": true,
  "checkable": true,
  "checked": false,
  "online": 0,
  "submission": null,
  "deadline": "2026-10-01 08:45:00",
  "deadlineFormatted": "Donnerstag, 01.10.2026, 08:45",
  "deadlineStart": null,
  "deadlineStartFormatted": null,
  "submissionAllowed": 0,
  "submissionResigned": false,
  "submissionIsNowInOvertime": false,
  "homework": 1,
  "done": null,
  "gradeGroupSubmissions": [
    {
      "id": 3,
      "userId": 23456,
      "gradeGroupId": 127,
      "timestamp": "2026-09-23 13:02:40",
      "title": "Arbeitsblatt",
      "type": "file",
      "link": null,
      "file": "f_23456_<zufallsname>.jpeg",
      "originalName": "foto.jpeg",
      "text": null,
      "deleted": 0,
      "sortorder": 0,
      "typeName": "JPEG",
      "isDownloadable": true
    }
  ]
}
```

### Homework fields relevant for Home Assistant

- `id`: stable ID of the homework
- `title`: usually `Hausaufgabe`
- `subtitle`: task description
- `label`: subject/abbreviation
- `deadline`: machine-readable due date
- `deadlineFormatted`: formatted due date
- `checked`: done/confirmed state of the dashboard card
- `homework`: flag; `1` was observed
- `gradeGroupSubmissions`: attachments/submissions

---

## 3. Unread notifications

**Method:** `POST`  
**Endpoint:** `/api/notification/unread`

### Payload

```json
{}
```

### Sample response: grade

```json
{
  "id": 1001,
  "fromUserId": 34567,
  "toUserId": 12346,
  "timeSent": "2026-09-29 15:10:24",
  "timeRead": null,
  "mailSent": null,
  "mailLock": null,
  "type": "grade",
  "action": "created",
  "objectId": 2001,
  "deleted": 0,
  "comment": null,
  "timeScheduled": "2026-09-29 15:10:24",
  "forceOpen": false,
  "hasScheduleLink": false,
  "isFuture": false,
  "timeScheduledFormatted": "Dienstag, 29.09.2026 15:10",
  "title": "Neue Bewertung · ITA · Thema der Bewertung",
  "subTitle": "Beschreibung der Bewertung",
  "unpublished": false,
  "colorType": "v2-notification-grade"
}
```

### Sample response: observation

```json
{
  "id": 1002,
  "fromUserId": 23456,
  "toUserId": 12346,
  "timeSent": "2026-09-24 14:22:15",
  "timeRead": null,
  "type": "observation",
  "action": "created",
  "objectId": 2002,
  "deleted": 0,
  "timeScheduled": "2026-09-24 14:22:15",
  "forceOpen": false,
  "hasScheduleLink": false,
  "isFuture": false,
  "title": "Neue Beobachtung · MUS · Mitarbeit",
  "subTitle": "Beispieltext der Beobachtung.",
  "colorType": "v2-notification-observation"
}
```

### Link to the dashboard

For a grade:

```text
notification.objectId = dashboard.items[].id
```

In the observed example:

```text
1001 (Notification)
  objectId = 2001
        ↓
Dashboard grade
  id = 2001
```

This allows combining subject/topic from the dashboard with the description from the notification.

---

## 4. Mark a notification as read

**Method:** `POST`

### Observed payload

```json
{
  "id": 1001
}
```

### Endpoint

The request URL was **not included** in the network capture so far, so no endpoint is guessed here.

### Response

HTTP `200 OK` was observed. The response body has not been captured yet.

> Once the request URL is known from DevTools, the endpoint can be added to the integration and exposed as a Home Assistant service.

---

## 5. All subjects of a student

**Method:** `POST`  
**Endpoint:** `/api/student/all_subjects`

### Payload

```json
{
  "studentId": "12345"
}
```

### Response structure

```json
{
  "subjects": [
    {
      "subject": {
        "id": 2,
        "name": "ITA"
      },
      "absences": 0,
      "grades": [],
      "averageSemester": 0,
      "averageYear": 0,
      "subjectId": 2,
      "student": {
        "id": "12345",
        "firstName": "<Vorname>",
        "lastName": "<Nachname>"
      },
      "countCompetences": 1,
      "countDescriptions": 1,
      "countObservations": 0,
      "unpublishedGrades": null,
      "development": 0
    }
  ],
  "averageSemester": "",
  "averageYear": "",
  "negativeSubjectsSemester": "",
  "negativeSubjectsYear": "",
  "showGrades": 2,
  "unpublishedGrades": null
}
```

The integration mainly uses `countObservations`, `countCompetences`, `countDescriptions` and `grades` to decide for which subjects `subject_detail` is requested.

---

## 6. Subject details

**Method:** `POST`  
**Endpoint:** `/api/student/subject_detail`

### Payload

```json
{
  "studentId": "12345",
  "subjectId": 7
}
```

### Sample response

```json
{
  "grades": [],
  "absences": [],
  "observations": [
    {
      "id": 114,
      "note": "",
      "date": "2026-09-14",
      "typeId": 9,
      "typeName": "Sehr gute Mitarbeit",
      "cancelled": 0,
      "created": "Von <Lehrkraft> am 14.09.2026 eingetragen",
      "subjectId": 7,
      "classId": 100,
      "studentId": 12345,
      "hidden": 0,
      "teacherId": 4567
    }
  ],
  "averageSemester": 0,
  "averageYear": 0,
  "showGrades": 2,
  "showGradesStudentView": 2,
  "isClassHasNoGrades": true,
  "countCompetences": 0,
  "countDescriptions": 0,
  "countObservations": 1
}
```

---

## 6a. Grades with competence points (observed 2026-11-20)

The subject view shows "points" (e.g. 5 of 6 circles). These are **grades** with `grade: null`:

```json
{
  "id": 4001, "grade": null, "weight": 100, "typeId": 7, "typeName": "anderes",
  "name": "Beispielbewertung", "description": "", "date": "2026-11-11", "cancelled": 0,
  "created": "Von … am 11.11.2026 eingetragen", "subjectId": 6, "createdTimeStamp": "2026-11-11 16:03:42",
  "competences": [
    {"typeId": 300, "typeName": "Sportmotorische Grundqualifikationen: Bewegungsabläufe",
     "description": "Der Schüler/Die Schülerin kann natürliche Bewegungsabläufe ausführen.", "grade": "5.00"}
  ]
}
```

`subject_detail.absences[]` also contains `hour`, `lessonDurationMinutes`, `justified`, `note`, `date`.

## 6b. Single grade

**Method:** `POST` · **Endpoint:** `/api/student/entry/getGrade` · **Payload:** `{"gradeId": 4001}`

Response like `subject_detail.grades[]`, plus `cancelledDescription`, `category`, `visibleAt`,
`visibleAtFormatted`, `unublishedGrade` (sic), `readOnly`, `isClassHasNoGrades` and `competences[].number`.
`notification.objectId` (type `grade`) = `gradeId`.

## 7. Single observation

**Method:** `POST`  
**Endpoint:** `/api/student/entry/getObservation`

### Payload

```json
{
  "observationId": 114
}
```

### Response

The integration expects a JSON object. A complete browser response has not been documented separately yet.

---

## 8. Student calendar

**Method:** `POST`  
**Endpoint:** `/api/calendar/student`

### Payload

```json
{
  "startDate": "2026-09-29"
}
```

### Response

Nested JSON object. The integration searches recursively for elements with:

```json
{
  "isLesson": 1,
  "lesson": {}
}
```

---

## 9. Absences from the dashboard

**Method:** `POST`  
**Endpoint:** `/api/student/dashboard/absences`

### Payload

```json
{}
```

### Response (observed 2026-11-20)

```json
{
  "absences": [
    {
      "date": "2026-10-01",
      "group": [{"id": 5001, "minutes": 55, "minutes_begin": 0, "minutes_end": 0, "wholeLessonAbsence": 1}],
      "justified": 2,
      "note": "",
      "reason": null, "reason_signature": null, "reason_timestamp": null, "reason_user": null,
      "selfdecl_id": null, "selfdecl_input": null
    }
  ],
  "canEdit": true,
  "futureAbsences": [],
  "isAbsencesSelfDeclarationActive": false,
  "isAbsencesSelfDeclarationMandatory": true,
  "selfDeclarationsActiveList": [{"id": 1, "title": "Familiäre Gründe"}],
  "selfDeclarationsList": [{"id": 1, "title": "Familiäre Gründe"}],
  "statistics": {"counter": 2, "counterForSchool": 0, "percentage": "0.8", "justified": 2, "notJustified": 0, "delayed": 0}
}
```

- `absences[]` = one entry per day, `group[]` = individual lessons.
- `justified: 2` = excused (all entries 2 and `statistics.justified == counter`). Meaning of 1/3 unknown.
- `futureAbsences` = planned absences (probably the target of a sick note; endpoint for creating one still unknown).

---

## 10. Lessons

**Method:** `GET`  
**Endpoint:** `/api/lesson/student`

### Payload

No JSON payload.

### Response

JSON array. A complete browser response has not been documented separately yet.

---

## 11. Messages

**Method:** `POST`  
**Endpoint:** `/api/message/getMyMessages`

### Payload

```json
{}
```

### Response

JSON array. The integration processes unread incoming messages and Quill content, among other things.

---

## 12. Mark a message as read

**Method:** `POST`  
**Endpoint:** `/api/message/markAsRead`

### Payload

```json
{
  "messageId": 123
}
```

### Response (observed)

```json
{"success": true, "timeReadTimeStamp": "2026-11-20 09:19:32"}
```

---

## 13. Extend session

**Method:** `POST`  
**Endpoint:** `/api/auth/extendSession`

### Payload

```json
{
  "lastAction": 0
}
```

`lastAction` is an integer. Response (observed):

```json
{"forceLogout": false, "newExpiration": 1795164572, "serverTime": 1795162889, "noSession": false}
```

---

## 14. Single lesson

**Method:** `POST`
**Endpoint:** `/api/lesson/get`

Returns the same lesson object as the calendar (including `lessonContents`, `homeworkExams`, `teachers`,
`rooms`, `isSubstitute`) plus type lists (`gradeTypesAllSorted`, `availableGradeGroupTypes`, …).
The integration still uses the calendar for this.

## 15. Profile

**Method:** `POST`
**Endpoint:** `/api/profile/get`

Fields (values deliberately omitted): `username`, `role` (parents: 8), `roleName` ("Eltern"),
`name` ("Eltern-Account <n> <last name> <child's first name>"), `email`, `twoFactor {enabled, two_factor, qr_code}`,
`picture`, `notificationsEnabled`, `notificationsSubstitutionsEnabled`, `language`, `codiceFiscale`, `isSpidCieLogin`.

Note: parents apparently have **one login per child** ("Eltern-Account 1 …"). No list of children in the profile.
Never store or log sensitive fields (`twoFactor`, `codiceFiscale`, `email`).

## Calendar (addendum)

Structure: `{ "YYYY-MM-DD": { "1": { "<Stunde>": {"isLesson": 1, "lesson": {...}, "hour": n, "linkedHoursCount": 0} } } }`.
Future lessons have `lesson.id: null` but a `ttcid`. No field for cancellations was observed.

# Home Assistant events of the integration

## New grade

```text
digitales_register_grade
```

Important event fields:

```yaml
subject: ITA
type: Bewertung
topic: Thema der Bewertung
value: Beschreibung der Bewertung
actual_value: null
note: Beschreibung der Bewertung
description: Beschreibung der Bewertung
grade_id: 2001
notification_id: 1001
```

## New observation

```text
digitales_register_observation
```

Important event fields:

```yaml
subject: MUS
type: Mitarbeit
note: Beispieltext der Beobachtung.
observation_id: 123
notification_id: 5512
```

## New homework (from integration 0.5.0)

```text
digitales_register_homework
```

Example:

```yaml
homework_id: 127
category: 127
subject: GU
title: Hausaufgabe
description: Seite 12 lesen und Übung 3 lösen
date: "2026-10-01"
deadline: "2026-10-01 08:45:00"
deadline_formatted: Donnerstag, 01.10.2026, 08:45
checked: false
done: null
submission_allowed: 0
```

In addition, `submissions` contains simplified details of existing attachments/submissions and `raw` the complete dashboard record.

### Detecting new homework

The integration primarily uses `dashboard.items[].id` as a stable key. On the first start of version 0.5.0 existing homework is stored as the baseline. Only IDs that appear after that fire `digitales_register_homework`.

---

# Student ID (confirmed 2026-12-11)

`GET /v2/student/subjects` (HTML template of the subjects view, logged in) contains `ng-init='init(12345)'`.
The number is the student ID for `/api/student/all_subjects` and `subject_detail`. It appears in no other
JSON response before the subjects call. `userId` in `gradeGroupSubmissions` (e.g. `23456`) is a different number.

---

# Several children (as of 0.10)

Parents have a separate login per child in the register (`/api/profile/get` → `name`:
"Eltern-Account 1 <last name> <first name>"). The integration therefore creates one entry per login.
`/api/main/getConfig` and `/api/main/setChild` were never observed and are no longer used since 0.10.

---

# Still open / worth capturing next

1. Exact URL of the POST request that marks a **notification** as read (`{"id": 1001}`) and its response.
2. Sick note / planned absence (creating a `futureAbsences` entry): URL, payload, response.
3. Writing a message: recipient list/search, sending, possibly attachment upload.
4. Optional: download endpoint for files from `gradeGroupSubmissions`.
5. Optional: notification type for new homework, in case the register also creates a notification in addition to the dashboard entry.
