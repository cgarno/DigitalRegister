# Changelog – Digitales Register

## 1.0.0 (16.12.2026)
- Erste Veröffentlichung auf GitHub (https://github.com/cgarno/DigitalRegister), installierbar über HACS
  als benutzerdefiniertes Repository.
- Einrichtungsdialog: Das Feld „Schule“ ist nicht mehr vorausgefüllt.
- Beispiele und API-Doku verwenden nur noch erfundene Beispielwerte.

## 0.10.1 (11.12.2026)
- **Schüler-ID automatisch:** Nach dem Login wird die Schüler-ID aus der Fächerseite des Registers gelesen
  (`/v2/student/subjects`, `ng-init='init(12345)'`) und im Einrichtungsdialog vorausgefüllt.
- Bestehende Einträge ohne Schüler-ID ergänzen sie beim nächsten Start selbst. Danach erscheinen
  Bewertungen, Beobachtungen und Durchschnitte ohne weiteres Zutun.

## 0.10.0 (07.12.2026)

**Bitte vor dem Update lesen:** Home Assistant 2025.1 oder neuer ist nötig. Bestehende Einträge werden
automatisch übernommen, Entitäts-IDs, Verlauf und Automationen bleiben erhalten.

### Einrichtung
- Bei „Schule“ reicht jetzt der Kurzname, z. B. `meineschule`. Adressen mit oder ohne `/v2`, mit `http`,
  `#student/...` oder `/login` am Ende werden automatisch richtig gestellt.
- Neuer, kürzerer Ablauf: Login → Name des Kindes (aus dem Elternprofil vorgeschlagen) und optionale Schüler-ID.
  Die Schüler-ID wird auf Ziffern geprüft.
- Neu: **Neu konfigurieren** (⋮ am Eintrag) ändert Schule, Benutzername oder Passwort, ohne neu einzurichten.
- Passwortfelder werden verdeckt angezeigt.

### Mehrere Kinder
- Ein Eintrag pro Eltern-Login. Das passt dazu, wie das Register Elternkonten führt (ein Login pro Kind).
  Ein weiteres Kind wird mit „Eintrag hinzufügen“ angelegt.
- Entfernt: Kindwechsel über `/api/main/setChild`, Kindersuche über `/api/main/getConfig` (beide nie bestätigt),
  die Optionen „Vor jedem Abruf auf dieses Kind wechseln“ und „Nachrichten-Events für dieses Konto auslösen“
  sowie die gemeinsame Sperre pro Konto. Jeder Eintrag meldet seine eigenen Mitteilungen.
- Ein Login kann nicht mehr doppelt eingerichtet werden.
- Neu: `examples/familie_uebersicht.yaml` mit Sensoren über alle Kinder (ungelesene Mitteilungen,
  Prüfungen der nächsten 7 Tage, nächste Prüfung, unentschuldigte Absenzen).

### Einstellungen
- Einstellungen liegen jetzt in den Optionen des Eintrags statt bei den Zugangsdaten. Nach dem Speichern
  wird der Eintrag automatisch umbenannt und neu geladen.
- Neue Option „An Tagen ohne Unterricht seltener abrufen“ (Standard an): Wochenende und Ferien werden am
  Stundenplan erkannt, dann gilt das Nachtintervall.

### Weniger Abrufe, robuster
- Fachdetails werden nur noch neu geholt, wenn sich die Fachübersicht ändert, eine neue Bewertung oder
  Beobachtung gemeldet wird oder die Daten älter als 60 Minuten sind. Das spart pro Abruf meist alle
  `subject_detail`-Anfragen.
- Jede Anfrage hat ein Zeitlimit von 30 Sekunden. Bei Serverfehlern (5xx), Zeitüberschreitung oder
  abgebrochener Verbindung wird einmal nach 3 Sekunden wiederholt.

### Sensoren, Kalender, Ereignisse
- Zahlen-Sensoren haben eine Zustandsklasse und damit Langzeitstatistik. Semester- und Jahresdurchschnitt
  sind jetzt echte Zahlen (vorher Text wie `8,00`).
- Neu: „Nächste Hausaufgabe am“ und „Nächste Prüfung am“ als Datum. Die bisherigen Text-Sensoren bleiben.
- Neu: Durchschnitt pro Fach als eigener Sensor, standardmäßig deaktiviert.
- Entitätsnamen kommen aus den Übersetzungen (Deutsch/Englisch).
- Neue Kalender „Prüfungen“ (ohne Hausaufgaben) und „Abwesenheiten“.
- Neu: Ereignis-Entitäten für Mitteilung, Bewertung, Beobachtung, Hausaufgabe, Abwesenheit,
  Prüfungserinnerung und Stundenplanänderung. Die bisherigen Events bleiben unverändert.

### Dienste und Diagnose
- `mark_message_read`: Auswahl des Kindes über `config_entry_id` (Liste im UI). `entry_id` geht weiterhin.
- Neuer Dienst `digitales_register.refresh`.
- Dienste werden einmal beim Start registriert und verschwinden nicht mehr beim Entladen eines Eintrags.
- Diagnose schwärzt jetzt auch Namen von Kind, Lehrpersonen und Absendern, Bemerkungen, Begründungen und Betreffs.

### HACS und Code
- Symbol im Ordner `brand/` (wird ab Home Assistant 2026.3 angezeigt).
- GitHub Actions: hassfest, HACS-Validierung, Ruff und Tests bei jedem Push.
- `coordinator.py` aufgeteilt in `parsers.py` (reine Auswertung), `event_tracker.py` (Ereignisse) und
  `coordinator.py` (Abrufe). Neue Dateien `services.py` und `event.py`.
- 40 automatische Tests mit anonymisierten API-Antworten.

## 0.9.2 (20.11.2026)
- Bestätigt per `getGrade`: Punkte stehen in `competences[].grade` (z. B. `"5.00"`), Auswertung passt.
- Neu: Fehlt eine gemeldete Bewertung noch in den Fachdetails, wird sie direkt über
  `/api/student/entry/getGrade` (`{"gradeId": …}`) geholt, damit die Punkte sofort im Event stehen.

## 0.9.1 (20.11.2026)
- Einrichtung: Wird keine Kinderliste gefunden, schlägt die manuelle Eingabe den Namen des
  Kindes aus dem Elternprofil vor (`/api/profile/get`, Feld `name` = „Eltern-Account 1 …“).
  Aus dem Profil werden nur `roleName`, `role`, `name` und `language` gelesen. 2FA-Geheimnis,
  Steuernummer und E-Mail werden weder gespeichert noch geloggt.

## 0.9.0 (20.11.2026) – angepasst an echte API-Antworten
- **Punkte-Bewertungen:** Die Punkte aus der Ansicht im Register (z. B. 5 von 6) sind keine
  Beobachtungen, sondern Bewertungen mit `grade: null` und Kompetenzen
  (`grades[].competences[].grade = "5.00"`). Sie werden jetzt ausgewertet:
  - Events `digitales_register_grade`: `value` = `5/6`, neue Felder `points`, `points_text`,
    `max_points`, `competences[]` mit `name`, `points`, `points_text`, `note`.
  - Sensor „Letzte Bewertung“: Zustand z. B. `Weitsprung: 5/6`, Attribute `titel`,
    `punkte`, `punkte_text`, `kompetenzen`.
  - Neuer Sensor „Letzter Eintrag“: neuester Eintrag aus Bewertungen und Beobachtungen, wie die
    Fachansicht im Register.
  - Skala 6 Punkte (aus dem Screenshot abgeleitet, Konstante `COMPETENCE_MAX_POINTS`).
- **Abwesenheiten** nach echter Antwort von `/api/student/dashboard/absences`:
  - „Abwesenheiten“ = `statistics.counter`, „Unentschuldigte Absenzen“ = `statistics.notJustified`,
    „Verspätungen“ = `statistics.delayed`, neu „Abwesenheit Prozent“ = `statistics.percentage`.
  - Attribute mit Tagesliste (Datum, Status, Stunden, Minuten, Bemerkung) und vorgemerkten Abwesenheiten.
  - Neues Event `digitales_register_absence` bei neu eingetragenen Abwesenheiten.
  - `justified: 2` = entschuldigt (bestätigt). 1/3 noch unbestätigt.
- `mark_message_read` prüft die Antwort (`success`) des Registers.
- Kalender: Struktur bestätigt, keine Änderung nötig.
- Beispiele ergänzt (Bewertung mit Punkten, Abwesenheit), Dashboard-Ergänzung mit neuen Sensoren.

## 0.8.0 (19.11.2026)
- **Neu anmelden:** Schlägt der Login fehl (z. B. neues Passwort), startet Home Assistant den
  Dialog „Neu anmelden“. Das Passwort wird für alle Kinder desselben Kontos aktualisiert.
- **Reparaturhinweis:** Nach 6 fehlgeschlagenen Abrufen in Folge erscheint unter
  Einstellungen → Reparaturen ein Hinweis. Er verschwindet von selbst, sobald es wieder klappt.
- **Diagnose-Download** mit Rohdaten der API, Benutzername und Passwort geschwärzt.
- **Abrufintervall einstellbar:** tagsüber (Standard 10 min) und nachts (Standard 60 min, 22–6 Uhr).
- **Event `digitales_register_schedule_change`:** Vertretung, Ausfall, zusätzliche Stunde,
  Fach- oder Raumwechsel im Stundenplan der nächsten 5 Tage. Felder: `change`, `date`, `hour`,
  `start`, `end`, `subject`, `subject_before`, `teachers`, `teachers_before`, `before`, `after`.
  Nach einem Neustart dient der erste Abruf als Vergleichsbasis.
- **Event `digitales_register_exam_reminder`:** einmal pro Prüfung, N Tage vorher (Option,
  Standard 2, `-1` = aus). Felder: `subject`, `title`, `description`, `date`, `days_until`, …
- Optionen erweitert (Abrufintervalle, Nachtzeit, Prüfungserinnerung).
- **HACS-fähig:** `hacs.json`, `README.md`, Manifest nach HA-Vorgaben sortiert.
  (Platzhalter für den GitHub-Nutzer, seit 0.10.1 durch `cgarno` ersetzt.)
- Beispiele: `examples/automations_digitales_register.yaml` (6 Automationen) und
  `examples/dashboard_schule_ergaenzung.yaml`.

## 0.7.1 (19.11.2026)
- Fachdetails (`subject_detail`) werden parallel abgerufen, höchstens 4 gleichzeitig.
  Bei mehreren Kindern passiert das innerhalb des Kontosperre, also immer für das gerade
  aktive Kind.
- `api.py`: Login ist gegen parallele Anfragen abgesichert (kein mehrfaches Neu-Anmelden,
  wenn die Sitzung abläuft). Neue Methoden `async_get_config` und `async_set_child`.
- HTTP-Sitzung pro Eintrag ohne gemeinsamen Cookie-Speicher, weil `api.py` das
  Session-Cookie selbst verwaltet. So mischen sich Logins mehrerer Kinder/Konten nicht.
- Geprüft: `markAsRead` sendet `{"messageId": <Zahl>}`. Seit 0.6.0 kommt die ID als Zahl an.

## 0.7.0 (19.11.2026)

### Schüler-ID automatisch und mehrere Kinder
- Einrichtung fragt nur noch URL, Benutzername und Passwort. Danach werden die Kinder des
  Kontos über `/api/main/getConfig` gesucht und zur Auswahl angezeigt (Mehrfachauswahl).
- Jedes ausgewählte Kind wird ein eigener Integrationseintrag mit eigenem Gerät und eigenen
  Sensoren. Ein weiteres Kind lässt sich auch später über „Integration hinzufügen“ ergänzen.
- Wird kein Kind gefunden, kommt wie bisher die manuelle Eingabe (Name + optionale Schüler-ID).
- Sind mehrere Kinder desselben Kontos eingerichtet, wird vor jedem Abruf per
  `/api/main/setChild` auf das richtige Kind gewechselt. Abrufe desselben Kontos laufen
  nacheinander, damit sich die Kinder nicht in die Quere kommen.
- Jeder Eintrag hat jetzt eine eigene HTTP-Sitzung (eigenes Login-Cookie).
- Nachrichten gehören zum Elternkonto: nur ein Eintrag pro Konto löst
  `digitales_register_message` aus (Option „Nachrichten-Events“).
- Benachrichtigungen zu Bewertungen/Beobachtungen werden bei mehreren Kindern nur von dem
  Eintrag gemeldet, zu dessen Kind sie gehören.
- Neuer Optionsdialog („Konfigurieren“): Name, Schüler-ID, Nachrichten-Events, Kindwechsel.
- Bestehende Einträge werden automatisch migriert (Version 3), nichts muss neu eingerichtet werden.

**Hinweis:** Die Endpunkte `getConfig`/`setChild` sind noch nicht per DevTools bestätigt.
Die Antwort von `getConfig` wird im Debug-Log ausgegeben (`custom_components.digitales_register: debug`).

## 0.6.0 (19.11.2026)

### Beobachtungen und Bewertungen mit Zahlen
- Beobachtungs-Events, die aus einer Benachrichtigung entstehen, rufen jetzt zusätzlich
  `getObservation` ab und führen die Daten mit `subject_detail` zusammen. Bisher kamen
  nur Titel und `subTitle` der Benachrichtigung an, die Zahl ging verloren.
- Neue Event-Felder bei `digitales_register_observation`: `rating` (z. B. `8`, `7/10`, `+`),
  `rating_numeric` (Zahl oder `null`), `rating_field` (aus welchem API-Feld die Bewertung
  kam), `competences` (Liste mit `name`/`rating`/`note`) und `raw` mit allen drei Quellen
  (`notification`, `subject_detail`, `observation`).
- Bewertungs-Events aus Benachrichtigungen übernehmen die echte Note aus `subject_detail`,
  wenn das Dashboard `grade: null` meldet. Neue Felder `rating_numeric`, `competences`.
- Sensor „Letzte Beobachtung“: Zustand ist jetzt z. B. `Mitarbeit: 8`, wenn eine Bewertung
  vorhanden ist. Neue Attribute `bewertung`, `bewertung_numerisch`, `bewertung_feld`,
  `kompetenzen`, `rohdaten`.
- Sensor „Letzte Bewertung“: neue Attribute `note`, `note_numerisch`, `art`, `gewicht`, `kompetenzen`.
- Behoben: Eine Beobachtung/Bewertung, die per Benachrichtigung gemeldet wurde, wurde beim
  nächsten Abruf über `subject_detail` ein zweites Mal als Event gefeuert.

### Doppelte Nachrichten
- `digitales_register_message` wird pro Nachrichten-ID nur noch **einmal** gefeuert
  (gespeichert im HA-Store, übersteht Neustarts). Vorher kam das Event bei jedem Abruf
  erneut, solange die Nachricht ungelesen war.
- Beim ersten Start von 0.6.0 werden aktuell ungelesene Nachrichten als bereits gesendet
  übernommen (sie wurden von 0.5.x schon weitergeleitet).
- `mark_message_read`: `message_id` wird in eine Zahl umgewandelt (Templates liefern `"123"`),
  Fehler werden als klare Meldung ausgegeben, die Nachricht wird lokal als gelesen gemerkt.
  Der sofortige Neuabruf nach dem Markieren entfällt, er hat bei verzögerter Verarbeitung
  im Register das Event ein zweites Mal ausgelöst.

### Automation
- Siehe `automation_nachricht_digitales_register.yaml`: nur noch der Event-Trigger,
  `mode: queued`.
