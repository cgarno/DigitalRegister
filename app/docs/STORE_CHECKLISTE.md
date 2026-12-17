# Checkliste: Veröffentlichen im Play Store und App Store

Stand 20.11.2026. ☐ = du, (Claude) = bereite ich vor.

## Vorher, für beide Stores

- ☑ **GitHub-Repository**: https://github.com/cgarno/DigitalRegister (App unter `app/`). GitHub Actions baut bei jeder Änderung die Android-App (APK/AAB) und prüft den iOS-Build.
- ☐ **Endgültigen Namen** festlegen. Nicht „Digitales Register“ im Namen und im Icon verwenden, weil die App inoffiziell ist. Beide Stores lehnen Apps ab, die wie die offizielle App wirken.
- ☐ **App-ID / Bundle-ID** festlegen, gilt für beide Stores und ist danach **nicht mehr änderbar**. Vorschlag: `io.github.<dein-github-name>.klassenbuch` oder eine eigene Domain rückwärts (z. B. `it.meinname.klassenbuch`). (Claude) trägt sie im Projekt ein.
- ☐ **Erlaubnis des Anbieters anfragen (empfohlen).** Apple verlangt bei Apps, die einen fremden Dienst nutzen, dass dessen Nutzungsbedingungen das erlauben, und kann einen Nachweis fordern (Richtlinie 5.2.2). Eine kurze E-Mail an den Anbieter des Digitalen Registers mit der Bitte um Zustimmung ist die beste Absicherung. (Claude) kann die E-Mail entwerfen.
- ☐ **Datenschutzerklärung veröffentlichen.** Beide Stores verlangen eine öffentlich erreichbare URL. (Claude) hat einen Entwurf geschrieben (`DATENSCHUTZ.md`), den du mit deinem Namen und deiner Kontaktadresse ergänzt. Hosten geht kostenlos über GitHub Pages.
- ☐ **Kontakt-E-Mail** für die Stores (wird öffentlich angezeigt). Eine eigene Adresse nur für die App ist sinnvoll.
- (Claude) Store-Texte (DE, IT, EN), App-Icon, Screenshots aus dem Demo-Modus.
- ☐ App mit deinen echten Zugängen auf dem Handy testen und Fehler melden.

## Google Play (Android)

| Schritt | Was | Kosten / Dauer |
| --- | --- | --- |
| ☐ 1 | Konto in der [Play Console](https://play.google.com/console) anlegen, Typ „Privatperson“, Identität bestätigen | 25 USD einmalig, 1–3 Tage Prüfung |
| ☐ 2 | Upload-Schlüssel erzeugen (Befehl im README) und als 4 Secrets in GitHub hinterlegen. Schlüssel und Passwort sicher aufbewahren | 10 Min. |
| ☐ 3 | App in der Play Console anlegen, „Play App Signing“ aktiv lassen | 10 Min. |
| ☐ 4 | Formulare: Datenschutz-URL, **Datensicherheit** (Vorschlag: keine Daten erhoben, keine Weitergabe; Zugangsdaten nur verschlüsselt auf dem Gerät), Inhaltsfreigabe (IARC-Fragebogen), Zielgruppe **18+ (Eltern)**, damit die strengeren Familien-Regeln nicht greifen, keine Werbung | 30–60 Min. |
| ☐ 5 | **App-Zugriff für die Prüfung:** angeben, dass „Demo ansehen, ohne Konto“ auf dem Startbildschirm alle Funktionen zeigt. Keine echten Schul-Zugangsdaten herausgeben | 5 Min. |
| ☐ 6 | **Geschlossener Test:** Neue private Konten müssen vor der Veröffentlichung mindestens **12 Tester 14 Tage lang** am Stück dabeihaben. Tester (Familie, Freunde, andere Eltern) per E-Mail-Liste einladen, die AAB aus GitHub Actions hochladen | 14 Tage |
| ☐ 7 | Produktionszugang beantragen (Fragen zum Test beantworten), dann veröffentlichen | Prüfung meist 1–7 Tage |

## Apple App Store (iOS)

| Schritt | Was | Kosten / Dauer |
| --- | --- | --- |
| ☐ 1 | [Apple Developer Program](https://developer.apple.com/programs/enroll/) als Einzelperson beitreten (Apple-ID mit Zwei-Faktor-Anmeldung). Dein Name erscheint als Anbieter im Store | 99 USD/Jahr, 1–2 Tage |
| ☐ 2 | In App Store Connect die **Bundle-ID** registrieren und die App anlegen | 15 Min. |
| ☐ 3 | **API-Schlüssel** in App Store Connect erzeugen (Benutzer und Zugriff → Integrationen) und die 3 Werte als GitHub-Secrets hinterlegen. (Claude) erweitert dann den Workflow um Signieren und automatischen TestFlight-Upload. Ein Mac ist nicht nötig | 15 Min. |
| ☐ 4 | Über **TestFlight** auf dem iPhone testen (bis 100 interne Tester ohne Prüfung) | laufend |
| ☐ 5 | Formulare: Datenschutz-URL, **App-Datenschutz** (Vorschlag: „Keine Daten erfasst“), Altersfreigabe, Kategorie Bildung, **EU-Händlerstatus** (für eine kostenlose private App meist „kein Händler“; als Händler werden Adresse und Telefon öffentlich) | 30 Min. |
| ☐ 6 | **Prüfungshinweise:** Demo-Modus beschreiben („Demo ansehen, ohne Konto“), Hinweis auf inoffizielle App und ggf. Zustimmung des Anbieters beilegen | 5 Min. |
| ☐ 7 | Zur Prüfung einreichen | meist 1–3 Tage, Rückfragen möglich |

Bereits erledigt im Projekt: Verschlüsselungs-Angabe für den Export (`ITSAppUsesNonExemptEncryption = false`, die App nutzt nur HTTPS), Demo-Modus, Hinweis „inoffiziell“ im Login.

## Hinweis zu Benachrichtigungen auf iOS

Auf Android prüft die App etwa alle 30 Minuten im Hintergrund. Auf iOS lässt Apple das nur selten und unvorhersehbar zu. Für zuverlässige Hinweise auf dem iPhone bräuchte es später einen kleinen Push-Server. Für die erste Version reicht es, das in der Store-Beschreibung ehrlich zu sagen.
