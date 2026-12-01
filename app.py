from pathlib import Path

import pandas as pd
import streamlit as st

from datenimport import lade_csv

DEMO_PFAD = Path(__file__).parent / "demo_daten" / "kontoauszug_demo.csv"


def _euro(wert: float) -> str:
    """1234.5 wird zu 1.234,50 €"""
    text = f"{wert:,.2f}"
    text = text.replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{text} €"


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
    spalte_ein, spalte_aus = st.columns(2)
    spalte_ein.metric("Summe Einnahmen", _euro(einnahmen))
    spalte_aus.metric("Summe Ausgaben", _euro(abs(ausgaben)))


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
    except Exception as fehler:
        st.error(f"Die Datei konnte nicht gelesen werden: {fehler}")
    else:
        st.caption(quelle_text)
        _zeige_ueberblick(buchungen)
        st.subheader("Buchungen")
        st.dataframe(_tabelle_fuer_anzeige(buchungen), hide_index=True, width="stretch")
