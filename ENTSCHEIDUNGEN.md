# Designentscheidungen

Hier steht kurz, *warum* das Dashboard so gebaut ist, wie es ist.
Neue wichtige Entscheidungen werden unten ergänzt.

## 1. Datenschutz: echte Daten nur in `private_daten/`
- Echte Kontoauszüge, eigene Regeln (`eigene_regeln.json`) und Einzelkorrekturen
  (`einzel_korrekturen.json`) liegen ausschließlich im Ordner `private_daten/`.
- Der Ordner steht in `.gitignore` und landet nie im Repository.
- Für Tests, Beispiele und Screenshots werden nur die erfundenen Demo-Daten benutzt
  (`demo_daten.py`, fester Seed).
- **Warum:** Das Projekt ist öffentlich vorzeigbar, Kontodaten sind es nicht.

## 2. Kategorisierung ohne KI, mit festen Regeln
- Die App funktioniert komplett ohne KI-Schlüssel. Die Regeln stehen lesbar in
  `kategorien_regeln.json`.
- **Warum:** nachvollziehbar, kostenlos, offline, und keine Kontodaten gehen an fremde Dienste.

## 3. Reihenfolge der Regeln
Für jede Buchung wird der Reihe nach geprüft – das Erste, was passt, gewinnt:
1. **Einzelkorrektur** für genau diese Buchung
2. **Eigene Regel** für den Empfänger
3. **Standardregeln**, Kategorien von oben nach unten
4. Geldeingang, der zu einer Ausgaben-Regel passt → „Erstattungen & Rückzahlungen“
5. sonst **„Sonstiges“**

- In den Standardregeln entscheidet die Reihenfolge der Kategorien in der Datei.
  Spezifische Kategorien stehen deshalb vor allgemeinen (z. B. „Abos & Verträge“
  mit „amazon prime“ vor „Shopping“ mit „amazon“).
- **Warum:** Eine feste Reihenfolge macht das Ergebnis vorhersagbar.

## 4. Suche am Wortanfang
- Ein Suchbegriff muss am Anfang eines Wortes stehen: „aral“ passt zu „Aral Station“,
  aber nicht zu „Paralympics“. Groß-/Kleinschreibung ist egal.
- **Warum:** Eine reine „enthält“-Suche liefert bei kurzen Begriffen zu viele Fehltreffer.

## 5. Eigene Regeln haben Vorrang
- Wer eine Kategorie im Dropdown ändert, kann sie als Regel für den Empfänger speichern.
  Diese Regel schlägt die Standardregeln.
- Gleicher Empfänger in anderer Schreibweise ersetzt die alte Regel.
- **Warum:** Die Nutzerin / der Nutzer kennt die eigenen Buchungen besser als jede Standardregel.

## 6. Einzelkorrektur oder Regel – die Nutzerin / der Nutzer entscheidet
- Nach einer Änderung im Dropdown fragt die App: nur diese Buchung oder alle Buchungen
  des Empfängers?
- Einzelkorrekturen werden über einen Schlüssel aus Datum, Empfänger, Verwendungszweck
  und Betrag wiedererkannt. (Zwei völlig identische Buchungen teilen sich die Korrektur.)
- Wird später eine Regel für dieselbe Buchung gespeichert, wird deren Einzelkorrektur
  gelöscht, damit die Regel sichtbar greift.
- **Warum:** Manche Empfänger (z. B. PayPal) stehen für ganz verschiedene Dinge –
  eine Regel wäre dort falsch.

## 7. Vorzeichen-Logik
- Die Kategorien sind in `kategorien_regeln.json` in **Einnahmen** und **Ausgaben** geteilt.
- Positive Beträge (Geldeingänge) landen nur in Einnahme-Kategorien, negative nur in
  Ausgaben-Kategorien. Das gilt auch für eigene Regeln: Eine Regel „PAYPAL → Shopping“
  wirkt nur auf PayPal-Ausgaben, nicht auf Geld, das per PayPal reinkommt.
- Neue Einnahme-Kategorie **„Erstattungen & Rückzahlungen“** (z. B. „Geld von Jonas …“,
  Rückbuchungen, Gutschriften).
- Ein Geldeingang, der zu einer Ausgaben-Regel passt (z. B. Geld von Amazon oder „Konzertkarte“),
  ist fast immer eine Rückzahlung und kommt ebenfalls dorthin.
- „Sonstiges“ ist für beide Richtungen erlaubt und heißt einfach „nicht zugeordnet“.
- Im Dropdown wird eine unpassende Wahl (z. B. „Shopping“ für einen Geldeingang) mit
  einem Hinweis abgelehnt.
- **Warum:** Sonst zählt z. B. Geld, das ein Freund für eine Konzertkarte zurückzahlt,
  als Freizeit-Ausgabe – das verfälscht alle Auswertungen.
