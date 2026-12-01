# Finanz-Dashboard

## Projektziel
Ein persönliches Finanz-Dashboard, das Kontoauszüge (CSV) auswertet und übersichtlich
darstellt. Es ist ein Vibe-Coding-Projekt für Bewerbungen und soll sauber, verständlich
und vorzeigbar sein.

## Tech-Stack
- Python (virtuelle Umgebung in `.venv`)
- Streamlit (Oberfläche, Start mit `.venv/bin/streamlit run app.py`)
- pandas (Daten einlesen und auswerten)
- plotly (Diagramme)

## Aufbau
- `app.py` – die Streamlit-Oberfläche
- `datenimport.py` – liest eine CSV und liefert eine saubere Tabelle mit den Spalten
  `datum`, `empfaenger`, `verwendungszweck`, `betrag` (Ausgaben negativ)
- `demo_daten.py` – erzeugt `demo_daten/kontoauszug_demo.csv` (fester Seed, erfundene Daten)
- `kategorisierung.py` + `kategorien_regeln.json` – ordnet Buchungen Kategorien zu
  (Regeln getrennt nach Einnahmen und Ausgaben)
- `kennzahlen.py` – berechnet KPIs und Tabellen für die Diagramme (keine Oberfläche)
- `diagramme.py` – baut die plotly-Diagramme
- `farben.py` + `.streamlit/config.toml` – einheitliches Farbschema (eine Akzentfarbe,
  Grün/Rot nur für gut/schlecht); beide müssen zusammenpassen
- `abos.py` – erkennt Abos und Fixkosten (wiederkehrende Zahlungen)
- `budgets.py` – Monatsbudgets mit Ampel und Hochrechnung
- `bericht.py` – Monatsbericht (Regeln, optional KI) und PDF
- `ENTSCHEIDUNGEN.md` – wichtige Designentscheidungen mit Begründung
- `private_daten/` – nur für echte Kontoauszüge, eigene Regeln und Einzelkorrekturen;
  wird nie committet

## Geplante Features
1. CSV-Import mit Bankformat-Erkennung (verschiedene Banken automatisch erkennen)
2. Kategorisierung mit Regeln und optionaler KI
3. KPIs und Diagramme
4. Abo-Detektor (wiederkehrende Zahlungen finden)
5. Budgets mit Ampel (grün / gelb / rot)
6. Monatsbericht

## Regeln
- Antworten immer auf Deutsch und anfängerfreundlich: jeden Schritt kurz in einfachen Worten erklären.
- Echte Kontodaten liegen nur im Ordner `private_daten/`. Dieser Ordner darf nie ins Git
  (steht in `.gitignore`). Für Tests und Beispiele immer die Demo-Daten nutzen.
- Die App muss auch ohne KI-API-Schlüssel voll funktionieren. KI ist nur ein optionales Extra;
  ohne Schlüssel greifen die Regeln.
- Nach jedem fertigen Feature einen Git-Commit machen.
- Jede neue wichtige Designentscheidung kurz und verständlich in `ENTSCHEIDUNGEN.md`
  eintragen (was wurde entschieden und warum).
