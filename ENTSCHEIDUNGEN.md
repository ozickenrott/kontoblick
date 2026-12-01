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

## 8. Dashboard: Rechnen und Zeichnen getrennt
- `kennzahlen.py` rechnet (KPIs, Tabellen für Diagramme), `diagramme.py` zeichnet mit plotly,
  `app.py` ordnet nur an. Keine Berechnungen in `app.py`.
- **Warum:** Die Rechnungen lassen sich ohne Oberfläche testen, und jede Datei hat eine Aufgabe.

## 9. Begriffe der Kennzahlen
- **Einnahmen** = alle positiven Beträge (auch Erstattungen), **Ausgaben** = alle negativen
  Beträge als positive Zahl, **Saldo** = Einnahmen − Ausgaben,
  **Sparquote** = Saldo ÷ Einnahmen (ohne Einnahmen: keine Sparquote, angezeigt als „–“).
- Die Veränderung der Sparquote wird in **Prozentpunkten (Pp.)** angegeben, nicht in Prozent:
  von 32 % auf 44 % sind +12 Pp.
- **Warum:** Einheitliche Begriffe überall in der App. Erstattungen zählen als Einnahmen,
  damit die Summen genau zum Kontoauszug passen.

## 10. Zeitraumfilter und Vormonatsvergleich
- Der Filter („Monat“ oder „Alle Monate“) steht über den Reitern und gilt für Übersicht
  **und** Buchungstabelle.
- Verglichen wird immer mit dem Kalendermonat davor. Bei „Alle Monate“ und im ersten Monat
  gibt es keinen Vergleich – das steht als Hinweis unter den KPIs.
- Farben: Grün = besser, rot = schlechter, grau ohne Pfeil = unverändert.
  Bei Ausgaben ist weniger besser (umgekehrte Farben).
- Das Monatsdiagramm zeigt immer **alle** Monate und hinterlegt den gewählten Monat.
- **Warum:** So sieht man den Monat im Zusammenhang mit dem ganzen Jahr.

## 11. Diagramme: keine zweite y-Achse
- Einnahmen/Ausgaben (Euro) und Sparquote (Prozent) stehen in **zwei Feldern übereinander**
  mit gemeinsamer Monatsachse – nicht als Linie mit zweiter y-Achse im Balkendiagramm.
- **Warum:** Bei zwei y-Achsen wirkt es so, als ob sich Linie und Balken schneiden oder
  berühren – das hängt aber nur von der willkürlichen Skalierung ab und führt zu Fehlschlüssen.

## 12. Diagramme: Balken statt Donut, feste Farben
- Ausgaben nach Kategorie als **liegende, sortierte Balken** statt Donut: Bei elf Kategorien
  kann man Längen viel genauer vergleichen als Tortenstücke, und lange Namen passen daneben.
- Feste Bedeutung der Farben: Einnahmen blau, Ausgaben orange, Sparquote violett –
  in jedem Diagramm gleich, mit eigenen Abstufungen für helles und dunkles Design.
- Unter jedem Diagramm gibt es „Als Tabelle“ mit den genauen Zahlen.
- Die App nutzt die volle Fensterbreite (`layout="wide"`), damit KPIs nicht abgeschnitten werden.
