"""Findet wiederkehrende Zahlungen (Abos und Fixkosten) – ganz ohne feste Liste.

Hier steht nur Rechnen, keine Oberfläche. Eingabe ist die Buchungstabelle aus
kategorisierung.kategorisiere() (Spalten datum, empfaenger, verwendungszweck,
betrag, kategorie).

So wird eine wiederkehrende Zahlung erkannt:
1. Nur Ausgaben mit Empfänger zählen. Sie werden nach Empfänger gruppiert.
   Ist die ganze Gruppe nicht regelmäßig (z. B. Amazon: Prime-Abo und dazu
   einzelne Einkäufe), wird sie nach Verwendungszweck (ohne Ziffern) aufgeteilt
   und jeder Teil einzeln geprüft.
2. Mindestens 3 Zahlungen.
3. Regelmäßiger Abstand: Jeder Abstand zwischen zwei Zahlungen muss zum selben
   Rhythmus passen (monatlich, vierteljährlich oder jährlich – mit Toleranz,
   weil Banken Zahlungen am Wochenende verschieben).
4. Ungefähr gleicher Betrag: Die Zahlungen werden in "Preisstufen" eingeteilt.
   Eine Zahlung gehört zur aktuellen Stufe, wenn sie höchstens 10 % vom ersten
   Betrag der Stufe abweicht. Jede Stufe außer der neuesten braucht mindestens
   2 Zahlungen – so ist eine echte Preisänderung erlaubt, ein wild schwankender
   Betrag (Einkäufe) aber nicht.

Warnungen:
- Preiserhöhung: Die neueste Preisstufe ist teurer als die davor.
- Möglicherweise gekündigt: Die nächste erwartete Zahlung ist seit mehr als
  ein paar Tagen überfällig. Stichtag ist die neueste Buchung im Kontoauszug
  (nicht das heutige Datum), damit auch ältere Auszüge richtig ausgewertet werden.
"""

import re
from dataclasses import dataclass

import pandas as pd

import kennzahlen

MINDEST_ZAHLUNGEN = 3
BETRAGS_TOLERANZ = 0.10  # ±10 %

FIXKOSTEN = "Fixkosten"
ABOS = "Abos"
# Diese Kategorien sind Fixkosten, alles andere zählt als Abo.
FIXKOSTEN_KATEGORIEN = {"Wohnen", "Versicherungen", "Telefon & Internet", "Mobilität"}


@dataclass(frozen=True)
class Rhythmus:
    name: str
    monate: int          # Monate zwischen zwei Zahlungen
    min_tage: int        # kleinster erlaubter Abstand
    max_tage: int        # größter erlaubter Abstand
    kulanz_tage: int     # so lange darf eine Zahlung überfällig sein


RHYTHMEN = [
    Rhythmus("monatlich", 1, 24, 38, 10),
    Rhythmus("vierteljährlich", 3, 80, 102, 20),
    Rhythmus("jährlich", 12, 345, 385, 30),
]

SPALTEN = [
    "name", "empfaenger", "kategorie", "art", "rhythmus", "betrag", "pro_monat",
    "pro_jahr", "zahlungen", "letzte_zahlung", "naechste_zahlung", "gekuendigt",
    "alter_betrag", "erhoeht_seit", "buchungs_index",
]


@dataclass
class AboKennzahlen:
    fixkosten_pro_monat: float
    abos_pro_monat: float
    abos_pro_jahr: float
    einnahmen_pro_monat: float
    anteil_verplant: float | None  # 0.6 heißt 60 % der Einnahmen; None ohne Einnahmen


# ---------------------------------------------------------------------------
# Bausteine
# ---------------------------------------------------------------------------

def _finde_rhythmus(daten: list[pd.Timestamp]) -> Rhythmus | None:
    """Der Rhythmus, zu dem *alle* Abstände passen – oder None."""
    abstaende = [(spaeter - frueher).days for frueher, spaeter in zip(daten, daten[1:])]
    for rhythmus in RHYTHMEN:
        if all(rhythmus.min_tage <= tage <= rhythmus.max_tage for tage in abstaende):
            return rhythmus
    return None


def _preisstufen(zahlungen: list[tuple[pd.Timestamp, float]]) -> list[list[tuple]]:
    """Teilt (datum, betrag) in Stufen mit ungefähr gleichem Betrag ein."""
    stufen = [[zahlungen[0]]]
    for datum, betrag in zahlungen[1:]:
        basis = stufen[-1][0][1]
        if abs(betrag - basis) <= BETRAGS_TOLERANZ * basis:
            stufen[-1].append((datum, betrag))
        else:
            stufen.append([(datum, betrag)])
    return stufen


def _normalisiere_zweck(text: str) -> str:
    """"Miete 11/2026" und "Miete 12/2026" sollen gleich aussehen: "miete"."""
    return re.sub(r"[^a-zäöüß]+", " ", text.lower()).strip()


def _pruefe_serie(gruppe: pd.DataFrame, name: str, stichtag: pd.Timestamp) -> dict | None:
    """Prüft eine Gruppe von Zahlungen. Ist sie wiederkehrend, kommt eine Zeile zurück."""
    if len(gruppe) < MINDEST_ZAHLUNGEN:
        return None
    gruppe = gruppe.sort_values("datum")
    daten = list(gruppe["datum"])
    rhythmus = _finde_rhythmus(daten)
    if rhythmus is None:
        return None

    zahlungen = list(zip(daten, (-gruppe["betrag"]).round(2)))
    stufen = _preisstufen(zahlungen)
    if any(len(stufe) < 2 for stufe in stufen[:-1]):
        return None  # Betrag schwankt zu stark

    letzte_zahlung, betrag = zahlungen[-1]
    naechste = letzte_zahlung + pd.DateOffset(months=rhythmus.monate)
    gekuendigt = stichtag > naechste + pd.Timedelta(days=rhythmus.kulanz_tage)

    alter_betrag, erhoeht_seit = None, None
    if len(stufen) >= 2 and stufen[-1][-1][1] > stufen[-2][-1][1]:
        alter_betrag = stufen[-2][-1][1]
        erhoeht_seit = stufen[-1][0][0]

    kategorie = gruppe["kategorie"].iloc[-1]
    return {
        "name": name,
        "empfaenger": gruppe["empfaenger"].iloc[-1],
        "kategorie": kategorie,
        "art": FIXKOSTEN if kategorie in FIXKOSTEN_KATEGORIEN else ABOS,
        "rhythmus": rhythmus.name,
        "betrag": betrag,
        "pro_monat": round(betrag / rhythmus.monate, 2),
        "pro_jahr": round(betrag * 12 / rhythmus.monate, 2),
        "zahlungen": len(zahlungen),
        "letzte_zahlung": letzte_zahlung,
        "naechste_zahlung": naechste,
        "gekuendigt": gekuendigt,
        "alter_betrag": alter_betrag,
        "erhoeht_seit": erhoeht_seit,
        "buchungs_index": list(gruppe.index),  # welche Buchungen dazugehören
    }


# ---------------------------------------------------------------------------
# Erkennen und Kennzahlen
# ---------------------------------------------------------------------------

def erkenne_abos(buchungen: pd.DataFrame) -> pd.DataFrame:
    """Eine Zeile pro wiederkehrender Zahlung, teuerste (pro Monat) zuerst.

    Beträge sind positiv. Spalten siehe SPALTEN; "gekuendigt" ist True, wenn die
    erwartete Zahlung ausgeblieben ist, "alter_betrag"/"erhoeht_seit" sind nur bei
    einer Preiserhöhung gefüllt. "buchungs_index" listet die Zeilen der
    Buchungstabelle, die zu dieser Zahlung gehören.
    """
    if buchungen.empty:
        return pd.DataFrame(columns=SPALTEN)
    stichtag = buchungen["datum"].max()
    ausgaben = buchungen[(buchungen["betrag"] < 0) & (buchungen["empfaenger"] != "")]

    zeilen = []
    for empfaenger, gruppe in ausgaben.groupby("empfaenger"):
        zeile = _pruefe_serie(gruppe, empfaenger, stichtag)
        if zeile is not None:
            zeilen.append(zeile)
            continue
        # Mehrere Verträge oder Einkäufe beim selben Empfänger? Nach Zweck aufteilen.
        zwecke = gruppe["verwendungszweck"].map(_normalisiere_zweck)
        if zwecke.nunique() < 2:
            continue
        for _, teil in gruppe.groupby(zwecke):
            zweck = teil.sort_values("datum")["verwendungszweck"].iloc[-1]
            zeile = _pruefe_serie(teil, f"{empfaenger} ({zweck})", stichtag)
            if zeile is not None:
                zeilen.append(zeile)

    tabelle = pd.DataFrame(zeilen, columns=SPALTEN)
    return tabelle.sort_values("pro_monat", ascending=False, ignore_index=True)


def abo_kennzahlen(abos: pd.DataFrame, buchungen: pd.DataFrame) -> AboKennzahlen:
    """Summen für die Kacheln. Möglicherweise gekündigte Zahlungen zählen nicht mit.

    Der Anteil der Einnahmen nutzt die durchschnittlichen Einnahmen pro Monat
    über alle Monate im Kontoauszug.
    """
    aktiv = abos[~abos["gekuendigt"].astype(bool)]
    fix = aktiv.loc[aktiv["art"] == FIXKOSTEN, "pro_monat"].sum()
    abo_monat = aktiv.loc[aktiv["art"] == ABOS, "pro_monat"].sum()
    abo_jahr = aktiv.loc[aktiv["art"] == ABOS, "pro_jahr"].sum()

    uebersicht = kennzahlen.monatsuebersicht(buchungen)
    einnahmen = float(uebersicht["einnahmen"].mean()) if not uebersicht.empty else 0.0
    anteil = float((fix + abo_monat) / einnahmen) if einnahmen > 0 else None
    return AboKennzahlen(
        round(float(fix), 2), round(float(abo_monat), 2), round(float(abo_jahr), 2),
        round(einnahmen, 2), anteil,
    )
