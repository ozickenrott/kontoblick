"""Erstellt einen Monatsbericht – ohne KI aus Regeln, optional mit KI formuliert.

Hier steht keine Oberfläche. Ablauf in drei Schritten:

1. berechne_fakten(): Alle Zahlen für den Bericht. Namen von Empfängern oder
   Abos stehen dort NICHT drin, sondern Platzhalter wie "[Abo 1]". Welcher
   Name zu welchem Platzhalter gehört, steht in einer eigenen Tabelle.
2. regel_text() baut daraus einen Fließtext mit Textbausteinen (kostenlos).
   Oder: ki_text() schickt NUR die Fakten an ein günstiges Claude-Modell und
   lässt den Text natürlicher formulieren.
3. ersetze_platzhalter() setzt die echten Namen erst danach lokal ein.
   So verlassen weder Buchungen noch Namen den Rechner.

Dazu kommt pdf_erstellen() für den Download.

Der Text ist einfaches Markdown: "## Überschrift", Absätze, "- Aufzählung"
und **fett**.
"""

import json
import re
from dataclasses import dataclass
from datetime import date
from io import BytesIO

import pandas as pd

import abos
import budgets
import kennzahlen

KI_MODELL = "claude-haiku-5-5"  # günstigstes aktuelles Claude-Modell
KI_MODELL_NAME = "Claude Haiku 5.5"

VERGLEICHS_MONATE = 3

# Auffällige Veränderung einer Kategorie: mindestens so viel Euro UND Prozent.
MIN_DIFFERENZ = 20.0
MIN_PROZENT = 0.15
MAX_VERAENDERUNGEN = 3

# Ungewöhnliche Einzelbuchung: mindestens 3x so hoch wie üblich (Median der
# Kategorie in früheren Monaten) und mindestens 50 € darüber. Es braucht
# mindestens 5 frühere Buchungen, sonst weiß man nicht, was "üblich" ist.
FAKTOR_UNGEWOEHNLICH = 3.0
MIN_UEBER_UEBLICH = 50.0
MIN_VERGLEICHS_BUCHUNGEN = 5
MAX_UNGEWOEHNLICHE = 3

# Einmalige Sonderzahlungen (Weihnachtsgeld, Bonus …) – erkannt an Stichwörtern im
# Verwendungszweck oder als zusätzliche Zahlung eines regelmäßigen Auftraggebers.
SONDERZAHLUNG_STICHWOERTER = {
    "Weihnachtsgeld": ["weihnachtsgeld", "sonderzahlung weihnachten", "weihnachtsgratifikation"],
    "Urlaubsgeld": ["urlaubsgeld"],
    "Bonus": ["bonus", "jahresbonus", "weihnachtsbonus", "leistungsbonus", "prämie", "praemie",
              "jahresprämie", "leistungsprämie", "tantieme", "gratifikation",
              "erfolgsbeteiligung"],
    "Sonderzahlung": ["sonderzahlung", "13. gehalt", "13. monatsgehalt", "inflationsausgleich",
                      "abfindung"],
}
MIN_SONDERZAHLUNG = 100.0   # kleinere Beträge sind keine Nachricht wert
MIN_MONATE_REGELMAESSIG = 3  # so oft muss ein Auftraggeber schon gezahlt haben

ABSCHNITTE = [
    "Kurzfazit", "Auffällige Veränderungen", "Ungewöhnliche Einzelbuchungen",
    "Budgets und Abos", "Spartipp",
]


class KIFehler(Exception):
    """Die KI konnte den Text nicht formulieren (Meldung ist für Menschen gedacht)."""


@dataclass
class Bericht:
    monat: pd.Period
    fakten: dict             # nur Kennzahlen – genau das ginge an die KI
    platzhalter: dict[str, str]  # "[Abo 1]" -> echter Name, bleibt lokal


# ---------------------------------------------------------------------------
# Zahlen schön schreiben
# ---------------------------------------------------------------------------

def euro(wert: float) -> str:
    """1234.5 wird zu 1.234,50 €"""
    text = f"{abs(wert):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{'-' if wert < 0 else ''}{text} €"


def prozent(wert: float, stellen: int = 1) -> str:
    """12.34 (schon in Prozent) wird zu 12,3 %"""
    return f"{wert:.{stellen}f} %".replace(".", ",")


def _r(wert: float) -> float:
    return round(float(wert), 2)


# ---------------------------------------------------------------------------
# 1. Fakten berechnen
# ---------------------------------------------------------------------------

def _monats_kennzahlen(buchungen: pd.DataFrame, monat: pd.Period) -> dict:
    k = kennzahlen.berechne_kennzahlen(kennzahlen.filtere_monat(buchungen, monat))
    return {
        "einnahmen": k.einnahmen, "ausgaben": k.ausgaben, "saldo": k.saldo,
        "sparquote_prozent": None if k.sparquote is None else round(k.sparquote * 100, 1),
    }


def _vergleichsmonate(buchungen: pd.DataFrame, monat: pd.Period) -> list[pd.Period]:
    """Die bis zu 3 Monate direkt vor dem Berichtsmonat, in denen es Buchungen gibt."""
    vorhanden = set(kennzahlen.monate(buchungen))
    return [monat - i for i in range(1, VERGLEICHS_MONATE + 1) if monat - i in vorhanden]


def _durchschnitt(buchungen: pd.DataFrame, monate: list[pd.Period]) -> dict | None:
    if not monate:
        return None
    werte = [_monats_kennzahlen(buchungen, m) for m in monate]
    einnahmen = sum(w["einnahmen"] for w in werte) / len(werte)
    ausgaben = sum(w["ausgaben"] for w in werte) / len(werte)
    return {
        "anzahl_monate": len(werte),
        "einnahmen": _r(einnahmen),
        "ausgaben": _r(ausgaben),
        "sparquote_prozent": round((einnahmen - ausgaben) / einnahmen * 100, 1)
        if einnahmen > 0 else None,
    }


def _ausgaben_pro_kategorie(buchungen: pd.DataFrame, monate: list[pd.Period]) -> pd.Series:
    """Summe der Ausgaben pro Kategorie über die Monate (positiv)."""
    teil = buchungen[
        (buchungen["betrag"] < 0) & buchungen["datum"].dt.to_period("M").isin(monate)
    ]
    return -teil.groupby("kategorie")["betrag"].sum()


def _veraenderungen(
    buchungen: pd.DataFrame, monat: pd.Period, vergleich: list[pd.Period], nur_mehr: bool
) -> list[dict]:
    """Die auffälligsten Kategorien im Vergleich zum Durchschnitt der Vormonate.

    nur_mehr=True (laufender Monat): Nur Kategorien, die schon jetzt über dem
    Schnitt liegen. Dass ein halber Monat weniger hat, ist ja keine Nachricht.
    """
    if not vergleich:
        return []
    jetzt = _ausgaben_pro_kategorie(buchungen, [monat])
    schnitt = _ausgaben_pro_kategorie(buchungen, vergleich) / len(vergleich)

    zeilen = []
    for kategorie in sorted(set(jetzt.index) | set(schnitt.index)):
        betrag = float(jetzt.get(kategorie, 0.0))
        vorher = float(schnitt.get(kategorie, 0.0))
        differenz = betrag - vorher
        if abs(differenz) < MIN_DIFFERENZ or (nur_mehr and differenz < 0):
            continue
        anteil = differenz / vorher if vorher > 0 else None  # None = vorher gar nichts
        if anteil is not None and abs(anteil) < MIN_PROZENT:
            continue
        zeilen.append({
            "kategorie": kategorie,
            "betrag": _r(betrag),
            "durchschnitt_vorher": _r(vorher),
            "differenz": _r(differenz),
            "prozent": None if anteil is None else round(anteil * 100, 1),
        })
    zeilen.sort(key=lambda z: abs(z["differenz"]), reverse=True)
    return zeilen[:MAX_VERAENDERUNGEN]


def _sonderzahlungs_art(text: str) -> str | None:
    """Welche Art Sonderzahlung der Text nennt – oder None."""
    text = text.lower()
    for art, woerter in SONDERZAHLUNG_STICHWOERTER.items():
        if any(re.search(r"(?<![a-zäöüß])" + re.escape(wort), text) for wort in woerter):
            return art
    return None


def erkenne_sonderzahlungen(buchungen: pd.DataFrame, monat: pd.Period) -> pd.DataFrame:
    """Einmalige Geldeingänge im Monat, z. B. Weihnachtsgeld oder ein Bonus.

    Eine Buchung zählt als Sonderzahlung, wenn sie mindestens 100 € bringt und
    1. ihr Verwendungszweck ein Stichwort nennt (Weihnachtsgeld, Bonus, Prämie …) oder
    2. ein Auftraggeber, der schon in mindestens 3 früheren Monaten gezahlt hat
       (z. B. der Arbeitgeber), diesen Monat ein zweites Mal zahlt. Die Zahlung,
       die am wenigsten zum üblichen Betrag passt, ist dann die Sonderzahlung.

    Ergebnis: Spalten art, betrag (Index = Index in buchungen).
    """
    perioden = buchungen["datum"].dt.to_period("M")
    eingaenge = buchungen[(buchungen["betrag"] >= MIN_SONDERZAHLUNG) & (perioden == monat)]
    treffer: dict = {}

    for index, b in eingaenge.iterrows():
        art = _sonderzahlungs_art(f"{b['verwendungszweck']} {b['empfaenger']}")
        if art:
            treffer[index] = art

    frueher = buchungen[(buchungen["betrag"] > 0) & (perioden < monat)]
    for empfaenger, gruppe in eingaenge[eingaenge["empfaenger"] != ""].groupby("empfaenger"):
        rest = gruppe.drop(index=[i for i in gruppe.index if i in treffer])
        alt = frueher[frueher["empfaenger"] == empfaenger]
        if len(rest) < 2 or alt["datum"].dt.to_period("M").nunique() < MIN_MONATE_REGELMAESSIG:
            continue
        ueblich = alt["betrag"].median()
        # Die Zahlung, die am besten zum üblichen Betrag passt, ist die reguläre.
        regulaer = (rest["betrag"] - ueblich).abs().idxmin()
        for index in rest.index.drop(regulaer):
            treffer[index] = "Sonderzahlung"

    return pd.DataFrame(
        {"art": list(treffer.values()), "betrag": buchungen.loc[list(treffer), "betrag"].values},
        index=list(treffer),
    )


def _sonderzahlungs_fakten(buchungen: pd.DataFrame, monat: pd.Period) -> dict | None:
    """Summe der Sonderzahlungen und Kennzahlen, als hätte es sie nicht gegeben."""
    gefunden = erkenne_sonderzahlungen(buchungen, monat)
    if gefunden.empty:
        return None
    k = kennzahlen.berechne_kennzahlen(kennzahlen.filtere_monat(buchungen, monat))
    summe = float(gefunden["betrag"].sum())
    einnahmen_ohne = k.einnahmen - summe
    return {
        "zahlungen": [{"art": a, "betrag": _r(b)} for a, b in zip(gefunden["art"], gefunden["betrag"])],
        "summe": _r(summe),
        "einnahmen_ohne_sonderzahlung": _r(einnahmen_ohne),
        "saldo_ohne_sonderzahlung": _r(k.saldo - summe),
        "sparquote_ohne_sonderzahlung_prozent": (
            round((einnahmen_ohne - k.ausgaben) / einnahmen_ohne * 100, 1)
            if einnahmen_ohne > 0 else None
        ),
    }


def _wiederkehrende_indizes(gefunden: pd.DataFrame) -> set:
    return {i for liste in gefunden["buchungs_index"] for i in liste}


def _ungewoehnliche_buchungen(
    buchungen: pd.DataFrame, monat: pd.Period, wiederkehrend: set, platzhalter: dict
) -> list[dict]:
    """Einzelne Ausgaben, die deutlich über dem Üblichen ihrer Kategorie liegen."""
    perioden = buchungen["datum"].dt.to_period("M")
    ausgaben = buchungen[(buchungen["betrag"] < 0) & ~buchungen.index.isin(list(wiederkehrend))]
    im_monat = ausgaben[perioden[ausgaben.index] == monat]
    frueher = ausgaben[perioden[ausgaben.index] < monat]

    treffer = []
    for index, buchung in im_monat.iterrows():
        vergleich = -frueher.loc[frueher["kategorie"] == buchung["kategorie"], "betrag"]
        if len(vergleich) < MIN_VERGLEICHS_BUCHUNGEN:
            continue
        ueblich = float(vergleich.median())
        betrag = -float(buchung["betrag"])
        if betrag >= FAKTOR_UNGEWOEHNLICH * ueblich and betrag - ueblich >= MIN_UEBER_UEBLICH:
            treffer.append((betrag / ueblich, index, betrag, ueblich))

    ergebnis = []
    for nummer, (faktor, index, betrag, ueblich) in enumerate(
        sorted(treffer, reverse=True)[:MAX_UNGEWOEHNLICHE], start=1
    ):
        buchung = buchungen.loc[index]
        name = f"[Buchung {nummer}]"
        wer = buchung["empfaenger"] or buchung["verwendungszweck"] or "Unbekannt"
        platzhalter[name] = f"{wer} am {buchung['datum']:%d.%m.}"
        ergebnis.append({
            "platzhalter": name,
            "kategorie": buchung["kategorie"],
            "betrag": _r(betrag),
            "ueblich_median": _r(ueblich),
            "faktor": round(faktor, 1),
        })
    return ergebnis


def _abo_warnungen(gefunden: pd.DataFrame, monat: pd.Period, platzhalter: dict) -> list[dict]:
    """Was der Abo-Detektor in diesem Monat Neues entdeckt hat."""
    kulanz = {r.name: r.kulanz_tage for r in abos.RHYTHMEN}
    warnungen = []
    for _, abo in gefunden.iterrows():
        art = None
        if abo["gekuendigt"]:
            entdeckt = pd.Timestamp(abo["naechste_zahlung"]) + pd.Timedelta(
                days=kulanz[abo["rhythmus"]]
            )
            if entdeckt.to_period("M") == monat:
                art = "ausgeblieben"
        elif pd.notna(abo["alter_betrag"]) and pd.Timestamp(abo["erhoeht_seit"]).to_period("M") == monat:
            art = "preiserhoehung"
        if art is None:
            continue
        name = f"[Abo {len(warnungen) + 1}]"
        platzhalter[name] = abo["name"]
        eintrag = {"art": art, "platzhalter": name, "kategorie": abo["kategorie"],
                   "rhythmus": abo["rhythmus"]}
        if art == "preiserhoehung":
            monate_pro_zahlung = 12 * abo["betrag"] / abo["pro_jahr"]
            eintrag |= {
                "alter_betrag": _r(abo["alter_betrag"]),
                "neuer_betrag": _r(abo["betrag"]),
                "mehrkosten_pro_jahr": _r((abo["betrag"] - abo["alter_betrag"]) * 12
                                          / monate_pro_zahlung),
            }
        else:
            eintrag |= {"ersparnis_pro_jahr": _r(abo["pro_jahr"])}
        warnungen.append(eintrag)
    return warnungen


def _budget_fakten(
    buchungen: pd.DataFrame, budget_werte: dict[str, float], monat: pd.Period, heute: date
) -> dict | None:
    stand = budgets.budget_stand(buchungen, budget_werte, monat, heute)
    if stand.empty:
        return None
    z = budgets.zusammenfassung(stand)
    mit_ampel = stand[stand["ampel"] != budgets.FIX]

    def liste(teil: pd.DataFrame) -> list[dict]:
        return [
            {"kategorie": z_["kategorie"], "budget": _r(z_["budget"]),
             "ausgegeben": _r(z_["ausgegeben"]), "prozent": round(z_["anteil"] * 100, 1)}
            for _, z_ in teil.iterrows()
        ]

    return {
        "gesamtbudget": z.gesamtbudget,
        "ausgegeben": z.ausgegeben,
        "ueberschritten": liste(mit_ampel[mit_ampel["ampel"] == budgets.ROT]),
        "knapp": liste(mit_ampel[mit_ampel["ampel"] == budgets.GELB]),
        "fixe_kategorien_ohne_ampel": sorted(stand.loc[stand["ampel"] == budgets.FIX, "kategorie"]),
        "hochrechnung_monatsende": z.hochrechnung,
    }


def _typische_ausgaben(buchungen: pd.DataFrame, monat: pd.Period) -> pd.Series:
    """Pro Kategorie der Median der Monatsausgaben im Berichtsmonat und den 2 Monaten davor.

    Der Median ignoriert einen einzelnen Ausreißer (z. B. einen Urlaub): aus
    0 €, 0 € und 900 € wird 0 € – ein Durchschnitt wären 300 €.
    """
    monate = [monat - i for i in range(VERGLEICHS_MONATE)]
    tabelle = pd.DataFrame({m: _ausgaben_pro_kategorie(buchungen, [m]) for m in monate}).fillna(0)
    return tabelle.median(axis=1) if not tabelle.empty else pd.Series(dtype=float)


def _spartipp(
    budget_werte: dict[str, float], gefunden: pd.DataFrame, buchungen: pd.DataFrame,
    monat: pd.Period, fixe: set, platzhalter: dict,
) -> dict | None:
    """Ein konkreter Tipp – der erste passende aus dieser Reihenfolge:
    1. Kategorie, die typischerweise (Median 3 Monate) über ihrem Budget liegt,
    2. teuerstes aktives Abo,
    3. größte veränderbare Kategorie um 10 % senken.
    Fixe Kategorien (z. B. Miete) sind ausgenommen.
    """
    typisch = _typische_ausgaben(buchungen, monat).drop(labels=list(fixe), errors="ignore")

    ueber = {
        kat: typisch[kat] - budget
        for kat, budget in budget_werte.items()
        if budget and kat in typisch.index and typisch[kat] > budget
    }
    if ueber:
        kategorie = max(ueber, key=ueber.get)
        return {"art": "budget_dauerhaft_ueberschritten", "kategorie": kategorie,
                "typisch_pro_monat": _r(typisch[kategorie]),
                "budget": _r(budget_werte[kategorie]),
                "ersparnis_pro_jahr": _r(ueber[kategorie] * 12)}

    aktiv = gefunden[~gefunden["gekuendigt"].astype(bool) & (gefunden["art"] == abos.ABOS)]
    if not aktiv.empty:
        abo = aktiv.sort_values("pro_jahr", ascending=False).iloc[0]
        name = f"[Abo {sum(k.startswith('[Abo') for k in platzhalter) + 1}]"
        platzhalter[name] = abo["name"]
        return {"art": "teuerstes_abo", "platzhalter": name, "kategorie": abo["kategorie"],
                "kosten_pro_jahr": _r(abo["pro_jahr"])}

    if typisch.empty or typisch.max() <= 0:
        return None
    kategorie = typisch.idxmax()
    return {"art": "zehn_prozent_weniger", "kategorie": kategorie,
            "typisch_pro_monat": _r(typisch.max()),
            "ersparnis_pro_jahr": _r(typisch.max() * 0.1 * 12)}


def berechne_fakten(
    buchungen: pd.DataFrame, monat: pd.Period, budget_werte: dict[str, float], heute: date
) -> Bericht:
    """Alle Zahlen für den Bericht eines Monats.

    buchungen muss alle Monate enthalten (für Vergleiche und den Abo-Detektor).
    Für Abo-Warnungen und ungewöhnliche Buchungen zählt nur, was bis zum Ende
    des Berichtsmonats bekannt war – ein Bericht für März weiß nichts vom Juni.
    """
    bis_monatsende = buchungen[buchungen["datum"].dt.to_period("M") <= monat]
    gefunden = abos.erkenne_abos(bis_monatsende)
    fixe = budgets.fixe_kategorien(buchungen)
    platzhalter: dict[str, str] = {}

    vergleich = _vergleichsmonate(buchungen, monat)
    vormonat = monat - 1
    laeuft = not budgets.ist_vorbei(monat, heute)
    veraenderungen = _veraenderungen(buchungen, monat, vergleich, nur_mehr=laeuft)
    budget = _budget_fakten(buchungen, budget_werte, monat, heute)

    fakten = {
        "monat": kennzahlen.monat_text(monat),
        "monat_laeuft_noch": laeuft,
        "aktuell": _monats_kennzahlen(buchungen, monat),
        "sonderzahlungen": _sonderzahlungs_fakten(buchungen, monat),
        "vormonat": (
            {"monat": kennzahlen.monat_text(vormonat)} | _monats_kennzahlen(buchungen, vormonat)
            if vormonat in vergleich else None
        ),
        "durchschnitt_vormonate": _durchschnitt(buchungen, vergleich),
        "veraenderungen_nach_kategorie": veraenderungen,
        "ungewoehnliche_buchungen": _ungewoehnliche_buchungen(
            bis_monatsende, monat, _wiederkehrende_indizes(gefunden), platzhalter
        ),
        "budget": budget,
        "abo_warnungen": _abo_warnungen(gefunden, monat, platzhalter),
    }
    fakten["spartipp"] = _spartipp(budget_werte, gefunden, buchungen, monat, fixe, platzhalter)
    return Bericht(monat, fakten, platzhalter)


# ---------------------------------------------------------------------------
# 2a. Text aus Regeln und Textbausteinen
# ---------------------------------------------------------------------------

def _richtung(
    jetzt: float, vorher: float, mehr: str, weniger: str, gleich: str = "fast gleich geblieben"
) -> str:
    """z. B. "um 12,3 % gestiegen" oder "fast gleich geblieben"."""
    if vorher == 0:
        return mehr if jetzt > 0 else gleich
    anteil = (jetzt - vorher) / vorher * 100
    if abs(anteil) < 2:
        return gleich
    return f"um {prozent(abs(anteil))} {mehr if anteil > 0 else weniger}"


def _sonderzahlungs_saetze(s: dict | None) -> list[str]:
    """z. B. "Darin steckt eine einmalige Sonderzahlung (Weihnachtsgeld) von 600,00 €." """
    if s is None:
        return []
    arten = list(dict.fromkeys(z["art"] for z in s["zahlungen"]))  # ohne Doppelte
    welche = " und ".join(arten)
    if len(s["zahlungen"]) == 1:
        satz = f"Darin steckt eine einmalige Sonderzahlung ({welche}) von **{euro(s['summe'])}**."
    else:
        satz = (f"Darin stecken {len(s['zahlungen'])} einmalige Sonderzahlungen ({welche}) "
                f"von zusammen **{euro(s['summe'])}**.")
    ohne = s["sparquote_ohne_sonderzahlung_prozent"]
    if ohne is None:
        zweiter = "Ohne sie hättest du keine Einnahmen gehabt."
    elif s["saldo_ohne_sonderzahlung"] >= 0:
        zweiter = f"Ohne sie läge deine Sparquote bei **{prozent(ohne)}**."
    else:
        zweiter = (f"Ohne sie hättest du {euro(-s['saldo_ohne_sonderzahlung'])} mehr ausgegeben "
                   "als eingenommen.")
    return [satz, zweiter]


def _kurzfazit(f: dict) -> list[str]:
    a = f["aktuell"]
    bisher = " bisher" if f["monat_laeuft_noch"] else ""
    saetze = [
        f"Im {f['monat']} hast du{bisher} **{euro(a['einnahmen'])}** eingenommen und "
        f"**{euro(a['ausgaben'])}** ausgegeben."
    ]
    if a["sparquote_prozent"] is None:
        saetze.append(f"Es gab{bisher} keine Einnahmen, der Saldo liegt bei {euro(a['saldo'])}.")
    elif a["saldo"] >= 0:
        saetze.append(f"Übrig bleiben {euro(a['saldo'])} – eine Sparquote von "
                      f"**{prozent(a['sparquote_prozent'])}**.")
    else:
        saetze.append(f"Du hast {euro(-a['saldo'])} mehr ausgegeben als eingenommen.")
    saetze += _sonderzahlungs_saetze(f["sonderzahlungen"])

    if f["monat_laeuft_noch"]:
        hochrechnung = (f["budget"] or {}).get("hochrechnung_monatsende")
        satz = ("Der Monat läuft noch – das ist ein Zwischenstand, deshalb gibt es noch keinen "
                "Vergleich der Summen mit den Vormonaten.")
        if hochrechnung is not None:
            satz += (f" Bei diesem Tempo landen deine Ausgaben in Kategorien mit Budget am "
                     f"Monatsende bei rund {euro(hochrechnung)}.")
        saetze.append(satz)
        return [" ".join(saetze)]

    v = f["vormonat"]
    if v:
        satz = (f"Im Vergleich zum {v['monat']} sind deine Ausgaben "
                f"{_richtung(a['ausgaben'], v['ausgaben'], 'gestiegen', 'gesunken')}, "
                f"die Einnahmen {_richtung(a['einnahmen'], v['einnahmen'], 'gestiegen', 'gesunken')}")
        s = f["sonderzahlungen"]
        plus = a["einnahmen"] - v["einnahmen"]
        if s and plus > 0 and s["summe"] >= plus / 2:
            satz += " – vor allem wegen der Sonderzahlung"
        saetze.append(satz + ".")
    d = f["durchschnitt_vormonate"]
    if d:
        zeitraum = "Vormonat" if d["anzahl_monate"] == 1 else f"letzten {d['anzahl_monate']} Monate"
        satz = (f"Im Schnitt der {zeitraum} hast du {euro(d['einnahmen'])} eingenommen und "
                f"{euro(d['ausgaben'])} ausgegeben")
        if d["sparquote_prozent"] is not None:
            satz += f" (Sparquote {prozent(d['sparquote_prozent'])})"
        satz += (f" – diesen Monat liegen deine Ausgaben also "
                 f"{_richtung(a['ausgaben'], d['ausgaben'], 'darüber', 'darunter', 'etwa im Schnitt')}.")
        saetze.append(satz)
    else:
        saetze.append("Für einen Vergleich fehlen Daten aus früheren Monaten.")
    return [" ".join(saetze)]


def _veraenderungs_text(f: dict) -> list[str]:
    liste = f["veraenderungen_nach_kategorie"]
    if f["durchschnitt_vormonate"] is None:
        return ["Ohne frühere Monate gibt es noch nichts zu vergleichen."]
    if not liste:
        if f["monat_laeuft_noch"]:
            return ["Bisher liegt keine Kategorie deutlich über dem Durchschnitt der Vormonate."]
        return ["Keine Kategorie weicht deutlich vom Durchschnitt der Vormonate ab."]
    zeilen = ["Schon jetzt über dem Durchschnitt eines ganzen Vormonats:"
              if f["monat_laeuft_noch"] else "Verglichen mit dem Durchschnitt der Vormonate:"]
    for v in liste:
        if v["prozent"] is None:
            zeilen.append(f"- **{v['kategorie']}**: {euro(v['betrag'])} – in den Vormonaten "
                          "gab es hier gar keine Ausgaben.")
        elif v["betrag"] == 0:
            zeilen.append(f"- **Keine Ausgaben** für {v['kategorie']} (sonst durchschnittlich "
                          f"{euro(v['durchschnitt_vorher'])})")
        elif v["prozent"] >= 200:
            faktor = v["betrag"] / v["durchschnitt_vorher"]
            zeilen.append(f"- **Etwa {faktor:.0f}-mal so viel** für {v['kategorie']} wie sonst "
                          f"({euro(v['betrag'])} statt durchschnittlich "
                          f"{euro(v['durchschnitt_vorher'])})")
        else:
            wort = "mehr" if v["differenz"] > 0 else "weniger"
            zeilen.append(f"- **{prozent(abs(v['prozent']), 0)} {wort}** für {v['kategorie']} "
                          f"({euro(v['betrag'])} statt durchschnittlich "
                          f"{euro(v['durchschnitt_vorher'])})")
    return zeilen


def _ungewoehnlich_text(f: dict) -> list[str]:
    liste = f["ungewoehnliche_buchungen"]
    if not liste:
        return ["Keine Einzelbuchung fällt aus dem Rahmen."]
    zeilen = []
    for u in liste:
        zeilen.append(f"- {u['platzhalter']}: **{euro(u['betrag'])}** für {u['kategorie']} – "
                      f"etwa {str(u['faktor']).replace('.', ',')}-mal so viel wie üblich "
                      f"(sonst meist {euro(u['ueblich_median'])}).")
    return zeilen


def _budget_abo_text(f: dict) -> list[str]:
    zeilen = []
    b = f["budget"]
    if b is None:
        zeilen.append("Es sind noch keine Budgets festgelegt.")
    else:
        if b["ueberschritten"]:
            teile = [f"{e['kategorie']} ({euro(e['ausgegeben'])} von {euro(e['budget'])}, "
                     f"{prozent(e['prozent'], 0)})" for e in b["ueberschritten"]]
            zeilen.append("**Budget überschritten:** " + "; ".join(teile) + ".")
        else:
            zeilen.append("Alle Budgets wurden eingehalten.")
        if b["knapp"]:
            zeilen.append("Knapp dran (80–100 %): "
                          + ", ".join(e["kategorie"] for e in b["knapp"]) + ".")
        satz = f"Insgesamt hast du {euro(b['ausgegeben'])} von {euro(b['gesamtbudget'])} verbraucht."
        if b["hochrechnung_monatsende"] is not None:
            satz += (f" Bei diesem Tempo landest du am Monatsende bei "
                     f"{euro(b['hochrechnung_monatsende'])}.")
        zeilen.append(satz)

    for w in f["abo_warnungen"]:
        if w["art"] == "preiserhoehung":
            zeilen.append(f"- **Preiserhöhung:** {w['platzhalter']} kostet jetzt "
                          f"{euro(w['neuer_betrag'])} statt {euro(w['alter_betrag'])} – "
                          f"{euro(w['mehrkosten_pro_jahr'])} mehr im Jahr.")
        else:
            zeilen.append(f"- **Zahlung ausgeblieben:** {w['platzhalter']} wurde offenbar "
                          f"gekündigt – das spart {euro(w['ersparnis_pro_jahr'])} im Jahr.")
    if not f["abo_warnungen"]:
        zeilen.append("Der Abo-Detektor hat diesen Monat nichts Neues gemeldet.")
    return zeilen


def _spartipp_text(f: dict) -> list[str]:
    t = f["spartipp"]
    if t is None:
        return ["Diesen Monat gibt es keinen konkreten Spartipp – weiter so!"]
    if t["art"] == "budget_dauerhaft_ueberschritten":
        return [f"Für **{t['kategorie']}** gibst du typischerweise {euro(t['typisch_pro_monat'])} "
                f"im Monat aus, dein Budget sind {euro(t['budget'])}. Schaffst du es, das Budget "
                f"dauerhaft einzuhalten, sparst du rund **{euro(t['ersparnis_pro_jahr'])} im Jahr**."]
    if t["art"] == "teuerstes_abo":
        return [f"Dein teuerstes Abo ist {t['platzhalter']} mit "
                f"**{euro(t['kosten_pro_jahr'])} im Jahr**. Prüfe, ob du es noch "
                "regelmäßig nutzt."]
    return [f"Deine größte veränderbare Ausgabe ist **{t['kategorie']}** mit typischerweise "
            f"{euro(t['typisch_pro_monat'])} im Monat. Schon 10 % weniger sparen rund "
            f"**{euro(t['ersparnis_pro_jahr'])} im Jahr**."]


def regel_text(bericht: Bericht) -> str:
    """Der Bericht als Markdown, nur aus Textbausteinen (mit Platzhaltern)."""
    f = bericht.fakten
    teile = [
        _kurzfazit(f), _veraenderungs_text(f), _ungewoehnlich_text(f),
        _budget_abo_text(f), _spartipp_text(f),
    ]
    bloecke = []
    for titel, zeilen in zip(ABSCHNITTE, teile):
        bloecke.append(f"## {titel}")
        absatz: list[str] = []
        for zeile in zeilen:
            # Leerzeile zwischen Absätzen – nur Aufzählungspunkte stehen direkt untereinander
            if absatz and not (zeile.startswith("- ") and absatz[-1].startswith("- ")):
                absatz.append("")
            absatz.append(zeile)
        bloecke.append("\n".join(absatz))
    return "\n\n".join(bloecke)


def ersetze_platzhalter(text: str, platzhalter: dict[str, str]) -> str:
    """Setzt die echten Namen ein – erst lokal, nach der KI."""
    for name, echt in platzhalter.items():
        text = text.replace(name, f"„{echt}“")
    return text


# ---------------------------------------------------------------------------
# 2b. Text mit KI (optional)
# ---------------------------------------------------------------------------

KI_ANWEISUNG = f"""Du formulierst einen kurzen, persönlichen Monatsbericht zu den Finanzen einer Privatperson.
Du bekommst ausschließlich berechnete Kennzahlen als JSON.

Regeln:
- Schreibe auf Deutsch, in der Du-Form, freundlich und sachlich, ohne Emojis.
- Nutze nur Zahlen, die im JSON stehen. Erfinde nichts dazu und rechne nichts Neues aus.
- Beträge im deutschen Format, z. B. 1.234,56 €; Prozent wie 12,3 %.
- Platzhalter in eckigen Klammern (z. B. [Abo 1], [Buchung 2]) übernimmst du exakt so.
- Gliedere mit genau diesen Überschriften in dieser Reihenfolge, jeweils als Zeile "## Titel":
  {", ".join(ABSCHNITTE)}
- Pro Abschnitt 1–3 Sätze oder eine kurze Aufzählung mit "- ". Insgesamt höchstens 250 Wörter.
- Ist monat_laeuft_noch true, ist alles ein Zwischenstand: vergleiche dann die Summen NICHT mit
  Vormonat oder Durchschnitt, sondern nenne höchstens die Hochrechnung.
- Ist eine Liste leer oder ein Wert null, sag kurz, dass es dazu nichts Auffälliges gibt.
- Fett (**so**) nur für die wichtigsten Zahlen. Keine Titelzeile, keine Einleitung, kein Schlusswort.
- Bedeutung der Felder: veraenderungen_nach_kategorie vergleicht mit dem Durchschnitt der
  Vormonate; sonderzahlungen = einmalige Geldeingänge (z. B. Weihnachtsgeld, Bonus) – ist der
  Wert nicht null, erwähne sie im Kurzfazit und nenne sparquote_ohne_sonderzahlung_prozent;
  faktor = so viel Mal höher als üblich; budget.ueberschritten = über 100 %;
  fixe_kategorien_ohne_ampel bestehen überwiegend aus Fixkosten und sind kein Warnsignal;
  spartipp.art nennt die Art des Tipps; typisch_pro_monat ist der Median der letzten 3 Monate."""


def ki_text(bericht: Bericht, api_schluessel: str) -> str:
    """Lässt Claude den Bericht formulieren. Es gehen NUR bericht.fakten raus.

    Gibt Markdown mit Platzhaltern zurück. Wirft KIFehler mit einer
    verständlichen Meldung, wenn etwas schiefgeht.
    """
    import anthropic  # erst hier laden – ohne KI wird das Paket nicht gebraucht

    client = anthropic.Anthropic(api_key=api_schluessel, timeout=60.0)
    try:
        antwort = client.messages.create(
            model=KI_MODELL,
            max_tokens=4000,
            output_config={"effort": "low"},
            system=KI_ANWEISUNG,
            messages=[{
                "role": "user",
                "content": json.dumps(bericht.fakten, ensure_ascii=False, indent=2),
            }],
        )
    except anthropic.AuthenticationError:
        raise KIFehler("Der API-Schlüssel wurde abgelehnt. Bitte prüfe ihn.") from None
    except anthropic.RateLimitError:
        raise KIFehler("Zu viele Anfragen – bitte in einer Minute noch einmal.") from None
    except anthropic.APIConnectionError:
        raise KIFehler("Keine Verbindung zur KI. Bist du online?") from None
    except anthropic.APIStatusError as fehler:
        raise KIFehler(f"Die KI hat mit Fehler {fehler.status_code} geantwortet.") from None

    if antwort.stop_reason == "refusal":
        raise KIFehler("Die KI hat die Anfrage abgelehnt. Der Regel-Text bleibt aktiv.")
    text = "".join(block.text for block in antwort.content if block.type == "text").strip()
    if not text:
        raise KIFehler("Die KI hat keinen Text geliefert.")
    # Eingerückte Zeilen wären in Markdown ein Code-Block ohne Zeilenumbruch –
    # der Text liefe dann rechts aus dem Bild. Darum Einrückungen entfernen.
    text = "\n".join(zeile.strip() for zeile in text.splitlines())
    # Sicherheitshalber eine Titelzeile ("# ...") entfernen – den Titel setzt die App.
    return re.sub(r"^# .*\n+", "", text)


# ---------------------------------------------------------------------------
# 3. PDF
# ---------------------------------------------------------------------------

def _pdf_zeile(text: str) -> str:
    """Markdown-Zeile -> reportlab-Auszeichnung (nur **fett**)."""
    text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
    # Die eingebaute PDF-Schrift kennt nur westeuropäische Zeichen (z. B. keine Emojis).
    return text.encode("cp1252", "ignore").decode("cp1252")


def pdf_erstellen(titel: str, markdown: str, fusszeile: str) -> bytes:
    """Baut aus dem Markdown-Bericht eine PDF-Datei (A4)."""
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.units import cm
    from reportlab.platypus import ListFlowable, ListItem, Paragraph, SimpleDocTemplate, Spacer

    stile = getSampleStyleSheet()
    text_stil = stile["BodyText"]
    text_stil.fontSize, text_stil.leading = 10.5, 15
    inhalt = [Paragraph(_pdf_zeile(titel), stile["Title"]), Spacer(1, 0.3 * cm)]

    punkte: list = []

    def punkte_abschliessen() -> None:
        if punkte:
            inhalt.append(ListFlowable(
                [ListItem(Paragraph(p, text_stil), leftIndent=12) for p in punkte],
                bulletType="bullet", start="•", leftIndent=12,
            ))
            punkte.clear()

    for zeile in markdown.splitlines():
        zeile = zeile.strip()
        if zeile.startswith("- "):
            punkte.append(_pdf_zeile(zeile[2:]))
            continue
        punkte_abschliessen()
        if not zeile:
            continue
        if zeile.startswith("#"):
            inhalt.append(Paragraph(_pdf_zeile(zeile.lstrip("# ")), stile["Heading2"]))
        else:
            inhalt.append(Paragraph(_pdf_zeile(zeile), text_stil))
    punkte_abschliessen()
    inhalt += [Spacer(1, 0.6 * cm), Paragraph(_pdf_zeile(fusszeile), stile["Italic"])]

    puffer = BytesIO()
    SimpleDocTemplate(
        puffer, pagesize=A4, title=titel,
        leftMargin=2.2 * cm, rightMargin=2.2 * cm, topMargin=2 * cm, bottomMargin=2 * cm,
    ).build(inhalt)
    return puffer.getvalue()
