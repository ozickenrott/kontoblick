"""Ordnet jeder Buchung eine Kategorie zu – nur mit Regeln, ganz ohne KI.

So wird entschieden (in dieser Reihenfolge):
1. Eigene Regeln aus private_daten/eigene_regeln.json: Passt der Empfänger
   genau, gewinnt die dort gespeicherte Kategorie.
2. Standardregeln aus kategorien_regeln.json: Die Kategorien werden von oben
   nach unten geprüft, die erste mit einem passenden Suchbegriff gewinnt.
   Gesucht wird in Empfänger und Verwendungszweck, Groß-/Kleinschreibung ist egal.
   Ein Suchbegriff muss am Anfang eines Wortes stehen ("aral" passt zu
   "Aral Station", aber nicht zu "Paralympics").
3. Passt nichts, wird es "Sonstiges".
"""

import json
import re
from functools import lru_cache
from pathlib import Path

import pandas as pd

ORDNER = Path(__file__).parent
STANDARD_REGELN_PFAD = ORDNER / "kategorien_regeln.json"
EIGENE_REGELN_PFAD = ORDNER / "private_daten" / "eigene_regeln.json"
SONSTIGES = "Sonstiges"


def lade_standard_regeln(pfad: Path = STANDARD_REGELN_PFAD) -> dict[str, list[str]]:
    """Liefert {Kategorie: [Suchbegriffe]} in der Reihenfolge aus der Datei."""
    return json.loads(pfad.read_text(encoding="utf-8"))


def lade_eigene_regeln(pfad: Path = EIGENE_REGELN_PFAD) -> dict[str, str]:
    """Liefert {Empfänger: Kategorie}. Gibt es die Datei noch nicht, ist sie leer."""
    if not pfad.exists():
        return {}
    return json.loads(pfad.read_text(encoding="utf-8"))


def speichere_eigene_regel(
    empfaenger: str, kategorie: str, pfad: Path = EIGENE_REGELN_PFAD
) -> None:
    """Merkt sich: Buchungen an diesen Empfänger gehören künftig in diese Kategorie."""
    regeln = lade_eigene_regeln(pfad)
    # Gleicher Empfänger in anderer Schreibweise? Dann den alten Eintrag ersetzen.
    regeln = {name: kat for name, kat in regeln.items() if name.lower() != empfaenger.lower()}
    regeln[empfaenger] = kategorie
    pfad.parent.mkdir(parents=True, exist_ok=True)
    pfad.write_text(
        json.dumps(regeln, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def alle_kategorien(standard_regeln: dict[str, list[str]]) -> list[str]:
    """Alle Kategorien für das Auswahlfeld, "Sonstiges" immer am Ende."""
    kategorien = [kat for kat in standard_regeln if kat != SONSTIGES]
    return kategorien + [SONSTIGES]


@lru_cache(maxsize=None)  # jedes Suchmuster nur einmal bauen
def _muster(begriff: str) -> re.Pattern:
    # (?<!\w) heißt: Vor dem Begriff steht kein Buchstabe und keine Ziffer.
    return re.compile(r"(?<!\w)" + re.escape(begriff.lower()))


def kategorie_fuer(
    empfaenger: str,
    verwendungszweck: str,
    standard_regeln: dict[str, list[str]],
    eigene_regeln: dict[str, str],
) -> str:
    """Kategorie für eine einzelne Buchung."""
    eigene = {name.lower(): kat for name, kat in eigene_regeln.items()}
    if empfaenger.lower() in eigene:
        return eigene[empfaenger.lower()]

    text = f"{empfaenger} {verwendungszweck}".lower()
    for kategorie, begriffe in standard_regeln.items():
        for begriff in begriffe:
            if _muster(begriff).search(text):
                return kategorie
    return SONSTIGES


def kategorisiere(
    buchungen: pd.DataFrame,
    standard_regeln: dict[str, list[str]] | None = None,
    eigene_regeln: dict[str, str] | None = None,
) -> pd.DataFrame:
    """Gibt eine Kopie der Tabelle mit der zusätzlichen Spalte "kategorie" zurück."""
    if standard_regeln is None:
        standard_regeln = lade_standard_regeln()
    if eigene_regeln is None:
        eigene_regeln = lade_eigene_regeln()

    ergebnis = buchungen.copy()
    ergebnis["kategorie"] = [
        kategorie_fuer(empf, zweck, standard_regeln, eigene_regeln)
        for empf, zweck in zip(ergebnis["empfaenger"], ergebnis["verwendungszweck"])
    ]
    return ergebnis


def kategorisierungsquote(buchungen: pd.DataFrame) -> float:
    """Anteil der Buchungen (0 bis 1), die nicht in "Sonstiges" gelandet sind."""
    if len(buchungen) == 0:
        return 0.0
    return float((buchungen["kategorie"] != SONSTIGES).mean())
