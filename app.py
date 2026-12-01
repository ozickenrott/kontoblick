from pathlib import Path

import pandas as pd
import streamlit as st

from datenimport import lade_csv
from kategorisierung import (
    SONSTIGES,
    alle_kategorien,
    kategorisiere,
    kategorisierungsquote,
    buchungs_schluessel,
    entferne_einzel_korrektur,
    lade_standard_regeln,
    passt_zum_vorzeichen,
    speichere_eigene_regel,
    speichere_einzel_korrektur,
)

DEMO_PFAD = Path(__file__).parent / "demo_daten" / "kontoauszug_demo.csv"


def _euro(wert: float) -> str:
    """1234.5 wird zu 1.234,50 €"""
    text = f"{wert:,.2f}"
    text = text.replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{text} €"


def _prozent(anteil: float) -> str:
    """0.873 wird zu 87,3 %"""
    return f"{anteil * 100:.1f} %".replace(".", ",")


def _zeige_ueberblick(buchungen: pd.DataFrame) -> None:
    einnahmen = float(buchungen.loc[buchungen["betrag"] > 0, "betrag"].sum())
    ausgaben = float(buchungen.loc[buchungen["betrag"] < 0, "betrag"].sum())
    von = buchungen["datum"].min().strftime("%d.%m.%Y")
    bis = buchungen["datum"].max().strftime("%d.%m.%Y")

    # Zeitraum in zwei Kacheln, damit das Datum nicht abgeschnitten wird.
    spalte_anzahl, spalte_von, spalte_bis = st.columns(3)
    spalte_anzahl.metric("Buchungen", len(buchungen))
    spalte_von.metric("Zeitraum von", von)
    spalte_bis.metric("Zeitraum bis", bis)
    spalte_ein, spalte_aus, spalte_quote = st.columns(3)
    spalte_ein.metric("Summe Einnahmen", _euro(einnahmen))
    spalte_aus.metric("Summe Ausgaben", _euro(abs(ausgaben)))
    spalte_quote.metric(
        "Kategorisierungsquote",
        _prozent(kategorisierungsquote(buchungen)),
        help=f"Anteil der Buchungen, die nicht in „{SONSTIGES}“ gelandet sind.",
    )


def _zeige_buchungen(
    buchungen: pd.DataFrame, kategorien: list[str], standard_regeln: dict
) -> None:
    """Tabelle, in der man die Kategorie per Dropdown ändern kann."""
    anzeige = _tabelle_fuer_anzeige(buchungen)
    # Falls in den eigenen Regeln eine Kategorie steht, die es sonst nicht gibt.
    optionen = kategorien + sorted(set(anzeige["Kategorie"]) - set(kategorien))

    # Die Version im Namen sorgt dafür, dass die Tabelle nach dem Speichern
    # (oder Verwerfen) frisch gezeichnet wird.
    version = st.session_state.get("tabellen_version", 0)
    bearbeitet = st.data_editor(
        anzeige,
        key=f"buchungen_{version}",
        hide_index=True,
        width="stretch",
        disabled=[spalte for spalte in anzeige.columns if spalte != "Kategorie"],
        column_config={
            "Kategorie": st.column_config.SelectboxColumn(
                "Kategorie", options=optionen, required=True
            )
        },
    )
    st.caption(
        "Tipp: Doppelklick auf eine Kategorie, um sie zu ändern. Danach wählst du, ob "
        "die Änderung nur für diese Buchung gilt oder für alle Buchungen des Empfängers."
    )

    geaendert = list(bearbeitet.index[bearbeitet["Kategorie"] != anzeige["Kategorie"]])
    if geaendert:
        _frage_nach_geltungsbereich(buchungen, bearbeitet, geaendert, standard_regeln, version)


def _frage_nach_geltungsbereich(
    buchungen: pd.DataFrame,
    bearbeitet: pd.DataFrame,
    geaendert: list,
    standard_regeln: dict,
    version: int,
) -> None:
    """Zeigt geänderte Buchungen und fragt: nur diese Buchung oder als Regel?"""
    NUR_DIESE = "Nur diese Buchung"
    ALS_REGEL = "Alle Buchungen dieses Empfängers (als Regel)"

    auswahl = {}  # Zeile -> gewählter Geltungsbereich
    with st.container(border=True):
        st.markdown("**Geänderte Kategorien speichern**")
        for zeile in geaendert:
            buchung = buchungen.loc[zeile]
            alt = buchung["kategorie"]
            neu = bearbeitet.at[zeile, "Kategorie"]
            beschreibung = (
                f"{buchung['datum']:%d.%m.%Y} · {buchung['empfaenger'] or '(ohne Empfänger)'} · "
                f"{_euro(buchung['betrag'])}: {alt} → **{neu}**"
            )
            st.markdown(beschreibung)

            if not passt_zum_vorzeichen(neu, buchung["betrag"], standard_regeln):
                richtung = "Geldeingänge" if buchung["betrag"] > 0 else "Ausgaben"
                art = "Einnahme" if buchung["betrag"] > 0 else "Ausgaben"
                st.warning(
                    f"„{neu}“ passt nicht: {richtung} können nur in {art}-Kategorien landen. "
                    "Diese Änderung wird nicht gespeichert."
                )
                continue

            moeglich = [NUR_DIESE, ALS_REGEL] if buchung["empfaenger"] else [NUR_DIESE]
            auswahl[zeile] = st.radio(
                "Gilt für", moeglich, key=f"geltung_{version}_{zeile}", horizontal=True
            )

        spalte_speichern, spalte_verwerfen = st.columns(2)
        speichern = spalte_speichern.button(
            "Speichern", type="primary", disabled=not auswahl, width="stretch"
        )
        verwerfen = spalte_verwerfen.button("Verwerfen", width="stretch")

    if verwerfen:
        st.session_state["tabellen_version"] = version + 1
        st.rerun()
    if not speichern:
        return

    meldungen = []
    for zeile, geltung in auswahl.items():
        buchung = buchungen.loc[zeile]
        kategorie = bearbeitet.at[zeile, "Kategorie"]
        schluessel = buchungs_schluessel(
            buchung["datum"], buchung["empfaenger"], buchung["verwendungszweck"], buchung["betrag"]
        )
        if geltung == ALS_REGEL:
            speichere_eigene_regel(buchung["empfaenger"], kategorie)
            # Eine alte Einzelkorrektur hätte sonst Vorrang vor der neuen Regel.
            entferne_einzel_korrektur(schluessel)
            meldungen.append(f"Neue Regel: „{buchung['empfaenger']}“ → {kategorie}")
        else:
            speichere_einzel_korrektur(schluessel, kategorie)
            meldungen.append(f"Nur diese Buchung: {kategorie}")

    st.session_state["meldungen"] = meldungen
    st.session_state["tabellen_version"] = version + 1
    st.rerun()


def _tabelle_fuer_anzeige(buchungen: pd.DataFrame) -> pd.DataFrame:
    anzeige = buchungen.copy()
    anzeige["datum"] = anzeige["datum"].dt.strftime("%d.%m.%Y")
    anzeige["betrag"] = anzeige["betrag"].map(_euro)
    return anzeige.rename(
        columns={
            "datum": "Buchungstag",
            "empfaenger": "Empfänger/Auftraggeber",
            "verwendungszweck": "Verwendungszweck",
            "betrag": "Betrag",
            "kategorie": "Kategorie",
        }
    )


st.title("Finanz-Dashboard")
st.write("Lade einen Kontoauszug hoch oder schau dir zuerst die Beispieldaten an.")

hochgeladen = st.file_uploader("Kontoauszug hochladen (CSV)", type=["csv"])
if st.button("Mit Demo-Daten ausprobieren"):
    st.session_state["modus"] = "demo"

# Eine neu ausgewählte Datei gewinnt. Der Demo-Knopf bleibt aktiv,
# bis du eine andere Datei auswählst.
datei_id = None
if hochgeladen is not None:
    datei_id = f"{hochgeladen.name}:{hochgeladen.size}"
if datei_id and datei_id != st.session_state.get("letzte_datei"):
    st.session_state["letzte_datei"] = datei_id
    st.session_state["modus"] = "upload"

modus = st.session_state.get("modus")
if modus == "upload" and hochgeladen is not None:
    quelle = hochgeladen
    quelle_text = "Deine hochgeladene Datei"
elif modus == "demo":
    quelle = DEMO_PFAD
    quelle_text = "Demo-Daten"
else:
    quelle = None
    quelle_text = ""

if quelle is None:
    st.info("Noch keine Daten geladen.")
else:
    try:
        buchungen = lade_csv(quelle)
        standard_regeln = lade_standard_regeln()
        buchungen = kategorisiere(buchungen, standard_regeln)
    except Exception as fehler:
        st.error(f"Die Datei konnte nicht gelesen werden: {fehler}")
    else:
        st.caption(quelle_text)
        for meldung in st.session_state.pop("meldungen", []):
            st.toast(meldung)
        _zeige_ueberblick(buchungen)
        st.subheader("Buchungen")
        _zeige_buchungen(buchungen, alle_kategorien(standard_regeln), standard_regeln)
