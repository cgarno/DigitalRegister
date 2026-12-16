# Digitales Register für Home Assistant

Inoffizielle Integration für das [Digitale Register](https://www.digitalesregister.it) (Südtirol).
Holt Stundenplan, Hausaufgaben, Prüfungen, Bewertungen, Beobachtungen, Abwesenheiten und Mitteilungen
in Home Assistant und meldet Neues als Ereignis für Automationen.

> Nicht mit dem Anbieter des Digitalen Registers verbunden. Die genutzte Web-API ist nicht offiziell dokumentiert.

## Inhalt dieses Repositorys

| Pfad | Inhalt |
| --- | --- |
| `custom_components/digitales_register/` | Home-Assistant-Integration (HACS-kompatibel) |
| `tests/` | Tests der Integration (`pytest`) |
| `examples/` | Beispiel-Automationen und Dashboards |
| `docs/API_DIGITALES_REGISTER.md` | Ermittelte API des Digitalen Registers (Beispielwerte erfunden) |
| `app/` | Flutter-App „Klassenbuch“ für Android und iOS, siehe [app/README.md](app/README.md) |
| `CHANGELOG.md` | Änderungen der Integration |

Die Integration liegt im Hauptverzeichnis, weil HACS `custom_components/` dort erwartet.

Voraussetzung: Home Assistant 2025.1 oder neuer (eigenes Symbol in der Integrationsliste ab 2026.3).

## Installation

**HACS (benutzerdefiniertes Repository)**
1. HACS → ⋮ → Benutzerdefinierte Repositories → `https://github.com/cgarno/DigitalRegister`, Typ „Integration“.
2. „Digitales Register“ installieren und Home Assistant neu starten.

**Manuell:** Ordner `custom_components/digitales_register` nach `config/custom_components/` kopieren und neu starten.

## Einrichtung
Einstellungen → Geräte & Dienste → Integration hinzufügen → „Digitales Register“.

1. **Schule**, Benutzername und Passwort. Bei „Schule“ reicht der Name vor `.digitalesregister.it`,
   z. B. `meineschule`. Eine komplette Adresse wie `https://meineschule.digitalesregister.it/v2` geht auch.
2. **Name des Kindes** (wird bei Eltern-Logins aus dem Profil vorgeschlagen). Die **Schüler-ID** wird automatisch
   ermittelt und vorausgefüllt. Ohne sie gibt es keine Bewertungen, Beobachtungen und Durchschnitte.

**Mehrere Kinder:** Im Register hat jedes Kind einen eigenen Eltern-Login. Für ein weiteres Kind auf der
Integrationsseite „Eintrag hinzufügen“ wählen und dessen Login eingeben. Jedes Kind bekommt ein eigenes Gerät.

**Konfigurieren** (Zahnrad am Eintrag): Name, Schüler-ID, Abrufintervall tagsüber und nachts,
seltener Abruf an Tagen ohne Unterricht (Wochenende, Ferien), Prüfungserinnerung.
**Neu konfigurieren** (⋮ am Eintrag): Schule, Benutzername oder Passwort ändern.
Bei einem abgelaufenen Passwort fragt Home Assistant von selbst nach dem neuen.

## Entitäten (pro Kind)
- **Sensoren:** Nachrichten ungelesen/gesamt, Benachrichtigungen, letzte Mitteilung, letzte Bewertung (inkl. Punkte, z. B. 5/6),
  letzte Beobachtung, letzter Eintrag, Abwesenheiten (gesamt, unentschuldigt, Verspätungen, Prozent), Bewertungen gesamt,
  Semester- und Jahresdurchschnitt, nächste Hausaufgabe und Prüfung (Text und Datum), nächster Unterricht, Unterricht heute,
  Unterrichtsinhalte heute, Stundenplan 5 Tage. Zahlenwerte mit Langzeitstatistik.
- **Durchschnitt pro Fach:** ein Sensor je Fach, standardmäßig deaktiviert (bei Bedarf in der Entitätsliste aktivieren).
- **Kalender:** Stundenplan (5 Tage), Aufgaben & Prüfungen, nur Prüfungen, Abwesenheiten.
- **Ereignis-Entitäten:** Neue Mitteilung, Bewertung, Beobachtung, Hausaufgabe, Abwesenheit, Prüfungserinnerung,
  Stundenplanänderung. Im Automations-Editor als Auslöser wählbar, ohne Event-Namen zu kennen.

## Events
| Event | Wann |
|---|---|
| `digitales_register_message` | neue ungelesene Mitteilung (einmal pro Nachricht) |
| `digitales_register_grade` | neue Bewertung (inkl. Punkte/Kompetenzen) |
| `digitales_register_observation` | neue Beobachtung, Felder `rating`, `rating_numeric`, `competences` |
| `digitales_register_homework` | neue Hausaufgabe |
| `digitales_register_exam_reminder` | Prüfung in N Tagen (Option, Standard 2) |
| `digitales_register_absence` | neue Abwesenheit eingetragen (Datum, Stunden, Minuten, Status) |
| `digitales_register_schedule_change` | Vertretung, Ausfall, zusätzliche Stunde, Fach-/Raumwechsel |

Beispiele: `examples/automations_digitales_register.yaml`, Dashboard: `examples/dashboard_schule.yaml`,
Familien-Übersicht über alle Kinder: `examples/familie_uebersicht.yaml`.

## Dienste
- `digitales_register.mark_message_read` (`config_entry_id`, `message_id`): Mitteilung als gelesen markieren.
  Das alte Feld `entry_id` funktioniert weiterhin.
- `digitales_register.refresh` (`config_entry_id` optional): sofort alles abrufen, inklusive aller Fachdetails.

## Abrufe und Serverlast
Pro Abruf werden Dashboard, Kalender, Abwesenheiten, Mitteilungen und Benachrichtigungen geholt.
Die Details der Fächer (Bewertungen, Beobachtungen) werden nur neu abgefragt, wenn sich die Fachübersicht
ändert, eine neue Bewertung/Beobachtung gemeldet wird oder die Daten älter als 60 Minuten sind.
Nachts und an Tagen ohne Unterricht gilt das Nachtintervall (Standard 60 Minuten).
Jede Anfrage hat ein Zeitlimit von 30 Sekunden und wird bei Serverfehlern einmal wiederholt.

## Fehlersuche
- Diagnose: Geräte & Dienste → Digitales Register → ⋮ → „Diagnose herunterladen“. Zugangsdaten, Namen von Kind,
  Lehrpersonen und Absendern sowie Bemerkungen sind geschwärzt. Vor dem Teilen trotzdem kurz durchsehen.
- Nach 6 fehlgeschlagenen Abrufen in Folge erscheint ein Hinweis unter Einstellungen → Reparaturen.
- Debug-Log:
  ```yaml
  logger:
    logs:
      custom_components.digitales_register: debug
  ```

## Entwicklung
```bash
pip install -r requirements_test.txt
ruff check custom_components tests
pytest
```
Die Tests laufen mit anonymisierten API-Antworten (`tests/conftest.py`), ohne Zugriff auf das Register.
Bei jedem Push prüft GitHub Actions das Paket mit hassfest, der HACS-Validierung und den Tests.
