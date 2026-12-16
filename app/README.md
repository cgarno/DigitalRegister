# Klassenbuch

Inoffizielle Eltern-App für das Digitale Register (Südtirol), für Android und iOS, gebaut mit Flutter.
„Klassenbuch“ ist ein Arbeitstitel und kann vor der Veröffentlichung geändert werden.

## Stand (Version 0.2.0, abgeglichen mit Integration 0.9.2)

- **Ein Zugang pro Kind:** Eltern bekommen vom Register pro Kind einen eigenen Login („Eltern-Account 1“, „Eltern-Account 2“ …). Die App verwaltet mehrere Zugänge, der Umschalter oben wechselt zwischen den Kindern. Der Name des Kindes kommt aus dem Profil (`/api/profile/get`), sensible Profilfelder werden nicht gelesen oder gespeichert.
- **Schüler-ID:** wird für Noten und Beobachtungen gebraucht. Die App versucht sie über `getConfig` zu finden (nicht bestätigt). Klappt das nicht, trägt man sie unter Einstellungen beim Kind ein, wie in der HA-Integration.
- **Bewertungen:** klassische Noten mit gewichtetem Schnitt (`7+`, `7-`, `7/8`) und **Punkte-Bewertungen** (`grade: null`, Punkte in `competences[].grade`, Skala 6), angezeigt als „5/6“ mit Kompetenz. Beobachtungen pro Fach, Fächer nach letztem Eintrag sortiert.
- **Abwesenheiten:** Anzahl, Prozent, nicht entschuldigt, Verspätungen (`statistics`), Tagesliste und vorgemerkte Abwesenheiten.
- **Hausaufgaben** im echten Dashboard-Format (Aufgabe in `subtitle`, Fach in `label`, Termin in `deadline`), Prüfungen.
- **Stundenplan** für 14 Tage mit Vertretungen.
- **Mitteilungen**; „Als gelesen markieren“ nur per Knopfdruck, die Antwort (`success`) wird geprüft.
- **Benachrichtigungen (Android):** etwa alle 30 Minuten für alle Kinder, bei neuen Bewertungen mit Punkten aus `getGrade`.
- Offline-Speicher, Demo-Modus mit zwei erfundenen Kindern.

Die API-Schicht (`lib/api/`) entspricht `api.py`, `discovery.py` und den Parsern der Home-Assistant-Integration, siehe [`docs/API_DIGITALES_REGISTER.md`](../docs/API_DIGITALES_REGISTER.md) im Hauptverzeichnis des Repositorys.

## Projektstruktur

| Pfad | Inhalt |
| --- | --- |
| `lib/api/dr_api.dart` | HTTP-Client: Login, Session-Cookie, automatische Neuanmeldung, alle Endpunkte |
| `lib/api/parsers.dart` | Robuste Auswertung der Antworten (Kinder, Hausaufgaben, Stundenplan, Noten, Mitteilungen) |
| `lib/data/repository.dart` | Live- und Demo-Datenquelle, Offline-Cache |
| `lib/data/credentials.dart` | Sichere Ablage der Zugangsdaten |
| `lib/background.dart` | Hintergrund-Abfrage und Benachrichtigungen |
| `lib/ui/` | Bildschirme |
| `test/` | Tests (Parser, Cookie-Handling, Neuanmeldung, Notenschnitt) |
| `docs/` | Store-Checkliste, Entwurf der Datenschutzerklärung, App-Plan |
| `../.github/workflows/app_build.yml` | Automatische Builds: Tests, Android APK + AAB, iOS-Kompiliertest |

## Lokal starten

```
cd app
flutter pub get
flutter test
flutter run            # Android-Gerät oder Emulator
```

Die Web-Version (`flutter run -d chrome`) funktioniert nur im Demo-Modus: Der Browser blockiert direkte Anfragen an das Register (CORS).

## Deine Schritte bis zur Veröffentlichung

Die vollständige Liste mit Kosten und Dauer steht in [STORE_CHECKLISTE.md](docs/STORE_CHECKLISTE.md), ein Entwurf der Datenschutzerklärung in [DATENSCHUTZ.md](docs/DATENSCHUTZ.md). Kurzfassung:

### 1. GitHub-Repository (erledigt)
Der Code liegt unter `app/` im Repository https://github.com/cgarno/DigitalRegister. GitHub Actions baut bei jeder Änderung an `app/` eine APK (Actions → „App build“ → letzter Lauf → Artefakt „android“).

### 2. Name und App-ID festlegen
Die App-ID ist dauerhaft, sobald die App im Store ist. Vorschlag: `io.github.<dein-github-name>.klassenbuch` oder eine eigene Domain rückwärts. Nicht `digitalesregister` im Namen oder in der ID verwenden, weil die App inoffiziell ist. Claude ändert die ID dann überall.

### 3. Mit deinem Konto testen
APK installieren, anmelden, Kinder-Umschalter und Noten prüfen. Wenn etwas fehlt oder falsch ist: Screenshot oder DevTools-Mitschnitt an Claude.

### 4. Android: Google Play
1. [Google Play Console](https://play.google.com/console) Konto anlegen (25 USD einmalig, Identitätsprüfung).
2. Upload-Schlüssel erzeugen (einmalig, gut aufbewahren, nie ins Repository):
   ```
   keytool -genkey -v -keystore upload-keystore.jks -keyalg RSA -keysize 2048 -validity 10000 -alias upload
   base64 -w0 upload-keystore.jks > keystore.txt
   ```
3. In GitHub unter Settings → Secrets and variables → Actions diese Secrets anlegen: `ANDROID_KEYSTORE_BASE64` (Inhalt von keystore.txt), `ANDROID_KEYSTORE_PASSWORD`, `ANDROID_KEY_ALIAS` (`upload`), `ANDROID_KEY_PASSWORD`.
4. Neue private Entwicklerkonten müssen vor der Veröffentlichung einen **geschlossenen Test mit mindestens 12 Testern über 14 Tage** machen. Tester per E-Mail einladen.
5. Store-Eintrag: Texte, Screenshots und Datenschutzerklärung bereitet Claude vor. Hochladen und „Veröffentlichen“ klickst du.

### 5. iOS: App Store
1. [Apple Developer Program](https://developer.apple.com/programs/) beitreten (99 USD pro Jahr).
2. In App Store Connect die App anlegen und einen API-Schlüssel erzeugen. Claude erweitert dann den Workflow um Signieren und TestFlight-Upload. Ein eigener Mac ist dafür nicht nötig.
3. Über TestFlight auf dem iPhone testen, dann zur Prüfung einreichen. Für die Prüfung gibt es den Demo-Modus.

## Offene Punkte

- Schüler-ID automatisch ermitteln (Endpoint noch unbekannt).
- Anhänge herunterladen, Abwesenheiten anzeigen, Entschuldigungen schicken.
- Zuverlässige Benachrichtigungen auf iOS brauchen einen Push-Server (iOS erlaubt Apps im Hintergrund nur selten zu laufen).
- App-Icon und Store-Grafiken.
- Mehrsprachigkeit (Italienisch, Englisch).
- Benachrichtigungen als gelesen markieren (Endpoint-URL noch offen).

## Hinweis

Inoffizielles Projekt, nicht mit dem Anbieter des Digitalen Registers verbunden. Die App spricht nur mit dem Server der jeweiligen Schule, es gibt keinen eigenen Server und kein Tracking.
