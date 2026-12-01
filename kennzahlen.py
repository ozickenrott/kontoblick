"""Berechnet Kennzahlen (KPIs) und Tabellen für die Diagramme.

Hier steht nur Rechnen, keine Oberfläche. Alle Funktionen bekommen die
Buchungstabelle aus kategorisierung.kategorisiere() (Spalten datum, empfaenger,
verwendungszweck, betrag, kategorie) und geben Zahlen oder kleine Tabellen zurück.

Begriffe:
- Einnahmen: Summe aller positiven Beträge (auch Erstattungen).
- Ausgaben:  Summe aller negativen Beträge, als positive Zahl (1.000 € statt -1.000 €).
- Saldo:     Einnahmen minus Ausgaben.
- Sparquote: Saldo geteilt durch Einnahmen. Ohne Einnahmen gibt es keine Sparquote (None).
"""

from dataclasses import dataclass

import pandas as pd

MONATSNAMEN = [
    "Januar", "Februar", "März", "April", "Mai", "Juni",
    "Juli", "August", "September", "Oktober", "November", "Dezember",
]


@dataclass
class Kennzahlen:
    einnahmen: float
    ausgaben: float
    saldo: float
    sparquote: float | None  # 0.25 heißt 25 %


# ---------------------------------------------------------------------------
# Monate und Filter
# ---------------------------------------------------------------------------

def monat_text(monat: pd.Period) -> str:
    """Period('2026-11') wird zu "November 2026"."""
    return f"{MONATSNAMEN[monat.month - 1]} {monat.year}"


def monat_kurz(monat: pd.Period) -> str:
    """Period('2026-11') wird zu "Nov 26" (für Diagrammachsen)."""
    return f"{MONATSNAMEN[monat.month - 1][:3]} {monat.year % 100:02d}"


def monate(buchungen: pd.DataFrame) -> list[pd.Period]:
    """Alle Monate, in denen es Buchungen gibt – der neueste zuerst."""
    return sorted(buchungen["datum"].dt.to_period("M").unique(), reverse=True)


def filtere_monat(buchungen: pd.DataFrame, monat: pd.Period | None) -> pd.DataFrame:
    """Nur die Buchungen eines Monats. monat=None heißt: alle Monate."""
    if monat is None:
        return buchungen
    return buchungen[buchungen["datum"].dt.to_period("M") == monat]


# ---------------------------------------------------------------------------
# KPIs
# ---------------------------------------------------------------------------

def berechne_kennzahlen(buchungen: pd.DataFrame) -> Kennzahlen:
    einnahmen = float(buchungen.loc[buchungen["betrag"] > 0, "betrag"].sum())
    ausgaben = float(-buchungen.loc[buchungen["betrag"] < 0, "betrag"].sum())
    saldo = einnahmen - ausgaben
    sparquote = saldo / einnahmen if einnahmen > 0 else None
    return Kennzahlen(round(einnahmen, 2), round(ausgaben, 2), round(saldo, 2), sparquote)


def kennzahlen_mit_vormonat(
    buchungen: pd.DataFrame, monat: pd.Period | None
) -> tuple[Kennzahlen, Kennzahlen | None]:
    """Kennzahlen für den Zeitraum und – falls es ihn gibt – für den Vormonat.

    Bei "Alle Monate" (monat=None) oder ohne Buchungen im Vormonat gibt es
    keinen Vergleich, dann ist der zweite Wert None.
    """
    aktuell = berechne_kennzahlen(filtere_monat(buchungen, monat))
    if monat is None:
        return aktuell, None
    vormonat_buchungen = filtere_monat(buchungen, monat - 1)
    if vormonat_buchungen.empty:
        return aktuell, None
    return aktuell, berechne_kennzahlen(vormonat_buchungen)


# ---------------------------------------------------------------------------
# Tabellen für die Diagramme
# ---------------------------------------------------------------------------

def ausgaben_nach_kategorie(buchungen: pd.DataFrame) -> pd.DataFrame:
    """Spalten kategorie, betrag (positiv) – größte Ausgaben zuerst."""
    ausgaben = buchungen[buchungen["betrag"] < 0]
    tabelle = (
        (-ausgaben.groupby("kategorie")["betrag"].sum())
        .round(2)
        .sort_values(ascending=False)
        .reset_index()
    )
    return tabelle


def top_empfaenger(buchungen: pd.DataFrame, anzahl: int = 10) -> pd.DataFrame:
    """Spalten empfaenger, betrag (positiv), buchungen – die größten Empfänger zuerst."""
    ausgaben = buchungen[(buchungen["betrag"] < 0) & (buchungen["empfaenger"] != "")]
    tabelle = ausgaben.groupby("empfaenger").agg(
        betrag=("betrag", lambda b: round(-b.sum(), 2)),
        buchungen=("betrag", "size"),
    )
    return tabelle.sort_values("betrag", ascending=False).head(anzahl).reset_index()


def monatsuebersicht(buchungen: pd.DataFrame) -> pd.DataFrame:
    """Eine Zeile pro Monat (ältester zuerst).

    Spalten: monat (Period), einnahmen, ausgaben, saldo, sparquote (None ohne Einnahmen).
    """
    zeilen = []
    for monat in sorted(monate(buchungen)):
        k = berechne_kennzahlen(filtere_monat(buchungen, monat))
        zeilen.append(
            {
                "monat": monat,
                "einnahmen": k.einnahmen,
                "ausgaben": k.ausgaben,
                "saldo": k.saldo,
                "sparquote": k.sparquote,
            }
        )
    return pd.DataFrame(zeilen, columns=["monat", "einnahmen", "ausgaben", "saldo", "sparquote"])
