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
- Ausgaben nach Kategorie als **liegende, sortierte Balken** statt Donut: Bei rund einem Dutzend Kategorien
  kann man Längen viel genauer vergleichen als Tortenstücke, und lange Namen passen daneben.
- Feste Bedeutung der Farben – in jedem Diagramm gleich, mit eigenen Abstufungen für helles
  und dunkles Design. (Die Farben selbst wurden später vereinheitlicht, siehe Nr. 22.)
- Unter jedem Diagramm gibt es „Als Tabelle“ mit den genauen Zahlen.
- Die App nutzt die volle Fensterbreite (`layout="wide"`), damit KPIs nicht abgeschnitten werden.

## 13. Abo- und Fixkosten-Detektor: Erkennung ohne feste Liste
- `abos.py` sucht wiederkehrende Zahlungen nur anhand der Buchungen, nicht anhand einer
  Liste bekannter Anbieter. Eine Zahlung gilt als wiederkehrend, wenn alles zutrifft:
  1. **Gleicher Empfänger** (nur Ausgaben). Ist die ganze Gruppe nicht regelmäßig
     (z. B. Amazon: Prime-Abo plus einzelne Einkäufe), wird sie nach Verwendungszweck
     (ohne Ziffern, damit „Miete 11/2026“ und „Miete 12/2026“ gleich sind) aufgeteilt.
  2. **Mindestens 3 Zahlungen.**
  3. **Regelmäßiger Abstand:** *jeder* Abstand passt zu einem Rhythmus –
     monatlich 24–38 Tage, vierteljährlich 80–102 Tage, jährlich 345–385 Tage.
     Die Toleranz fängt Verschiebungen durch Wochenenden ab.
  4. **Ungefähr gleicher Betrag:** Die Beträge werden in Preisstufen eingeteilt
     (±10 % zum ersten Betrag der Stufe). Jede Stufe außer der neuesten braucht
     mindestens 2 Zahlungen. So bleibt eine echte Preisänderung erlaubt, schwankende
     Einkäufe fallen aber heraus.
- **Preiserhöhung erkannt:** Die neueste Preisstufe ist teurer als die davor
  (angezeigt mit altem und neuem Preis).
- **Möglicherweise gekündigt:** Die nächste erwartete Zahlung (letzte Zahlung + 1, 3 oder
  12 Monate) ist überfällig – monatlich mehr als 10 Tage, vierteljährlich 20, jährlich 30.
  Stichtag ist die **neueste Buchung im Kontoauszug**, nicht das heutige Datum, damit auch
  ein älterer Auszug richtig ausgewertet wird. Solche Zahlungen zählen nicht in die Summen.
- **Fixkosten oder Abo** entscheidet die Kategorie: Wohnen, Versicherungen,
  Telefon & Internet und Mobilität sind Fixkosten, alles andere sind Abos.
  Dafür gibt es die neue Kategorie **„Telefon & Internet“** (vorher in „Abos & Verträge“),
  denn ein Handyvertrag ist eher Fixkosten als ein Netflix-Abo.
- **„Fest verplant“** = (Fixkosten + Abos pro Monat) ÷ durchschnittliche Einnahmen pro Monat
  über alle Monate im Auszug.
- Der Reiter nutzt immer **alle Monate**, unabhängig vom Zeitraumfilter – in einem einzelnen
  Monat kann man keinen Rhythmus erkennen.
- **Warum:** Eine feste Anbieterliste veraltet schnell und kennt keine kleinen Anbieter.
  Die Regeln sind einfach genug, um sie nachzuvollziehen, und streng genug, dass normale
  Einkäufe (Supermarkt, Lieferdienst) nicht als Abo erscheinen.
- In den Demo-Daten gibt es dafür eine Netflix-Preiserhöhung ab September (13,99 € → 17,99 €),
  ein im Juli gekündigtes Disney+-Abo und einen festen Stromabschlag (wie bei echten Verträgen).

## 14. Budgets mit Ampel
- `budgets.py` enthält nur Rechnen und Speichern, der Reiter „Budgets“ in `app.py` nur die Anzeige.
- **Speicherort:** Eigene Budgets liegen in `private_daten/budgets.json` (nie im Git).
  Die Demo-Daten nutzen feste Beispielwerte aus `demo_daten/budgets_demo.json`. Änderungen im
  Demo-Modus gelten nur bis zum Neuladen – die Demo-Datei bleibt unverändert, damit jeder
  dieselbe Vorführung sieht. Ein Budget von 0 oder ein leeres Feld heißt: kein Budget.
- **Budget gibt es für jede Ausgaben-Kategorie** (plus „Sonstiges“). Einnahmen haben kein Budget.
  Ausgaben in Kategorien ohne Budget werden unter den Balken extra aufgelistet, damit nichts
  verschwindet.
- **Ampel:** grün unter 80 %, gelb 80 % bis einschließlich 100 %, rot über 100 %.
  Neben der Farbe steht immer ein Symbol (🟢🟡🔴) und die Prozentzahl, damit man es auch ohne
  Farbsehen erkennt. Die vollste Kategorie steht oben.
- **Welcher Monat:** der im Zeitraumfilter gewählte. Bei „Alle Monate“ der letzte
  *vollständige* Monat – ein halber Monat würde fast immer grün aussehen.
  Ob ein Monat vorbei ist, entscheidet das **heutige Datum** (anders als beim Abo-Detektor),
  weil eine Hochrechnung nur für den echten laufenden Monat Sinn ergibt.
- **„Budgets vorschlagen“:** Durchschnitt der letzten 3 vollständigen Monate. Ein Monat ohne
  Ausgaben in einer Kategorie zählt als 0 € mit, sonst sähe ein einmaliger Urlaub wie eine
  monatliche Ausgabe aus. Danach wird leicht **aufgerundet** (unter 100 € auf 5 €, unter
  1.000 € auf 10 €, sonst auf 50 €), damit das Budget etwas Luft hat. Der Vorschlag landet
  erst in der Tabelle und wird erst mit „Speichern“ übernommen – so überschreibt ein Klick
  nicht aus Versehen eigene Budgets.
- **Hochrechnung** (nur im laufenden Monat): Eine einfache Formel „bisher ÷ Tage × 30“
  hätte die Miete vom 1. so behandelt, als käme sie jeden Tag neu dazu (am 15. wären das
  über 2.500 € „Wohnen“). Deshalb wird getrennt:
  wiederkehrende Zahlungen (erkannt von `abos.py`) zählen einmal – schon gebuchte und solche,
  die diesen Monat noch erwartet werden; nur die übrigen Ausgaben werden nach Tempo
  hochgerechnet. Am Monatsanfang ist die Hochrechnung naturgemäß noch ungenau.
  Mit den Demo-Daten liegt sie am 25.11. für „Essen & Lieferdienste“ bei 136 € (tatsächlich 140 €).
- **Zusammenfassung oben:** Gesamtbudget, bisher ausgegeben (nur Kategorien mit Budget, damit
  es mit dem Gesamtbudget vergleichbar ist), Anzahl Kategorien im roten Bereich und – je nach
  Monat – die Hochrechnung oder der übrige Betrag.
- Die Demo-Budgets sind so gewählt, dass im November 2026 alle drei Ampelfarben vorkommen.

## 15. Gekündigte Abos zählen nicht in die Summen (geprüft)
- „Abos pro Monat“ und „Abo-Kosten pro Jahr“ zählen nur aktive Abos. Das war schon so
  umgesetzt und ist mit den Demo-Daten geprüft (das gekündigte Disney+-Abo fehlt in beiden
  Summen). Die Hilfetexte der Kacheln sagen das jetzt auch.

## 16. Beendete Abos bekommen einen eigenen Bereich
- Abos mit dem Status „möglicherweise gekündigt“ stehen nicht mehr in den Tabellen
  „Fixkosten“ und „Abos“, sondern in einem eigenen, **eingeklappten Bereich „Beendete Abos“**.
- Dort heißt die Spalte **„Ersparnis pro Jahr“** statt „Kosten pro Jahr“ und
  **„Ausgeblieben seit“** statt „Nächste erwartete Zahlung“.
  **Warum:** Eine „nächste erwartete Zahlung“ in der Vergangenheit und Jahreskosten für ein
  gekündigtes Abo wären irreführend. Was wegfällt, ist eine Ersparnis.
- Geprüft: Beendete Abos zählen in keiner Summe und Kennzahl mit (Fixkosten/Abos pro Monat,
  Abo-Kosten pro Jahr, „Fest verplant“, Budget-Hochrechnung, Spartipp im Monatsbericht).
  Preiserhöhungen werden nur noch für aktive Abos gemeldet.

## 17. Fixe Kategorien im Budget: grau und ohne Ampel
- Kategorien, die **überwiegend aus Fixkosten** bestehen, werden in der Budgetansicht als
  **„fix“** markiert: grauer Balken, keine Ampelfarbe, und sie zählen nicht bei
  „Kategorien im roten Bereich“. Das Budget selbst bleibt im Gesamtbudget enthalten.
- **„Überwiegend“ heißt:** Mindestens **70 %** der Ausgaben der Kategorie (über alle Monate)
  sind Fixkosten, die der Abo-Detektor erkannt hat. In den Demo-Daten sind das Wohnen,
  Telefon & Internet und Versicherungen. Mobilität liegt mit etwa 55 % (Deutschlandticket
  plus Tanken usw.) darunter und behält ihre Ampel.
- Die Einordnung ergibt sich aus den Daten, nicht aus einer festen Liste. So passt sie
  sich an: Wer z. B. Miete per Bargeld zahlt, hat dort keine erkannten Fixkosten.
- Abos (Streaming usw.) zählen bewusst **nicht** als Fixkosten – die kann man kündigen,
  dort ist eine Ampel sinnvoll.
- **Warum:** Eine gelbe oder rote Ampel bei der Miete ist ein Fehlalarm. Man kann sie
  kurzfristig nicht beeinflussen, und eine Ampel soll ja zum Handeln auffordern.

## 18. Monatsbericht: aus Regeln, optional mit KI formuliert
- `bericht.py` arbeitet in drei Schritten: **Fakten berechnen → Text formulieren →
  Namen einsetzen.** Der Regel-Text und der KI-Text bauen auf denselben Fakten auf.
- **Ohne KI (Standard):** Der Text entsteht aus Regeln und Textbausteinen. Das ist kostenlos
  und braucht keinen Schlüssel. Abschnitte: Kurzfazit, Auffällige Veränderungen,
  Ungewöhnliche Einzelbuchungen, Budgets und Abos, Spartipp.
- **Berichtsmonat:** der gewählte Monat, bei „Alle Monate“ der letzte vollständige.
- **Vergleiche:** mit dem Vormonat und dem Durchschnitt der bis zu 3 Monate davor.
  Auffällige Veränderungen nach Kategorie brauchen mindestens 20 € **und** 15 % Unterschied.
  Gezeigt werden die 3 größten (nach Euro).
- **Ungewöhnliche Einzelbuchung:** mindestens 3-mal so hoch wie der Median der Kategorie in
  früheren Monaten **und** mindestens 50 € darüber. Dafür braucht es mindestens 5 frühere
  Buchungen, sonst weiß man nicht, was „üblich“ ist. Wiederkehrende Zahlungen sind
  ausgenommen (eine Jahresversicherung ist nicht ungewöhnlich).
- **Kein Blick in die Zukunft:** Abo-Warnungen und ungewöhnliche Buchungen nutzen nur Daten
  bis zum Ende des Berichtsmonats. Ein Bericht für März weiß nichts vom Juni. Gemeldet wird
  nur, was in diesem Monat **neu** ist (Preiserhöhung seit diesem Monat, Zahlung in diesem
  Monat als ausgeblieben erkannt).
- **Laufender Monat:** Die Summen werden nicht mit ganzen Vormonaten verglichen, das ergäbe
  Unsinn wie „Einnahmen um 100 % gesunken“, nur weil das Gehalt erst am 30. kommt.
  Stattdessen gibt es die Hochrechnung, und es werden nur Kategorien gezeigt, die *schon jetzt*
  über dem Schnitt liegen.
- **Spartipp** (der erste passende): 1. eine Kategorie, die *typischerweise* über ihrem Budget
  liegt, 2. das teuerste aktive Abo, 3. die größte veränderbare Kategorie um 10 % senken.
  „Typisch“ ist der **Median** der letzten 3 Monate, nicht der Durchschnitt. Sonst würde ein
  einmaliger Urlaub zum Tipp „spare 9.862 € im Jahr“ hochgerechnet. Fixe Kategorien sind
  ausgenommen.
- **PDF** mit `reportlab` und der eingebauten Schrift Helvetica (kann €, Umlaute und
  Anführungszeichen, aber keine Emojis – darum enthält der Bericht keine).

## 19. Datenschutz bei der KI: nur Kennzahlen, keine Buchungen, keine Namen
- Die KI ist **optional**. Ohne Schlüssel erscheint nur ein kurzer Hinweis, und alles
  funktioniert. Der Schlüssel kommt aus `.streamlit/secrets.toml` oder der
  Umgebungsvariable `ANTHROPIC_API_KEY`, **nie aus dem Code**. `secrets.toml` und `.env`
  stehen in `.gitignore`.
- An die KI geht **nur das Fakten-JSON** mit den berechneten Kennzahlen (Summen, Prozente,
  Kategorien, Budgets). **Keine einzelnen Buchungen, keine Empfänger, keine
  Verwendungszwecke, kein Kontostand, keine IBAN.**
- Wo der Bericht einen Namen braucht (z. B. welches Abo teurer wurde), steht in den Fakten
  nur ein **Platzhalter** wie „[Abo 1]“. Die KI übernimmt ihn unverändert, und die App
  setzt den echten Namen erst danach **lokal** ein. So bleibt der Text konkret, ohne dass
  ein Name den Rechner verlässt. Getestet: In den Fakten der Demo-Daten steht kein einziger
  Empfänger- oder Abo-Name.
- In der App zeigt „Welche Daten würden an die KI gehen?“ genau dieses JSON – volle
  Transparenz statt Versprechen.
- **Modell:** Claude Haiku 5.5 (`claude-haiku-5-5`), das günstigste aktuelle Claude-Modell,
  mit niedrigem Denkaufwand (`effort: low`). Ein Bericht kostet damit nur Bruchteile eines
  Cents. Das Modell darf nur Zahlen aus dem JSON verwenden. Bei Fehlern (falscher Schlüssel,
  offline, Ablehnung) gibt es eine verständliche Meldung, und der Regel-Text bleibt stehen.
- Getestet wurde **ohne API-Schlüssel**. Der KI-Weg wurde mit einer Attrappe statt des echten
  Dienstes geprüft (Aufbau der Anfrage, Platzhalter, Fehlermeldungen), damit keine Daten
  nach außen gehen.

## 20. Sonderzahlungen im Monatsbericht
- Einmalige Geldeingänge wie Weihnachtsgeld, Urlaubsgeld oder ein Bonus verzerren die
  Sparquote: Im Demo-November liegt sie bei 49,6 %, ohne die 600 € Weihnachtsgeld nur bei
  40,4 %. Darum nennt das Kurzfazit die Sonderzahlung **und** die Sparquote ohne sie.
- **Erkennung ohne KI**, mit zwei einfachen Regeln (ab 100 €):
  1. Der Verwendungszweck nennt ein Stichwort (Weihnachtsgeld, Urlaubsgeld, Bonus, Prämie,
     Tantieme, Sonderzahlung, 13. Gehalt, Abfindung …). Daraus ergibt sich auch die Art.
  2. Ein Auftraggeber, der schon in mindestens 3 früheren Monaten gezahlt hat (z. B. der
     Arbeitgeber), zahlt im selben Monat ein zweites Mal. Die Zahlung, die am wenigsten zum
     üblichen Betrag passt, ist die Sonderzahlung. So wird auch ein Bonus ohne Stichwort erkannt.
- Steigen die Einnahmen gegenüber dem Vormonat vor allem durch die Sonderzahlung, sagt der
  Bericht das dazu („– vor allem wegen der Sonderzahlung“).
- An die KI gehen nur Art und Betrag („Weihnachtsgeld, 600 €“), nie der Name des Arbeitgebers.
- „Bonus“, „Prämie“, „Tantieme“ und „Gratifikation“ stehen jetzt auch in den Regeln für die
  Kategorie Einkommen, damit solche Zahlungen nicht in „Sonstiges“ landen.

## 21. Bedienung: Steuerung in der Seitenleiste, Startseite davor
- Upload, Demo-Knopf und Zeitraumfilter stehen in der **Seitenleiste**. Der Hauptbereich
  zeigt nur das Dashboard; die Überschrift ist der gewählte Zeitraum („November 2026“).
- **Vor dem Laden** gibt es eine Startseite: App-Name, ein Satz zum Nutzen, vier Karten mit
  den Funktionen und der Datenschutz-Hinweis. Die Karten stehen 2 × 2, nicht 4 nebeneinander –
  so bleiben sie auch in mittleren Fensterbreiten lesbar (in 4 schmalen Spalten wurden Wörter
  mitten im Wort getrennt).
- Die Startseite hat zusätzlich einen eigenen Demo-Knopf. **Warum:** Auf dem Handy ist die
  Seitenleiste zugeklappt; ohne diesen Knopf sähe man dort keinen Einstieg.
- Der Datenschutz-Satz ist ehrlich formuliert: Die CSV wird nur im Arbeitsspeicher
  ausgewertet und nirgends abgelegt. (Eigene Regeln, Korrekturen und Budgets liegen –
  wie bisher – nur lokal in `private_daten/`.)
- **Kein Sprung der Buchungstabelle mehr:** Früher bekam die Tabelle nach jedem Speichern
  einen neuen Namen. Streamlit hat sie dadurch neu aufgebaut, und sie sprang nach oben.
  Jetzt bleibt es nach dem Speichern dieselbe Tabelle. Nur in einem seltenen Fall wird sie
  doch neu gezeichnet: wenn eine gespeicherte Zeile inzwischen eine andere Kategorie hat
  (z. B. durch eine neue Regel), damit nie ein veralteter Wert angezeigt wird. „Verwerfen“
  baut die Tabelle weiterhin neu auf – dort sollen die Änderungen ja verschwinden.
- Die änderbare Spalte „Kategorie“ steht in der Tabelle jetzt weit vorne, der lange
  Verwendungszweck zuletzt. So sieht man sie auch in schmalen Fenstern ohne seitliches Scrollen.

## 22. Optik: ein ruhiges Farbschema, Name „Kontoblick“
- **Eine Akzentfarbe (Blau)** für alles Normale; **Grün und Rot nur für gut/schlecht**
  (Sparquote-Punkte über/unter null, Budget-Ampel, Pfeile beim Vormonatsvergleich). Vorher
  gab es Blau, Orange und Violett – das wirkte unruhig, und Orange sah nach Warnung aus.
- Ausgaben sind das Hauptthema und bekommen die volle Akzentfarbe, Einnahmen einen hellen
  Ton derselben Farbe. Die Sparquote ist eine neutrale graue Linie mit grünen/roten Punkten.
- Die Farben stehen an **zwei Stellen, die zusammenpassen müssen**: `.streamlit/config.toml`
  (für Streamlit selbst, mit eigenem hellen und dunklen Design) und `farben.py` (für die
  plotly-Diagramme und die Ampel-Balken). Alle Diagramme holen ihre Farben aus `farben.py`.
- Die plotly-Werkzeugleiste ist ausgeblendet, weil sie die Diagrammtitel verdeckt hat;
  Vollbild bietet Streamlit selbst. Der „Deploy“-Knopf ist ausgeblendet (`toolbarMode = "minimal"`),
  damit die App wie ein fertiges Produkt wirkt.
- **Name:** „Kontoblick“ mit Geldbörsen-Symbol in Seitenleiste, Startseite und Browser-Tab –
  kurz, deutsch, sagt, was die App tut („dein Konto auf einen Blick“). Weitere Vorschläge
  waren „Finanzklar“ und „Saldo“.

## 23. Nichts läuft rechts aus dem Bild – auch nicht auf dem Handy
- Geprüft wurde jeder Reiter bei 375 px (Handy), 768 px (Tablet) und 1024 px mit einem
  kleinen Skript, das abgeschnittene („…“) und rechts überstehende Texte sucht.
- Gefunden und behoben:
  - **KPI-Werte und -Beschriftungen** wurden in schmalen Spalten mit „…“ gekürzt
    („38.90…“). Jetzt etwas kleinere Zahlen und Umbruch statt Abschneiden.
  - **Beträge am Balkenende** liefen in schmalen Diagrammen rechts hinaus, lange
    **Empfängernamen** wurden links abgeschnitten. Jetzt stehen die Namen über dem Balken
    (braucht kaum Breite), rechts ist ein fester Rand für die Beträge, sehr lange Namen
    werden gekürzt (voller Name im Tooltip).
  - Der **PDF-Knopf** im Monatsbericht war abgeschnitten. Die Knöpfe stehen jetzt in einer
    flexiblen Zeile und sind so breit wie ihr Text.
  - Das KI-Daten-JSON scrollte seitlich; jetzt bricht es um.
- Vorsorglich: Texte brechen überlange Wörter um, und ein KI-Text verliert Einrückungen
  (eingerückte Zeilen wären in Markdown ein Code-Block ohne Umbruch).

## 24. Keine Erklärtexte auf der Oberfläche – Hilfe steckt in „?“-Tooltips
- Die App zeigt nur noch Inhalte, keine Tipps oder Anmerkungen mehr (z. B. „Tipp: Doppelklick …“,
  „Erstellt am …“, Ampel-Legende als Fließtext, „Für „Alle Monate“ gibt es keinen Vergleich …“).
  **Warum:** Dauerhafte Hinweise machen das Dashboard unruhig; wer die App kennt, braucht sie nicht.
- Was für die Bedienung wichtig ist, steht jetzt in einem dezenten „?“-Tooltip:
  - Abo-Erkennungsregel → an den Überschriften „Fixkosten“ und „Abos“
  - Ampel-Legende und „Alle Monate = letzter vollständiger Monat“ → an der Budget-Überschrift
  - Regel-Text / optionale KI und „Alle Monate“ → an der Bericht-Überschrift
  - Doppelklick zum Ändern → an der Spalte „Kategorie“
  - Demo-Budgets gelten nur bis zum Neuladen / Speicherort → am Knopf „Speichern“ der Budgets
  - Upload-Hinweis → am Demo-Knopf der Startseite; Details zum Datenschutz → am
    Datenschutz-Hinweis in der Seitenleiste
- „Vorschlag eingetragen“ bei den Budgets ist jetzt eine kurze Einblendung statt eines Kastens.
- Sichtbar bleiben: der Hinweis „Demo-Daten (erfunden)“ (einmal oben), der Datenschutz-Hinweis
  und echte Meldungen wie Preiserhöhungen, Fehler oder leere Zustände („Keine Ausgaben …“).
- Im PDF bleibt die Fußzeile „Erstellt am …“ – in einem Dokument zum Weitergeben ist sie sinnvoll.

## 25. Veröffentlichung: GitHub (öffentlich) und Streamlit Community Cloud

- **Entschieden:** Der Code liegt öffentlich auf GitHub (Repository „kontoblick“, MIT-Lizenz),
  die Live-Demo läuft auf Streamlit Community Cloud.
- **Vorher geprüft:** Die komplette Git-Historie enthält keine Dateien aus `private_daten/`,
  keine `.env`- oder `secrets.toml`-Dateien, keine API-Schlüssel und keine IBANs.
- **Ohne private Daten lauffähig:** Die App startet in einer frischen Kopie des Repositorys
  ohne `private_daten/` und ohne Schlüssel direkt mit Startseite und Demo-Knopf.
- **Feste Versionen:** `requirements.txt` nennt exakte Paketversionen, damit die Cloud genau das
  installiert, womit lokal getestet wurde. `.python-version` hält Python 3.14 fest; in Streamlit
  Cloud wird die Python-Version zusätzlich beim Deployen unter „Advanced settings“ gewählt.
- **Ehrlicher Datenschutz-Hinweis:** In der Live-Demo wird ein hochgeladener Kontoauszug auf den
  Servern von Streamlit verarbeitet (nur im Arbeitsspeicher, ohne Speicherung). Das steht so in
  der README – wer echte Daten auswerten will, startet die App lokal.
