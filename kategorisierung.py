"""Ordnet jeder Buchung eine Kategorie zu – nur mit Regeln, ganz ohne KI.

Grundsatz: Das Vorzeichen entscheidet mit. Geldeingänge (positiver Betrag)
landen nur in Einnahme-Kategorien, Ausgaben (negativer Betrag) nur in
Ausgaben-Kategorien. Welche Kategorie wozu gehört, steht in
kategorien_regeln.json unter "Einnahmen" bzw. "Ausgaben".

So wird entschieden (in dieser Reihenfolge):
1. Einzelkorrekturen aus private_daten/einzel_korrekturen.json: Für genau diese
   eine Buchung hast du die Kategorie von Hand festgelegt.
2. Eigene Regeln aus private_daten/eigene_regeln.json: Passt der Empfänger
   genau, gewinnt die dort gespeicherte Kategorie – aber nur, wenn sie zum
   Vorzeichen passt.
3. Standardregeln aus kategorien_regeln.json: Die passenden Kategorien werden
   von oben nach unten geprüft, die erste mit einem Treffer gewinnt.
   Gesucht wird in Empfänger und Verwendungszweck, Groß-/Kleinschreibung ist egal.
   Ein Suchbegriff muss am Anfang eines Wortes stehen ("aral" passt zu
   "Aral Station", aber nicht zu "Paralympics").
4. Ein Geldeingang, der zu einer Ausgaben-Regel passt (z. B. Geld von Amazon),
   ist fast immer eine Rückzahlung und wird "Erstattungen & Rückzahlungen".
5. Passt nichts, wird es "Sonstiges" (gilt für beide Richtungen).
"""

import json
import re
from functools import lru_cache
from pathlib import Path

import pandas as pd

ORDNER = Path(__file__).parent
STANDARD_REGELN_PFAD = ORDNER / "kategorien_regeln.json"
EIGENE_REGELN_PFAD = ORDNER / "private_daten" / "eigene_regeln.json"
EINZEL_KORREKTUREN_PFAD = ORDNER / "private_daten" / "einzel_korrekturen.json"

SONSTIGES = "Sonstiges"
ERSTATTUNGEN = "Erstattungen & Rückzahlungen"
EINNAHMEN = "Einnahmen"
AUSGABEN = "Ausgaben"

# Aufbau der Standardregeln: {"Einnahmen": {Kategorie: [Suchbegriffe]}, "Ausgaben": {...}}
Regeln = dict[str, dict[str, list[str]]]


# ---------------------------------------------------------------------------
# Laden und Speichern
# ---------------------------------------------------------------------------

def lade_standard_regeln(pfad: Path = STANDARD_REGELN_PFAD) -> Regeln:
    """Liefert die Standardregeln, getrennt nach Einnahmen und Ausgaben."""
    return json.loads(pfad.read_text(encoding="utf-8"))


def _lade_json(pfad: Path) -> dict[str, str]:
    """Liest eine kleine JSON-Datei. Gibt es sie noch nicht, ist sie leer."""
    if not pfad.exists():
        return {}
    return json.loads(pfad.read_text(encoding="utf-8"))


def _speichere_json(daten: dict[str, str], pfad: Path) -> None:
    pfad.parent.mkdir(parents=True, exist_ok=True)
    pfad.write_text(
        json.dumps(daten, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def lade_eigene_regeln(pfad: Path = EIGENE_REGELN_PFAD) -> dict[str, str]:
    """Liefert {Empfänger: Kategorie}."""
    return _lade_json(pfad)


def lade_einzel_korrekturen(pfad: Path = EINZEL_KORREKTUREN_PFAD) -> dict[str, str]:
    """Liefert {Buchungs-Schlüssel: Kategorie} (siehe buchungs_schluessel)."""
    return _lade_json(pfad)


def speichere_eigene_regel(
    empfaenger: str, kategorie: str, pfad: Path = EIGENE_REGELN_PFAD
) -> None:
    """Merkt sich: Buchungen an diesen Empfänger gehören künftig in diese Kategorie."""
    regeln = lade_eigene_regeln(pfad)
    # Gleicher Empfänger in anderer Schreibweise? Dann den alten Eintrag ersetzen.
    regeln = {name: kat for name, kat in regeln.items() if name.lower() != empfaenger.lower()}
    regeln[empfaenger] = kategorie
    _speichere_json(regeln, pfad)


def speichere_einzel_korrektur(
    schluessel: str, kategorie: str, pfad: Path = EINZEL_KORREKTUREN_PFAD
) -> None:
    """Merkt sich die Kategorie für genau eine Buchung."""
    korrekturen = lade_einzel_korrekturen(pfad)
    korrekturen[schluessel] = kategorie
    _speichere_json(korrekturen, pfad)


def entferne_einzel_korrektur(schluessel: str, pfad: Path = EINZEL_KORREKTUREN_PFAD) -> None:
    """Löscht eine Einzelkorrektur, z. B. wenn stattdessen eine Regel gelten soll."""
    korrekturen = lade_einzel_korrekturen(pfad)
    if korrekturen.pop(schluessel, None) is not None:
        _speichere_json(korrekturen, pfad)


def buchungs_schluessel(datum, empfaenger: str, verwendungszweck: str, betrag: float) -> str:
    """Erkennt eine Buchung wieder, z. B. "2026-11-30|PAYPAL|Geld von ...|32.50"."""
    tag = pd.Timestamp(datum).strftime("%Y-%m-%d")
    return f"{tag}|{empfaenger}|{verwendungszweck}|{betrag:.2f}"


# ---------------------------------------------------------------------------
# Kategorien und Vorzeichen
# ---------------------------------------------------------------------------

def alle_kategorien(standard_regeln: Regeln) -> list[str]:
    """Alle Kategorien für das Auswahlfeld: erst Einnahmen, dann Ausgaben, "Sonstiges" am Ende."""
    kategorien = list(standard_regeln[EINNAHMEN]) + list(standard_regeln[AUSGABEN])
    return [kat for kat in kategorien if kat != SONSTIGES] + [SONSTIGES]


def passt_zum_vorzeichen(kategorie: str, betrag: float, standard_regeln: Regeln) -> bool:
    """Darf diese Kategorie für diesen Betrag benutzt werden?

    "Sonstiges" und unbekannte (selbst ausgedachte) Kategorien passen immer.
    """
    if betrag > 0:
        return kategorie not in standard_regeln[AUSGABEN]
    return kategorie not in standard_regeln[EINNAHMEN]


@lru_cache(maxsize=None)  # jedes Suchmuster nur einmal bauen
def _muster(begriff: str) -> re.Pattern:
    # (?<!\w) heißt: Vor dem Begriff steht kein Buchstabe und keine Ziffer.
    return re.compile(r"(?<!\w)" + re.escape(begriff.lower()))


def _erster_treffer(text: str, kategorien: dict[str, list[str]]) -> str | None:
    for kategorie, begriffe in kategorien.items():
        for begriff in begriffe:
            if _muster(begriff).search(text):
                return kategorie
    return None


# ---------------------------------------------------------------------------
# Kategorisieren
# ---------------------------------------------------------------------------

def kategorie_fuer(
    empfaenger: str,
    verwendungszweck: str,
    betrag: float,
    standard_regeln: Regeln,
    eigene_regeln: dict[str, str],
    einzel_korrektur: str | None = None,
) -> str:
    """Kategorie für eine einzelne Buchung."""
    if einzel_korrektur is not None:
        return einzel_korrektur

    eigene = {name.lower(): kat for name, kat in eigene_regeln.items()}
    regel_kategorie = eigene.get(empfaenger.lower())
    if regel_kategorie is not None and passt_zum_vorzeichen(
        regel_kategorie, betrag, standard_regeln
    ):
        return regel_kategorie

    text = f"{empfaenger} {verwendungszweck}".lower()
    if betrag > 0:
        treffer = _erster_treffer(text, standard_regeln[EINNAHMEN])
        if treffer:
            return treffer
        # Geld von einem Händler o. Ä. zurück? Dann ist es eine Erstattung.
        if _erster_treffer(text, standard_regeln[AUSGABEN]) and ERSTATTUNGEN in standard_regeln[EINNAHMEN]:
            return ERSTATTUNGEN
        return SONSTIGES

    return _erster_treffer(text, standard_regeln[AUSGABEN]) or SONSTIGES


def kategorisiere(
    buchungen: pd.DataFrame,
    standard_regeln: Regeln | None = None,
    eigene_regeln: dict[str, str] | None = None,
    einzel_korrekturen: dict[str, str] | None = None,
) -> pd.DataFrame:
    """Gibt eine Kopie der Tabelle mit der zusätzlichen Spalte "kategorie" zurück."""
    if standard_regeln is None:
        standard_regeln = lade_standard_regeln()
    if eigene_regeln is None:
        eigene_regeln = lade_eigene_regeln()
    if einzel_korrekturen is None:
        einzel_korrekturen = lade_einzel_korrekturen()

    ergebnis = buchungen.copy()
    ergebnis["kategorie"] = [
        kategorie_fuer(
            empf,
            zweck,
            betrag,
            standard_regeln,
            eigene_regeln,
            einzel_korrekturen.get(buchungs_schluessel(datum, empf, zweck, betrag)),
        )
        for datum, empf, zweck, betrag in zip(
            ergebnis["datum"],
            ergebnis["empfaenger"],
            ergebnis["verwendungszweck"],
            ergebnis["betrag"],
        )
    ]
    return ergebnis


def kategorisierungsquote(buchungen: pd.DataFrame) -> float:
    """Anteil der Buchungen (0 bis 1), die nicht in "Sonstiges" gelandet sind."""
    if len(buchungen) == 0:
        return 0.0
    return float((buchungen["kategorie"] != SONSTIGES).mean())
