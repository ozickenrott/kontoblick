"""Monatliche Budgets pro Ausgaben-Kategorie – mit Ampel und Hochrechnung.

Hier steht nur Rechnen und Speichern, keine Oberfläche. Eingabe ist die
Buchungstabelle aus kategorisierung.kategorisiere() (Spalten datum, empfaenger,
verwendungszweck, betrag, kategorie).

Speicherorte:
- Eigene Budgets:  private_daten/budgets.json (wird nie committet)
- Demo-Budgets:    demo_daten/budgets_demo.json (feste Beispielwerte)
Beide Dateien sehen gleich aus: {"Kategorie": Monatsbudget in Euro}.
Eine Kategorie ohne Eintrag (oder mit 0) hat kein Budget.

Ampel (ausgegeben geteilt durch Budget):
- grün:  unter 80 %
- gelb:  80 % bis einschließlich 100 %
- rot:   über 100 %
- fix:   Kategorien, die überwiegend aus Fixkosten bestehen (z. B. Miete), bekommen
         keine Ampel. Man kann sie kurzfristig nicht beeinflussen, eine rote Ampel
         wäre ein Fehlalarm. "Überwiegend" heißt: mindestens 70 % der Ausgaben der
         Kategorie (über alle Monate) sind erkannte Fixkosten aus abos.py.

Hochrechnung (nur wenn der Monat noch läuft), pro Kategorie:
  wiederkehrende Zahlungen, die schon gebucht sind      (zählen einfach)
+ wiederkehrende Zahlungen, die diesen Monat noch kommen (zählen einfach)
+ übrige Ausgaben ÷ vergangene Tage × Tage im Monat      (nach Tempo)
Wiederkehrende Zahlungen erkennt abos.py. Ohne diese Trennung würde z. B. die
Miete vom 1. so hochgerechnet, als käme sie jeden Tag neu dazu.
"""

import json
import math
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import pandas as pd

import abos
import kennzahlen
from kategorisierung import AUSGABEN, SONSTIGES

ORDNER = Path(__file__).parent
PRIVAT_PFAD = ORDNER / "private_daten" / "budgets.json"
DEMO_PFAD = ORDNER / "demo_daten" / "budgets_demo.json"

GELB_AB = 0.80   # ab 80 % wird es gelb
ROT_UEBER = 1.00  # über 100 % wird es rot

GRUEN, GELB, ROT, FIX = "grün", "gelb", "rot", "fix"
FIX_ANTEIL = 0.70  # ab 70 % Fixkosten gilt eine Kategorie als "fix"

VORSCHLAG_MONATE = 3

SPALTEN = ["kategorie", "budget", "ausgegeben", "anteil", "ampel", "hochrechnung"]


@dataclass
class BudgetZusammenfassung:
    gesamtbudget: float
    ausgegeben: float          # nur in Kategorien mit Budget
    rote_kategorien: int
    kategorien_mit_ampel: int   # ohne die "fixen" Kategorien
    hochrechnung: float | None  # None, wenn der Monat schon vorbei ist


# ---------------------------------------------------------------------------
# Laden und Speichern
# ---------------------------------------------------------------------------

def lade_budgets(pfad: Path) -> dict[str, float]:
    """Liefert {Kategorie: Monatsbudget}. Gibt es die Datei nicht, ist sie leer."""
    if not pfad.exists():
        return {}
    daten = json.loads(pfad.read_text(encoding="utf-8"))
    return {kategorie: float(wert) for kategorie, wert in daten.items() if wert}


def speichere_budgets(budgets: dict[str, float], pfad: Path) -> None:
    """Speichert nur Kategorien mit einem Budget über 0."""
    sauber = {kat: round(float(wert), 2) for kat, wert in budgets.items() if wert and wert > 0}
    pfad.parent.mkdir(parents=True, exist_ok=True)
    pfad.write_text(
        json.dumps(sauber, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def ausgaben_kategorien(standard_regeln: dict) -> list[str]:
    """Alle Kategorien, für die man ein Budget festlegen kann (plus "Sonstiges")."""
    return list(standard_regeln[AUSGABEN]) + [SONSTIGES]


# ---------------------------------------------------------------------------
# Welcher Monat?
# ---------------------------------------------------------------------------

def ist_vorbei(monat: pd.Period, heute: date) -> bool:
    """True, wenn der Monat komplett in der Vergangenheit liegt."""
    return monat < pd.Period(heute, freq="M")


def budget_monat(
    buchungen: pd.DataFrame, monat: pd.Period | None, heute: date
) -> pd.Period | None:
    """Der Monat, für den die Budgets angezeigt werden.

    Ist ein Monat gewählt, ist es dieser. Bei "Alle Monate" (None) ist es der
    letzte vollständige Monat mit Buchungen. Gibt es keinen, der neueste Monat.
    """
    if monat is not None:
        return monat
    alle = kennzahlen.monate(buchungen)  # neuester zuerst
    if not alle:
        return None
    vorbei = [m for m in alle if ist_vorbei(m, heute)]
    return vorbei[0] if vorbei else alle[0]


# ---------------------------------------------------------------------------
# Vorschlag
# ---------------------------------------------------------------------------

def runde_budget(wert: float) -> float:
    """Leicht nach oben runden, damit das Budget etwas Luft hat.

    Unter 100 € auf 5 €, unter 1.000 € auf 10 €, sonst auf 50 €.
    Beispiele: 42,30 → 45 · 297,80 → 300 · 1.273,50 → 1.300
    """
    if wert <= 0:
        return 0.0
    schritt = 5 if wert < 100 else 10 if wert < 1000 else 50
    return float(math.ceil(round(wert, 2) / schritt) * schritt)


def schlage_budgets_vor(
    buchungen: pd.DataFrame, kategorien: list[str], heute: date,
    anzahl_monate: int = VORSCHLAG_MONATE,
) -> dict[str, float]:
    """Pro Kategorie der Durchschnitt der letzten vollständigen Monate, gerundet.

    Ein Monat ohne Ausgaben in einer Kategorie zählt als 0 € mit – sonst würde
    eine seltene Ausgabe (z. B. ein Urlaub) wie eine monatliche aussehen.
    Kategorien ohne Ausgaben bekommen kein Budget.
    """
    alle = kennzahlen.monate(buchungen)  # neuester zuerst
    vorbei = [m for m in alle if ist_vorbei(m, heute)]
    basis = (vorbei or alle)[:anzahl_monate]
    if not basis:
        return {}

    ausgaben = buchungen[
        (buchungen["betrag"] < 0) & buchungen["datum"].dt.to_period("M").isin(basis)
    ]
    summen = -ausgaben.groupby("kategorie")["betrag"].sum()
    vorschlag = {}
    for kategorie in kategorien:
        durchschnitt = float(summen.get(kategorie, 0.0)) / len(basis)
        gerundet = runde_budget(durchschnitt)
        if gerundet > 0:
            vorschlag[kategorie] = gerundet
    return vorschlag


# ---------------------------------------------------------------------------
# Stand im Monat
# ---------------------------------------------------------------------------

def fixe_kategorien(buchungen: pd.DataFrame) -> set[str]:
    """Kategorien, deren Ausgaben zu mindestens 70 % aus erkannten Fixkosten bestehen.

    buchungen sollte alle Monate enthalten, damit die Fixkosten erkannt werden.
    Abos (Streaming usw.) zählen nicht als Fixkosten – die kann man kündigen.
    """
    gefunden = abos.erkenne_abos(buchungen)
    fix = gefunden[gefunden["art"] == abos.FIXKOSTEN]
    fix_index = [i for liste in fix["buchungs_index"] for i in liste]

    ausgaben = buchungen[buchungen["betrag"] < 0]
    gesamt = -ausgaben.groupby("kategorie")["betrag"].sum()
    davon_fix = -ausgaben[ausgaben.index.isin(fix_index)].groupby("kategorie")["betrag"].sum()
    anteil = (davon_fix / gesamt).dropna()
    return set(anteil[anteil >= FIX_ANTEIL].index)


def ampel(anteil: float) -> str:
    if anteil > ROT_UEBER:
        return ROT
    if anteil >= GELB_AB:
        return GELB
    return GRUEN


def hochrechnungen(
    buchungen: pd.DataFrame, monat: pd.Period, heute: date
) -> dict[str, float] | None:
    """{Kategorie: erwartete Ausgaben am Monatsende} – None, wenn der Monat nicht läuft.

    buchungen muss alle Monate enthalten, damit wiederkehrende Zahlungen
    erkannt werden können.
    """
    if pd.Period(heute, freq="M") != monat:
        return None
    wiederkehrend = abos.erkenne_abos(buchungen)
    fest_index = {i for liste in wiederkehrend["buchungs_index"] for i in liste}

    im_monat = kennzahlen.filtere_monat(buchungen, monat)
    ausgaben = im_monat[im_monat["betrag"] < 0]
    ist_fest = ausgaben.index.isin(list(fest_index))
    fest = -ausgaben[ist_fest].groupby("kategorie")["betrag"].sum()
    tempo = -ausgaben[~ist_fest].groupby("kategorie")["betrag"].sum() / heute.day
    variabel = tempo * monat.days_in_month

    # Aktive wiederkehrende Zahlungen, die in diesem Monat noch erwartet werden.
    kommt_noch = wiederkehrend[
        ~wiederkehrend["gekuendigt"].astype(bool)
        & (pd.to_datetime(wiederkehrend["naechste_zahlung"]).dt.to_period("M") == monat)
    ]
    offen = kommt_noch.groupby("kategorie")["betrag"].sum()

    gesamt = fest.add(variabel, fill_value=0).add(offen, fill_value=0)
    return {kat: round(float(wert), 2) for kat, wert in gesamt.items()}


def budget_stand(
    buchungen: pd.DataFrame, budgets: dict[str, float], monat: pd.Period, heute: date
) -> pd.DataFrame:
    """Eine Zeile pro Kategorie mit Budget, die vollste zuerst.

    buchungen muss alle Monate enthalten (für die Hochrechnung).

    Spalten: kategorie, budget, ausgegeben (positiv), anteil (1.0 = 100 %),
    ampel (grün/gelb/rot oder "fix"), hochrechnung (None, wenn der Monat vorbei ist).
    """
    im_monat = kennzahlen.filtere_monat(buchungen, monat)
    summen = -im_monat[im_monat["betrag"] < 0].groupby("kategorie")["betrag"].sum()
    erwartet = hochrechnungen(buchungen, monat, heute)
    fix = fixe_kategorien(buchungen)

    zeilen = []
    for kategorie, budget in budgets.items():
        if not budget or budget <= 0:
            continue
        ausgegeben = round(float(summen.get(kategorie, 0.0)), 2)
        anteil = ausgegeben / budget
        zeilen.append({
            "kategorie": kategorie,
            "budget": float(budget),
            "ausgegeben": ausgegeben,
            "anteil": anteil,
            "ampel": FIX if kategorie in fix else ampel(anteil),
            "hochrechnung": None if erwartet is None else max(
                erwartet.get(kategorie, 0.0), ausgegeben
            ),
        })
    tabelle = pd.DataFrame(zeilen, columns=SPALTEN)
    return tabelle.sort_values("anteil", ascending=False, ignore_index=True)


def ausgaben_ohne_budget(
    buchungen: pd.DataFrame, budgets: dict[str, float], monat: pd.Period
) -> pd.DataFrame:
    """Spalten kategorie, betrag: Ausgaben im Monat in Kategorien ohne Budget."""
    nach_kategorie = kennzahlen.ausgaben_nach_kategorie(kennzahlen.filtere_monat(buchungen, monat))
    ohne = ~nach_kategorie["kategorie"].isin([k for k, b in budgets.items() if b and b > 0])
    return nach_kategorie[ohne & (nach_kategorie["betrag"] > 0)].reset_index(drop=True)


def zusammenfassung(stand: pd.DataFrame) -> BudgetZusammenfassung:
    hochgerechnet = None
    if not stand.empty and stand["hochrechnung"].notna().all():
        hochgerechnet = round(float(stand["hochrechnung"].sum()), 2)
    return BudgetZusammenfassung(
        gesamtbudget=round(float(stand["budget"].sum()), 2),
        ausgegeben=round(float(stand["ausgegeben"].sum()), 2),
        rote_kategorien=int((stand["ampel"] == ROT).sum()),
        kategorien_mit_ampel=int((stand["ampel"] != FIX).sum()),
        hochrechnung=hochgerechnet,
    )
