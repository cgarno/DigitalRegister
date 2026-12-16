# App für das Digitale Register: Plan, Varianten und Aufwand

Stand: 19.11.2026

## Kurzfassung

Ja, eine eigene App ist machbar, und den Code kann Claude fast komplett schreiben. Es gibt aber schon eine aktive, quelloffene Android-App (Flutter, GPL-3.0), die Noten, Hausaufgaben, Mitteilungen und Push-Hinweise kann. Deshalb lohnt sich ein Neubau nur, wenn du etwas willst, das es dort nicht gibt: iOS, mehrere Kinder in einer Ansicht oder die Anbindung an dein Home Assistant.

**Empfehlung in zwei Stufen:**

1. **Für dich und deine Familie:** Home Assistant bleibt das Backend. Eine schlanke Web-App (PWA) oder einfach ein eigenes Dashboard in der Home-Assistant-App zeigt die Daten, Push kommt über HA. Aufwand: ein bis zwei Abende, kein Store, keine Gebühren.
2. **Wenn auch andere Eltern die App nutzen sollen:** eine Flutter-App für Android und iOS. Am schnellsten als Beitrag oder Fork der bestehenden Open-Source-App, sonst als Neubau mit deiner bewährten API-Logik. Aufwand: einige Wochen nebenbei, plus Store-Konten und Prüfungen.

## Gibt es schon Apps?

Eine offizielle App des Anbieters habe ich nicht gefunden. Es gibt zwei inoffizielle Projekte, die auf demselben Code aufbauen.

| App | Von | Plattformen | Technik, Lizenz | Stand |
| --- | --- | --- | --- | --- |
| [Digitales Register (Fork)](https://github.com/Tobias-Bucci/digitales_register) | Tobias Bucci | Android ([Play Store](https://play.google.com/store/apps/details?id=it.bucci.digitalesregister)), Windows, Linux ([Flathub](https://flathub.org/apps/io.github.tobias_bucci.digitales_register)) | Flutter, GPL-3.0 | Aktiv: Version 1.17.4, Store-Update 17.10.2026, rund 1.800 Installationen ([AppGoblin](https://appgoblin.info/apps/it.bucci.digitalesregister)) |
| [Original von Michael Debertol](https://github.com/miDeb/digitales_register) | Michael Debertol, Simon Wachtler | Ursprung des Forks ([Artikel 2021](https://www.stol.it/artikel/chronik/das-digitale-register-fuer-die-hosentasche-2-schueler-entwickeln-app)) | Flutter | Aktueller Wartungsstand nicht geprüft |

Was der Fork kann: Noten mit Schnitt und Diagrammen, Hausaufgaben, Mitteilungen, Kalender, Zeugnis, Offline-Modus, Export und Push-Hinweise auf Android (Abfrage etwa alle 15 Minuten im Hintergrund). Was fehlt oder unklar ist: eine iOS-Version, Abwesenheiten eintragen und mehrere Kinder eines Elternkontos (die Store-Seite nennt nur mehrere Konten).

Für dich heißt das: Probier die App kurz mit deinem Konto aus. Fehlt dir nur iOS oder die Kinder-Umschaltung, ist ein Beitrag zu diesem Projekt der kürzeste Weg. Wegen der GPL müsste ein Fork ebenfalls quelloffen bleiben.

## Varianten im Vergleich

Der Hauptunterschied ist, wer im Hintergrund das Register abfragt: das Handy selbst, dein Home Assistant oder ein eigener kleiner Server.

| Variante | Wer fragt ab | Push | Plattformen | Kosten | Dein Aufwand |
| --- | --- | --- | --- | --- | --- |
| A. HA-Dashboard in der Home-Assistant-App | Deine Integration | Ja, über HA, zuverlässig | Android, iOS | 0 € | 1 Abend |
| B. PWA, Daten von Home Assistant | Deine Integration | Ja, über HA oder Web-Push | Android, iOS ab 16.4 (zum Homescreen hinzufügen) | 0 € | 1 bis 2 Abende |
| C. PWA mit eigenem kleinem Server | Server (Python, nutzt api.py weiter) | Ja, Web-Push oder ntfy | Android, iOS ab 16.4 | Hosting, oft 0 € auf vorhandener Hardware | 2 bis 4 Abende |
| D. Flutter-App, spricht direkt mit dem Register | Das Handy | Android: alle 15 bis 30 Min. möglich. iOS: unzuverlässig | Android, iOS | Google 25 € einmalig, Apple 99 € pro Jahr | 2 bis 4 Wochen nebenbei |
| E. Flutter-App plus Push-Server | Server | Ja, über Firebase/APNs, zuverlässig | Android, iOS | wie D plus Hosting | 3 bis 6 Wochen nebenbei |
| F. Beitrag zum bestehenden Fork | Das Handy | Android vorhanden | Android (iOS wäre dein Beitrag) | wie D, falls iOS | je nach Feature, Tage bis Wochen |

A und B sind nur für Leute mit Zugriff auf dein Home Assistant, also für deine Familie. C bis F eignen sich auch für andere Eltern. Bei C und E liegen dann aber fremde Zugangsdaten auf deinem Server, das ist datenschutzrechtlich heikel. Für andere Eltern ist D oder F deshalb sauberer, weil jedes Handy nur das eigene Konto kennt.

## Technische Knackpunkte

**Push und Hintergrund-Abfrage.** Android erlaubt mit WorkManager eine Abfrage etwa alle 15 Minuten, Akkusparmodi können das aber verzögern. iOS entscheidet selbst, wann eine App im Hintergrund laufen darf, oft nur ein paar Mal am Tag und gar nicht, wenn die App weggewischt wurde. Wer auf iOS verlässlich Hinweise zu neuen Noten oder Mitteilungen will, braucht einen Server, der abfragt und eine echte Push-Nachricht schickt. Dein Home Assistant macht genau das heute schon.

**CORS und Session-Cookies bei einer PWA.** Ein Browser darf von einer fremden Seite aus nicht einfach `meineschule.digitalesregister.it/api/...` aufrufen, und das Session-Cookie wäre ein Drittanbieter-Cookie, das Safari und Chrome blockieren. Eine PWA kann das Register also nicht direkt ansprechen, sondern braucht einen Vermittler auf derselben Adresse wie die App: dein Home Assistant (Variante B) oder einen eigenen Server (Variante C). Eine native Flutter-App hat dieses Problem nicht. Ob das Register CORS-Header für fremde Seiten sendet, habe ich nicht geprüft, ich gehe vom üblichen Nein aus.

**Mehrere Kinder.** In deiner Integration läuft die Kinderwahl über `getConfig` und `setChild`, und beide sind noch nicht durch echte Mitschnitte bestätigt. `setChild` gilt für die ganze Sitzung, also müssen Daten pro Kind nacheinander geladen werden. In einer App wird das ein Kinder-Umschalter oder eine Gesamtansicht, die beide Kinder nacheinander abfragt. Die DevTools-Mitschnitte für morgen klären das für Integration und App gleichzeitig.

**Zugangsdaten.** In einer Flutter-App liegen Benutzername und Passwort verschlüsselt im Schlüsselbund (iOS Keychain, Android Keystore), auf Wunsch hinter Fingerabdruck oder Face ID. In einer PWA gehört das Passwort nicht in den Browser-Speicher. Es bleibt auf dem Server bzw. in Home Assistant, die PWA meldet sich dort an. Bei einem Server für andere Eltern wärst du für deren Daten verantwortlich (DSGVO), deshalb dort nur das eigene Konto oder gar keine Server-Variante.

**Inoffizielle Schnittstelle.** Die API ist nicht dokumentiert und kann sich ändern. Das trifft die Integration genauso. Eine gemeinsame, sauber getestete API-Schicht (in Python für HA, in Dart für die App) hält den Wartungsaufwand klein.

## Aufwand und Fahrplan

Jede Stufe ist für sich nutzbar, du kannst nach jeder aufhören. Die Zeiten sind deine Zeit zum Testen und Einrichten, den Code schreibt Claude.

1. **Bestehende App testen** (30 Minuten): Fork aus dem Play Store installieren und prüfen, was fehlt. Entscheidet, ob F statt D/E reicht.
2. **API klären** (läuft schon): DevTools-Mitschnitte für Kinderwahl, Abwesenheiten und Mitteilungen. Nützt Integration und App.
3. **Familien-Version, Variante A oder B** (1 bis 2 Abende): Dashboard bzw. PWA auf Basis deiner Integration, Push über HA.
4. **Flutter-Prototyp für Android** (1 bis 2 Wochen nebenbei): Login, Kinder-Umschalter, Noten, Hausaufgaben, Mitteilungen, Kalender. Die APK baut GitHub Actions automatisch, du installierst sie direkt aufs Handy.
5. **iOS** (1 bis 2 Wochen): Build über einen macOS-Runner in GitHub Actions oder Codemagic, ein eigener Mac ist nicht zwingend. Test über TestFlight.
6. **Veröffentlichen** (2 bis 4 Wochen Wartezeit): Neue private Google-Play-Konten müssen vorher einen geschlossenen Test mit 12 Testern über 14 Tage machen. Apple prüft jede Version, bei inoffiziellen Clients für Schuldienste kann es Rückfragen geben.
7. **Optional Push-Server** (Variante E, 1 bis 2 Wochen): nur wenn verlässliche Push-Nachrichten auf iOS für andere Nutzer nötig sind.

## Was Claude macht, was du machst

| Aufgabe | Claude | Du |
| --- | --- | --- |
| Code | Kompletter App-Code (Flutter oder PWA), API-Schicht aus api.py nach Dart portieren, Server-Code, HA-Dashboard | Ideen und Wunschliste |
| Tests | Automatische Tests mit Beispieldaten, Web-Version hier im Browser laufen lassen und Screenshots machen | Mit deinem echten Konto auf dem Handy testen, Fehler melden |
| Echte API-Daten | Mitschnitte auswerten und Code anpassen | DevTools-Mitschnitte liefern, Zugangsdaten bleiben bei dir |
| Repository und Builds | Projektstruktur, GitHub Actions für APK, AAB und iOS-Build, Versionierung, Changelog | GitHub-Repository anlegen und mit Claude verbinden |
| Signieren | Anleitung, Build-Konfiguration, die Schlüssel als Secrets erwartet | Android-Signaturschlüssel und Apple-Zertifikate erstellen und als Secrets hinterlegen |
| Store | Store-Texte (DE/IT/EN), Datenschutzerklärung als Entwurf, Icons, Screenshot-Vorlagen | Google- (25 €) und Apple-Konto (99 €/Jahr), Tester einladen, Veröffentlichen klicken |
| Open-Source-Beitrag | Änderungen für den bestehenden Fork vorbereiten, Pull Request formulieren | Kontakt zum Maintainer, PR einreichen |
| Hosting (nur C/E) | Docker-Setup oder HA-Add-on | Rechner oder Server bereitstellen |

Was ich hier nicht kann: mich mit deinem Schulkonto anmelden, eine App auf dein Handy installieren, Konten für dich anlegen oder bezahlen. Schreibende Aktionen auf dem Schulkonto (Entschuldigungen, Mitteilungen) teste ich nur nach deinem ausdrücklichen OK.

**Nächster Schritt:** Sag mir, welche Stufe du willst. Für eine Flutter-App brauche ich ein leeres GitHub-Repository, das du anlegst und mit Claude verbindest.
