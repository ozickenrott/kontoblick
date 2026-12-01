# Kontoblick

> **English summary:** Kontoblick is a personal finance dashboard built with Python and Streamlit.
> Upload a bank statement (CSV) and instantly see where your money goes: automatic
> categorisation, KPIs and charts, a subscription detector, monthly budgets with a traffic-light
> system and a monthly report (PDF). Works fully without any AI key; AI is an optional extra that
> only ever receives aggregated numbers, never transactions or names. Try it with the built-in,
> entirely fictional demo data.

**Kontoblick zeigt dir in Sekunden, wohin dein Geld fließt – aus einem ganz normalen Kontoauszug.**

🔗 **Live-Demo:** [LINK ZUR STREAMLIT-APP EINFÜGEN](https://example.streamlit.app)

---

## Screenshots

| Startseite | Übersicht |
|---|---|
| ![Startseite](docs/screenshots/01_startseite.png) | ![Übersicht](docs/screenshots/02_uebersicht.png) |
| **Abos & Fixkosten** | **Budgets** |
| ![Abos & Fixkosten](docs/screenshots/03_abos_fixkosten.png) | ![Budgets](docs/screenshots/04_budgets.png) |

*Alle Screenshots zeigen erfundene Demo-Daten.*

## Funktionen

- **CSV-Import** – liest Kontoauszüge mit Semikolon-Trennung (UTF-8 oder Latin-1) mit den
  Spalten *Buchungstag, Empfänger/Auftraggeber, Verwendungszweck, Betrag*.
- **Automatische Kategorisierung** – feste, nachvollziehbare Regeln, getrennt nach Einnahmen
  und Ausgaben. Korrekturen merkt sich die App wahlweise als Einzelkorrektur oder als neue Regel.
- **Kennzahlen & Diagramme** – Einnahmen, Ausgaben, Saldo und Sparquote mit Vormonatsvergleich,
  Ausgaben nach Kategorie, Top-Empfänger und Verlauf über die Monate.
- **Abo- & Fixkosten-Detektor** – findet wiederkehrende Zahlungen ohne feste Anbieterliste,
  erkennt Preiserhöhungen und gekündigte bzw. beendete Abos.
- **Budgets mit Ampel** – Monatsbudgets pro Kategorie in Grün / Gelb / Rot, mit Hochrechnung
  bis Monatsende. Fixe Kategorien (z. B. Miete) werden neutral grau dargestellt.
- **Monatsbericht** – ein kurzes Fazit mit Spartipp, aus Regeln erzeugt oder optional von einer
  KI formuliert, als PDF zum Herunterladen.
- **Demo-Modus** – ein Klick genügt, um alles mit erfundenen Daten auszuprobieren.

## Datenschutz-Konzept

Finanzdaten sind sensibel – deshalb ist Datenschutz hier kein Extra, sondern Grundprinzip:

- **Keine Speicherung:** Ein hochgeladener Kontoauszug wird nur im Arbeitsspeicher der laufenden
  Sitzung verarbeitet und nirgends dauerhaft abgelegt. In der Live-Demo läuft die Verarbeitung auf
  den Servern von Streamlit Community Cloud – wer ganz sicher gehen will, startet die App lokal.
- **Echte Daten nie im Repository:** Eigene Regeln, Budgets und Korrekturen landen lokal im
  Ordner `private_daten/`, der per `.gitignore` vom Git ausgeschlossen ist. Alle Beispiele und
  Tests nutzen ausschließlich erfundene Demo-Daten.
- **KI nur optional und nur mit Kennzahlen:** Die App funktioniert ohne API-Schlüssel vollständig.
  Ist ein Schlüssel hinterlegt, bekommt die KI für den Monatsbericht nur aggregierte Zahlen und
  Platzhalter wie `[Abo 1]` – keine Buchungen, keine Empfängernamen. Die echten Namen werden erst
  danach lokal wieder eingesetzt.
- **Schlüssel bleiben geheim:** API-Schlüssel stehen nur in `.streamlit/secrets.toml` oder einer
  Umgebungsvariable – beides wird nie committet.

## Technik und Aufbau

**Stack:** Python · Streamlit · pandas · plotly · reportlab · (optional) Anthropic Claude API

| Datei | Aufgabe |
|---|---|
| `app.py` | Die Streamlit-Oberfläche: Startseite, Seitenleiste und die Reiter |
| `datenimport.py` | Liest die CSV und liefert eine saubere Tabelle (`datum`, `empfaenger`, `verwendungszweck`, `betrag`; Ausgaben negativ) |
| `kategorisierung.py` + `kategorien_regeln.json` | Ordnet Buchungen per Regeln Kategorien zu |
| `kennzahlen.py` | Berechnet KPIs und Tabellen für die Diagramme (ohne Oberfläche) |
| `diagramme.py` | Baut die plotly-Diagramme |
| `abos.py` | Erkennt Abos und Fixkosten (wiederkehrende Zahlungen) |
| `budgets.py` | Monatsbudgets mit Ampel und Hochrechnung |
| `bericht.py` | Monatsbericht (Regeln oder optional KI) und PDF-Export |
| `farben.py` + `.streamlit/config.toml` | Einheitliches Farbschema |
| `demo_daten.py` | Erzeugt die erfundenen Demo-Daten (fester Zufalls-Seed) |
| `demo_daten/` | Demo-Kontoauszug und Demo-Budgets |
| `ENTSCHEIDUNGEN.md` | Alle Designentscheidungen mit Begründung |

Rechnen und Darstellen sind bewusst getrennt: Die Module ohne Oberfläche (`kennzahlen.py`,
`abos.py`, `budgets.py`, `bericht.py`) lassen sich unabhängig von Streamlit testen und
wiederverwenden.

## Wichtigste Designentscheidungen

Ausführlich und mit Begründung in [ENTSCHEIDUNGEN.md](ENTSCHEIDUNGEN.md). Kurz zusammengefasst:

- **Regeln statt KI für die Kategorisierung** – nachvollziehbar, kostenlos und offline.
  Eigene Regeln und Einzelkorrekturen haben Vorrang vor den Standardregeln.
- **Abo-Erkennung ohne feste Anbieterliste** – erkannt wird am Muster (gleicher Empfänger,
  regelmäßiger Abstand, ähnlicher Betrag), nicht am Namen.
- **Ampel nur, wo man etwas steuern kann** – fixe Kosten wie Miete bekommen keine rote Ampel.
- **KI-Datenschutz by Design** – die KI sieht nur Kennzahlen und Platzhalter.
- **Ruhige Optik** – eine Akzentfarbe, Grün und Rot nur für gut / schlecht, Balken statt
  Donut-Diagramme, keine zweite y-Achse, Hilfetexte in „?“-Tooltips statt auf der Oberfläche.

## Entstehung

Kontoblick wurde im Dezember 2026 mit KI-Werkzeugen (**Cursor** und **Claude Code**) im
**Vibe-Coding-Ansatz** entwickelt: Anforderungen und Designentscheidungen kamen von mir, die
Umsetzung entstand im Dialog mit der KI – Schritt für Schritt, mit einem Git-Commit pro Feature
und dokumentierten Entscheidungen in `ENTSCHEIDUNGEN.md`.

## Lokal starten

Voraussetzung: Python 3.12 oder neuer (entwickelt mit Python 3.14).

1. **Repository holen**
   ```bash
   git clone https://github.com/DEIN-BENUTZERNAME/kontoblick.git && cd kontoblick
   ```
2. **Virtuelle Umgebung anlegen und Pakete installieren**
   ```bash
   python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
   ```
3. **App starten**
   ```bash
   .venv/bin/streamlit run app.py
   ```

Danach öffnet sich die App im Browser – dort auf **„Mit Demo-Daten ausprobieren“** klicken.

*Optional:* Für den KI-formulierten Monatsbericht einen Anthropic-Schlüssel als
`ANTHROPIC_API_KEY` in `.streamlit/secrets.toml` oder als Umgebungsvariable hinterlegen.

## Lizenz

[MIT](LICENSE)
