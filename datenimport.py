"""Liest eine Kontoauszug-CSV ein und macht daraus eine saubere Tabelle."""

import pandas as pd

# So heißen die Spalten nach dem Einlesen, egal wie die Bank sie großschreibt.
ZIELSPALTEN = {
    "buchungstag": "datum",
    "empfänger/auftraggeber": "empfaenger",
    "empfaenger/auftraggeber": "empfaenger",
    "verwendungszweck": "verwendungszweck",
    "betrag": "betrag",
}


def lade_csv(quelle) -> pd.DataFrame:
    """Liest einen Dateipfad oder eine in Streamlit hochgeladene Datei.

    Ergebnis-Spalten: datum (echtes Datum), empfaenger, verwendungszweck,
    betrag (Zahl, Einnahmen positiv, Ausgaben negativ).
    """
    tabelle = _lesen(quelle)
    tabelle.columns = [str(name).strip() for name in tabelle.columns]

    umbenennen = {}
    for name in tabelle.columns:
        schluessel = name.lower()
        if schluessel in ZIELSPALTEN:
            umbenennen[name] = ZIELSPALTEN[schluessel]

    fehlt = [
        ziel
        for ziel in ("datum", "empfaenger", "verwendungszweck", "betrag")
        if ziel not in umbenennen.values()
    ]
    if fehlt:
        raise ValueError(
            "Die CSV braucht die Spalten Buchungstag, Empfänger/Auftraggeber, "
            "Verwendungszweck und Betrag."
        )

    daten = tabelle.rename(columns=umbenennen)
    daten = daten[["datum", "empfaenger", "verwendungszweck", "betrag"]].copy()
    daten["datum"] = pd.to_datetime(daten["datum"].str.strip(), format="%d.%m.%Y")
    daten["empfaenger"] = daten["empfaenger"].fillna("").str.strip()
    daten["verwendungszweck"] = daten["verwendungszweck"].fillna("").str.strip()
    daten["betrag"] = daten["betrag"].map(_betrag_als_zahl)
    daten = daten.sort_values(["datum", "empfaenger"], ascending=[False, True])
    return daten.reset_index(drop=True)


def _lesen(quelle) -> pd.DataFrame:
    """Deutsche Banken speichern oft in UTF-8 oder in Latin-1."""
    try:
        return pd.read_csv(quelle, sep=";", dtype=str, encoding="utf-8-sig")
    except UnicodeDecodeError:
        # Eine hochgeladene Datei muss man erst "zurückspulen", bevor man sie neu liest.
        if hasattr(quelle, "seek"):
            quelle.seek(0)
        return pd.read_csv(quelle, sep=";", dtype=str, encoding="latin-1")


def _betrag_als_zahl(text: str) -> float:
    """Aus '-1.180,50' oder '-1180,50' wird die Zahl -1180.50."""
    bereinigt = str(text).strip().replace(" ", "").replace("€", "")
    if "," in bereinigt:
        bereinigt = bereinigt.replace(".", "").replace(",", ".")
    return round(float(bereinigt), 2)
