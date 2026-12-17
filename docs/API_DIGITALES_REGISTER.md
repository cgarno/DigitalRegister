# Digitales Register – ermittelte API-Endpunkte

Stand: 20.11.2026 (ergänzt um DevTools-Mitschnitte vom 20.11.2026)  
Basis-URL: `https://<schule>.digitalesregister.it/v2`

> Alle Beispielwerte (IDs, Namen, Texte, Zahlen) sind erfunden bzw. ersetzt. Nur die Struktur stammt aus echten Antworten.

> Diese Dokumentation enthält nur Endpunkte und Datenstrukturen, die im Browser-Netzwerkverkehr oder in der Home-Assistant-Integration ermittelt wurden. Nicht beobachtete Felder/Antworten werden nicht erfunden.

## Allgemeines

Die Webanwendung arbeitet überwiegend mit JSON und einer authentifizierten Session (Cookie). Die Home-Assistant-Integration meldet sich über `/api/auth/login` an und verwendet anschließend das Session-Cookie für weitere Requests.

---

## 1. Login

**Methode:** `POST`  
**Endpoint:** `/api/auth/login`

### Payload

```json
{
  "username": "<Benutzername>",
  "password": "<Passwort>"
}
```

### Bekannte Response-Struktur

```json
{
  "loggedIn": true
}
```

Bei Fehlern kann ein Feld `error` vorhanden sein. Zusätzlich wird bei erfolgreicher Anmeldung ein Session-Cookie gesetzt.

---

## 2. Dashboard

**Methode:** `POST`  
**Endpoint:** `/api/student/dashboard/dashboard`

### Payload der Integration

```json
{
  "viewFuture": true
}
```

### Response-Struktur

```json
[
  {
    "items": [],
    "date": "2026-09-29"
  }
]
```

Das Dashboard enthält u. a. Bewertungen und Hausaufgaben.

### Beispiel: Bewertung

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

**Wichtig:** `grade` kann `null` sein. Der eigentliche beschreibende Bewertungstext kann dann in der Notification unter `subTitle` stehen.

### Beispiel: Hausaufgabe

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

### Für Home Assistant relevante Felder bei Hausaufgaben

- `id`: stabile ID der Hausaufgabe
- `title`: normalerweise `Hausaufgabe`
- `subtitle`: Aufgabenbeschreibung
- `label`: Fach/Kürzel
- `deadline`: maschinenlesbarer Abgabetermin
- `deadlineFormatted`: formatierter Abgabetermin
- `checked`: Erledigt-/Bestätigt-Status der Dashboardkarte
- `homework`: Kennzeichen; beobachtet wurde `1`
- `gradeGroupSubmissions`: Anhänge/Abgaben

---

## 3. Ungelesene Notifications

**Methode:** `POST`  
**Endpoint:** `/api/notification/unread`

### Payload

```json
{}
```

### Beispielresponse: Bewertung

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

### Beispielresponse: Beobachtung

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

### Verknüpfung mit Dashboard

Bei einer Bewertung verweist:

```text
notification.objectId = dashboard.items[].id
```

Im beobachteten Beispiel:

```text
1001 (Notification)
  objectId = 2001
        ↓
Dashboard-Bewertung
  id = 2001
```

Dadurch können Fach/Thema aus dem Dashboard und Beschreibung aus der Notification kombiniert werden.

---

## 4. Notification als gelesen markieren

**Methode:** `POST`

### Beobachteter Payload

```json
{
  "id": 1001
}
```

### Endpoint

Der konkrete Request-URL wurde im bisher übermittelten Netzwerk-Ausschnitt **nicht mitgeliefert**. Daher wird hier bewusst kein Endpoint geraten.

### Response

HTTP `200 OK` wurde beobachtet. Der Response-Body wurde bisher nicht übermittelt.

> Sobald der konkrete Request-URL aus DevTools vorliegt, kann der Endpoint in die Integration aufgenommen und als Home-Assistant-Service bereitgestellt werden.

---

## 5. Alle Fächer eines Schülers

**Methode:** `POST`  
**Endpoint:** `/api/student/all_subjects`

### Payload

```json
{
  "studentId": "12345"
}
```

### Response-Struktur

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

Die Integration verwendet insbesondere `countObservations`, `countCompetences`, `countDescriptions` und `grades`, um zu entscheiden, für welche Fächer `subject_detail` abgefragt wird.

---

## 6. Fachdetails

**Methode:** `POST`  
**Endpoint:** `/api/student/subject_detail`

### Payload

```json
{
  "studentId": "12345",
  "subjectId": 7
}
```

### Beispielresponse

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

## 6a. Bewertungen mit Kompetenzpunkten (beobachtet 20.11.2026)

In der Fachansicht erscheinen „Punkte“ (z. B. 5 von 6 Kreisen). Das sind **Bewertungen** mit `grade: null`:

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

`subject_detail.absences[]` enthält zusätzlich `hour`, `lessonDurationMinutes`, `justified`, `note`, `date`.

## 6b. Einzelne Bewertung

**Methode:** `POST` · **Endpoint:** `/api/student/entry/getGrade` · **Payload:** `{"gradeId": 4001}`

Antwort wie `subject_detail.grades[]`, zusätzlich `cancelledDescription`, `category`, `visibleAt`,
`visibleAtFormatted`, `unublishedGrade` (sic), `readOnly`, `isClassHasNoGrades` und `competences[].number`.
`notification.objectId` (Typ `grade`) = `gradeId`.

## 7. Einzelne Beobachtung

**Methode:** `POST`  
**Endpoint:** `/api/student/entry/getObservation`

### Payload

```json
{
  "observationId": 114
}
```

### Response

Die Integration erwartet ein JSON-Objekt. Ein vollständiger Browser-Response wurde bisher nicht separat dokumentiert.

---

## 8. Kalender des Schülers

**Methode:** `POST`  
**Endpoint:** `/api/calendar/student`

### Payload

```json
{
  "startDate": "2026-09-29"
}
```

### Response

Verschachteltes JSON-Objekt. Die Integration sucht rekursiv nach Elementen mit:

```json
{
  "isLesson": 1,
  "lesson": {}
}
```

---

## 9. Fehlzeiten aus dem Dashboard

**Methode:** `POST`  
**Endpoint:** `/api/student/dashboard/absences`

### Payload

```json
{}
```

### Response (beobachtet 20.11.2026)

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

- `absences[]` = ein Eintrag pro Tag, `group[]` = einzelne Stunden.
- `justified: 2` = entschuldigt (alle Einträge 2 und `statistics.justified == counter`). Bedeutung von 1/3 offen.
- `futureAbsences` = vorgemerkte Abwesenheiten (vermutlich Ziel einer Krankmeldung, Endpoint zum Anlegen noch offen).

---

## 10. Unterricht / Lessons

**Methode:** `GET`  
**Endpoint:** `/api/lesson/student`

### Payload

Kein JSON-Payload.

### Response

JSON-Array. Ein vollständiger Browser-Response wurde bisher nicht separat dokumentiert.

---

## 11. Nachrichten

**Methode:** `POST`  
**Endpoint:** `/api/message/getMyMessages`

### Payload

```json
{}
```

### Response

JSON-Array. Die Integration verarbeitet u. a. ungelesene eingehende Nachrichten und Quill-Inhalte.

---

## 12. Nachricht als gelesen markieren

**Methode:** `POST`  
**Endpoint:** `/api/message/markAsRead`

### Payload

```json
{
  "messageId": 123
}
```

### Response (beobachtet)

```json
{"success": true, "timeReadTimeStamp": "2026-11-20 09:19:32"}
```

---

## 13. Session verlängern

**Methode:** `POST`  
**Endpoint:** `/api/auth/extendSession`

### Payload

```json
{
  "lastAction": 0
}
```

`lastAction` ist ein Integer. Response (beobachtet):

```json
{"forceLogout": false, "newExpiration": 1795164572, "serverTime": 1795162889, "noSession": false}
```

---

## 14. Einzelne Stunde

**Methode:** `POST`
**Endpoint:** `/api/lesson/get`

Liefert dasselbe Lesson-Objekt wie der Kalender (u. a. `lessonContents`, `homeworkExams`, `teachers`,
`rooms`, `isSubstitute`) plus Typlisten (`gradeTypesAllSorted`, `availableGradeGroupTypes`, …).
Die Integration nutzt dafür weiterhin den Kalender.

## 15. Profil

**Methode:** `POST`
**Endpoint:** `/api/profile/get`

Felder (Werte bewusst weggelassen): `username`, `role` (Eltern: 8), `roleName` ("Eltern"),
`name` ("Eltern-Account <n> <Nachname> <Vorname Kind>"), `email`, `twoFactor {enabled, two_factor, qr_code}`,
`picture`, `notificationsEnabled`, `notificationsSubstitutionsEnabled`, `language`, `codiceFiscale`, `isSpidCieLogin`.

Hinweis: Eltern haben offenbar **einen Login pro Kind** („Eltern-Account 1 …“). Keine Kinderliste im Profil.
Sensible Felder (`twoFactor`, `codiceFiscale`, `email`) nie speichern oder loggen.

## Kalender (Ergänzung)

Struktur: `{ "YYYY-MM-DD": { "1": { "<Stunde>": {"isLesson": 1, "lesson": {...}, "hour": n, "linkedHoursCount": 0} } } }`.
Zukünftige Stunden haben `lesson.id: null`, aber eine `ttcid`. Ein Feld für Ausfall wurde nicht beobachtet.

# Home-Assistant-Events der Integration

## Neue Bewertung

```text
digitales_register_grade
```

Wichtige Event-Felder:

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

## Neue Beobachtung

```text
digitales_register_observation
```

Wichtige Event-Felder:

```yaml
subject: MUS
type: Mitarbeit
note: Beispieltext der Beobachtung.
observation_id: 123
notification_id: 5512
```

## Neue Hausaufgabe (ab Integration 0.5.0)

```text
digitales_register_homework
```

Beispiel:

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

Zusätzlich enthält `submissions` vereinfachte Angaben zu vorhandenen Anhängen/Abgaben und `raw` den vollständigen Dashboard-Datensatz.

### Erkennung neuer Hausaufgaben

Die Integration verwendet primär `dashboard.items[].id` als stabilen Schlüssel. Beim ersten Start von Version 0.5.0 werden bereits vorhandene Hausaufgaben als Ausgangsbestand gespeichert. Erst danach neu auftauchende IDs erzeugen `digitales_register_homework`.

---

# Schüler-ID (bestätigt 11.12.2026)

`GET /v2/student/subjects` (HTML-Vorlage der Fächeransicht, angemeldet) enthält `ng-init='init(12345)'`.
Die Zahl ist die Schüler-ID für `/api/student/all_subjects` und `subject_detail`. Sie kommt sonst in keiner
JSON-Antwort vor dem Fächeraufruf vor. `userId` in `gradeGroupSubmissions` (z. B. `23456`) ist eine andere Zahl.

---

# Mehrere Kinder (Stand 0.10)

Eltern haben im Register einen eigenen Login pro Kind (`/api/profile/get` → `name`:
„Eltern-Account 1 <Nachname> <Vorname>“). Die Integration legt deshalb einen Eintrag pro Login an.
`/api/main/getConfig` und `/api/main/setChild` wurden nie beobachtet und werden seit 0.10 nicht mehr verwendet.

---

# Noch offen / sinnvoll als nächstes zu erfassen

1. Exakter URL des POST-Requests zum Markieren einer **Notification** als gelesen (`{"id": 1001}`) und Response.
2. Krankmeldung / Abwesenheit vormerken (Anlegen eines `futureAbsences`-Eintrags): URL, Payload, Response.
3. Nachricht schreiben: Empfängerliste/-suche, Absenden, ggf. Anhang-Upload.
5. Optional: Download-Endpoint für Dateien aus `gradeGroupSubmissions`.
6. Optional: Notification-Typ für neue Hausaufgaben, falls das Register zusätzlich zum Dashboard auch eine entsprechende Notification erzeugt.
