import hashlib
import json
import os
from datetime import date
from pathlib import Path

import pandas as pd
import streamlit as st

import abos
import bericht
import budgets
import diagramme
import kennzahlen
from farben import farben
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

APP_NAME = "Kontoblick"
APP_ICON = ":material/account_balance_wallet:"
APP_NUTZEN = ("Lade deinen Kontoauszug hoch und sieh in Sekunden, wohin dein Geld fließt – "
              "automatisch sortiert, mit Abos, Budgets und einem Monatsbericht.")
DATENSCHUTZ = "Deine Daten bleiben bei dir und werden nirgends gespeichert."

# Kleine Stil-Ergänzungen, die Streamlit nicht über config.toml anbietet.
CSS = """
<style>
/* Überlange Wörter oder Namen umbrechen statt rechts aus dem Bild laufen.
   "break-word" trennt nur, wenn ein Wort allein nicht in die Zeile passt. */
[data-testid="stMarkdownContainer"], [data-testid="stCaptionContainer"] {
    overflow-wrap: break-word;
    min-width: 0;
}
/* KPI-Werte nicht mit "…" abschneiden, sondern notfalls in die nächste Zeile umbrechen. */
[data-testid="stMetricValue"], [data-testid="stMetricValue"] > div,
[data-testid="stMetricLabel"], [data-testid="stMetricLabel"] * {
    white-space: normal;
    overflow: visible;
    text-overflow: clip;
}
/* Etwas weniger Leerraum oben im Hauptbereich. */
[data-testid="stMainBlockContainer"] { padding-top: 2.5rem; }
</style>
"""


def _euro(wert: float) -> str:
    """1234.5 wird zu 1.234,50 €"""
    text = f"{wert:,.2f}"
    text = text.replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{text} €"


def _prozent(anteil: float) -> str:
    """0.873 wird zu 87,3 %"""
    return f"{anteil * 100:.1f} %".replace(".", ",")


def _euro_differenz(wert: float) -> str:
    """Mit Vorzeichen, z. B. +120,00 € oder -35,50 €."""
    return ("+" if wert >= 0 else "-") + _euro(abs(wert))


def _waehle_zeitraum(buchungen: pd.DataFrame) -> pd.Period | None:
    """Auswahlfeld in der Seitenleiste: ein Monat oder alle Monate (None)."""
    optionen = [None] + kennzahlen.monate(buchungen)
    return st.sidebar.selectbox(
        "Zeitraum",
        optionen,
        format_func=lambda m: "Alle Monate" if m is None else kennzahlen.monat_text(m),
        key="zeitraum",
    )


def _kpi_kachel(
    spalte, titel: str, wert: str, differenz: float | None, differenz_text: str | None,
    weniger_ist_besser: bool = False, hilfe: str | None = None,
) -> None:
    """Eine KPI-Kachel. Grün = besser als im Vormonat, rot = schlechter, grau = gleich."""
    if differenz is None:
        spalte.metric(titel, wert, help=hilfe)
        return
    if round(differenz, 2) == 0:
        farbe, pfeil = "off", "off"
    else:
        # "inverse" färbt einen Rückgang grün – richtig für Ausgaben.
        farbe, pfeil = ("inverse" if weniger_ist_besser else "normal"), "auto"
    spalte.metric(
        titel, wert, differenz_text, delta_color=farbe, delta_arrow=pfeil,
        delta_description="zum Vormonat", help=hilfe,
    )


def _zeige_kpis(buchungen: pd.DataFrame, monat: pd.Period | None) -> None:
    """Einnahmen, Ausgaben, Saldo, Sparquote – mit Veränderung zum Vormonat."""
    jetzt, vorher = kennzahlen.kennzahlen_mit_vormonat(buchungen, monat)

    def euro_kachel(spalte, titel: str, feld: str, weniger_ist_besser: bool = False) -> None:
        differenz = None if vorher is None else getattr(jetzt, feld) - getattr(vorher, feld)
        text = None if differenz is None else _euro_differenz(differenz)
        _kpi_kachel(spalte, titel, _euro(getattr(jetzt, feld)), differenz, text, weniger_ist_besser)

    spalten = st.columns(4)
    euro_kachel(spalten[0], "Einnahmen", "einnahmen")
    euro_kachel(spalten[1], "Ausgaben", "ausgaben", weniger_ist_besser=True)
    euro_kachel(spalten[2], "Saldo", "saldo")

    punkte = None
    if vorher is not None and jetzt.sparquote is not None and vorher.sparquote is not None:
        punkte = (jetzt.sparquote - vorher.sparquote) * 100
    _kpi_kachel(
        spalten[3], "Sparquote",
        "–" if jetzt.sparquote is None else _prozent(jetzt.sparquote),
        punkte,
        None if punkte is None else f"{punkte:+.1f} Pp.".replace(".", ",", 1),
        hilfe="Saldo geteilt durch Einnahmen. Die Veränderung steht in Prozentpunkten (Pp.).",
    )

    if monat is None:
        st.caption("Für „Alle Monate“ gibt es keinen Vergleich zum Vormonat.")
    elif vorher is None:
        st.caption("Für den ersten Monat gibt es keinen Vormonat zum Vergleichen.")


def _zeige_uebersicht(
    alle_buchungen: pd.DataFrame, monat: pd.Period | None
) -> None:
    """Reiter "Übersicht": KPI-Leiste und Diagramme."""
    design = st.context.theme.type or "light"
    im_zeitraum = kennzahlen.filtere_monat(alle_buchungen, monat)

    _zeige_kpis(alle_buchungen, monat)

    links, rechts = st.columns(2)
    nach_kategorie = kennzahlen.ausgaben_nach_kategorie(im_zeitraum)
    top = kennzahlen.top_empfaenger(im_zeitraum, 10)
    with links:
        if nach_kategorie.empty:
            st.info("Keine Ausgaben in diesem Zeitraum.")
        else:
            st.plotly_chart(diagramme.ausgaben_nach_kategorie(nach_kategorie, design),
                            config=diagramme.KONFIG)
            with st.expander("Als Tabelle"):
                st.dataframe(
                    nach_kategorie.rename(columns={"kategorie": "Kategorie", "betrag": "Ausgaben"}),
                    hide_index=True,
                    column_config={"Ausgaben": st.column_config.NumberColumn(format="euro")},
                )
    with rechts:
        if not top.empty:
            st.plotly_chart(diagramme.top_empfaenger(top, design), config=diagramme.KONFIG)
            with st.expander("Als Tabelle"):
                st.dataframe(
                    top.rename(columns={
                        "empfaenger": "Empfänger", "betrag": "Ausgaben", "buchungen": "Buchungen"
                    }),
                    hide_index=True,
                    column_config={"Ausgaben": st.column_config.NumberColumn(format="euro")},
                )

    # Der Monatsverlauf zeigt immer alle Monate; der gewählte ist hinterlegt.
    uebersicht = kennzahlen.monatsuebersicht(alle_buchungen)
    st.plotly_chart(diagramme.einnahmen_ausgaben_pro_monat(uebersicht, monat, design),
                    config=diagramme.KONFIG)
    with st.expander("Als Tabelle"):
        tabelle = uebersicht.assign(
            monat=uebersicht["monat"].map(kennzahlen.monat_text),
            sparquote=uebersicht["sparquote"] * 100,
        )
        st.dataframe(
            tabelle.rename(columns={
                "monat": "Monat", "einnahmen": "Einnahmen", "ausgaben": "Ausgaben",
                "saldo": "Saldo", "sparquote": "Sparquote",
            }),
            hide_index=True,
            column_config={
                spalte: st.column_config.NumberColumn(format="euro")
                for spalte in ("Einnahmen", "Ausgaben", "Saldo")
            } | {"Sparquote": st.column_config.NumberColumn(format="%.1f %%")},
        )


def _datum(wert) -> str:
    return pd.Timestamp(wert).strftime("%d.%m.%Y")


def _zeige_abo_tabelle(titel: str, tabelle: pd.DataFrame) -> None:
    """Tabelle für aktive Fixkosten oder Abos."""
    st.subheader(titel)
    if tabelle.empty:
        st.info(f"Keine {titel} erkannt.")
        return
    anzeige = pd.DataFrame({
        "Name": tabelle["name"],
        "Kategorie": tabelle["kategorie"],
        "Rhythmus": tabelle["rhythmus"],
        "Aktueller Betrag": tabelle["betrag"],
        "Pro Monat": tabelle["pro_monat"],
        "Kosten pro Jahr": tabelle["pro_jahr"],
        "Letzte Zahlung": tabelle["letzte_zahlung"],
        "Nächste erwartete Zahlung": tabelle["naechste_zahlung"],
    })
    euro = st.column_config.NumberColumn(format="euro")
    datum = st.column_config.DateColumn(format="DD.MM.YYYY")
    st.dataframe(
        anzeige,
        hide_index=True,
        width="stretch",
        column_config={
            "Aktueller Betrag": euro, "Pro Monat": euro, "Kosten pro Jahr": euro,
            "Letzte Zahlung": datum, "Nächste erwartete Zahlung": datum,
        },
    )


def _zeige_beendete_abos(beendet: pd.DataFrame) -> None:
    """Eingeklappter Bereich für Zahlungen, die ausgeblieben sind."""
    if beendet.empty:
        return
    ersparnis = beendet["pro_jahr"].sum()
    with st.expander(f"Beendete Abos ({len(beendet)}) – Ersparnis {_euro(ersparnis)} pro Jahr"):
        st.caption(
            "Hier landen wiederkehrende Zahlungen, deren nächste Zahlung ausgeblieben ist – "
            "wahrscheinlich gekündigt. Sie zählen in keiner Summe und keiner Kennzahl mit."
        )
        anzeige = pd.DataFrame({
            "Name": beendet["name"],
            "Kategorie": beendet["kategorie"],
            "Art": beendet["art"],
            "Rhythmus": beendet["rhythmus"],
            "Letzter Betrag": beendet["betrag"],
            "Ersparnis pro Jahr": beendet["pro_jahr"],
            "Letzte Zahlung": beendet["letzte_zahlung"],
            "Ausgeblieben seit": beendet["naechste_zahlung"],
        })
        euro = st.column_config.NumberColumn(format="euro")
        datum = st.column_config.DateColumn(format="DD.MM.YYYY")
        st.dataframe(
            anzeige, hide_index=True, width="stretch",
            column_config={
                "Letzter Betrag": euro, "Ersparnis pro Jahr": euro,
                "Letzte Zahlung": datum, "Ausgeblieben seit": datum,
            },
        )


def _zeige_abos(buchungen: pd.DataFrame) -> None:
    """Reiter "Abos & Fixkosten": Kacheln, Warnungen und zwei Tabellen."""
    st.caption(
        "Wiederkehrende Zahlungen werden automatisch erkannt: gleicher Empfänger, mindestens "
        "3 Zahlungen, regelmäßiger Abstand (monatlich, vierteljährlich oder jährlich) und "
        "ungefähr gleicher Betrag (±10 %). Dieser Reiter nutzt immer alle Monate, "
        "unabhängig vom Zeitraumfilter."
    )
    gefunden = abos.erkenne_abos(buchungen)
    if gefunden.empty:
        st.info("Keine wiederkehrenden Zahlungen gefunden.")
        return

    k = abos.abo_kennzahlen(gefunden, buchungen)
    spalten = st.columns(4)
    spalten[0].metric("Fixkosten pro Monat", _euro(k.fixkosten_pro_monat),
                      help="Miete, Strom, Versicherungen, Handy, Nahverkehr – umgerechnet auf einen Monat. "
                           "Möglicherweise gekündigte Zahlungen zählen nicht mit.")
    spalten[1].metric("Abos pro Monat", _euro(k.abos_pro_monat),
                      help="Streaming, Fitnessstudio, Software usw. – umgerechnet auf einen Monat. "
                           "Möglicherweise gekündigte Abos zählen nicht mit.")
    spalten[2].metric("Abo-Kosten pro Jahr", _euro(k.abos_pro_jahr),
                      help="Aktive Abos zum aktuellen Preis, hochgerechnet auf 12 Monate. "
                           "Möglicherweise gekündigte Abos zählen nicht mit.")
    spalten[3].metric(
        "Fest verplant",
        "–" if k.anteil_verplant is None else _prozent(k.anteil_verplant),
        help=f"Fixkosten und Abos pro Monat geteilt durch die durchschnittlichen Einnahmen "
             f"pro Monat ({_euro(k.einnahmen_pro_monat)}). Möglicherweise gekündigte "
             "Zahlungen zählen nicht mit.",
    )

    aktiv = gefunden[~gefunden["gekuendigt"].astype(bool)]
    beendet = gefunden[gefunden["gekuendigt"].astype(bool)]

    # Preiserhöhungen nur bei aktiven Abos – bei beendeten ist das egal.
    for _, abo in aktiv[aktiv["alter_betrag"].notna()].iterrows():
        plus = abo["betrag"] / abo["alter_betrag"] - 1
        st.warning(
            f"**Preiserhöhung erkannt:** {abo['name']} kostet seit {_datum(abo['erhoeht_seit'])} "
            f"{_euro(abo['betrag'])} statt {_euro(abo['alter_betrag'])} (+{_prozent(plus)}).",
            icon="📈",
        )
    for _, abo in beendet.iterrows():
        st.info(
            f"**Möglicherweise gekündigt:** {abo['name']} – die Zahlung um den "
            f"{_datum(abo['naechste_zahlung'])} ist ausgeblieben "
            f"(letzte Zahlung am {_datum(abo['letzte_zahlung'])}, {_euro(abo['betrag'])}). "
            "Details unter „Beendete Abos“.",
            icon="❓",
        )

    _zeige_abo_tabelle(abos.FIXKOSTEN, aktiv[aktiv["art"] == abos.FIXKOSTEN])
    _zeige_abo_tabelle(abos.ABOS, aktiv[aktiv["art"] == abos.ABOS])
    _zeige_beendete_abos(beendet)


# ---------------------------------------------------------------------------
# Reiter "Budgets"
# ---------------------------------------------------------------------------

# Ampel: Farbe aus dem gemeinsamen Farbschema (farben.py) plus Symbol,
# damit die Bedeutung nicht nur an der Farbe hängt.
AMPEL = {
    budgets.GRUEN: ("gut", "🟢"),
    budgets.GELB: ("warnung", "🟡"),
    budgets.ROT: ("schlecht", "🔴"),
    budgets.FIX: ("neutral", "⚪"),
}


def _aktuelle_budgets(modus: str) -> dict[str, float]:
    """Budgets für Demo oder eigene Daten – einmal geladen, dann aus dem Sitzungsspeicher."""
    schluessel = f"budgets_{modus}"
    if schluessel not in st.session_state:
        pfad = budgets.DEMO_PFAD if modus == "demo" else budgets.PRIVAT_PFAD
        st.session_state[schluessel] = budgets.lade_budgets(pfad)
    return st.session_state[schluessel]


def _budget_zeile(zeile) -> None:
    """Kategorie, farbiger Fortschrittsbalken und Beträge in einer Zeile."""
    farb_name, symbol = AMPEL[zeile["ampel"]]
    farbe = farben(st.context.theme.type)[farb_name]
    breite = min(zeile["anteil"], 1.0) * 100
    balken = (
        '<div style="background:rgba(128,128,128,0.2);border-radius:6px;height:14px;'
        'overflow:hidden">'
        f'<div style="width:{breite:.1f}%;background:{farbe};height:100%;border-radius:6px">'
        "</div></div>"
    )
    links, mitte, rechts = st.columns([2, 5, 3], vertical_alignment="center")
    fix = zeile["ampel"] == budgets.FIX
    links.markdown(
        f"{symbol} **{zeile['kategorie']}**" + (" · fix" if fix else ""),
        help="Besteht überwiegend aus Fixkosten (z. B. Miete) und hat deshalb keine Ampel – "
             "kurzfristig kann man sie nicht beeinflussen." if fix else None,
    )
    mitte.markdown(balken, unsafe_allow_html=True)
    rechts.markdown(
        f"{_euro(zeile['ausgegeben'])} / {_euro(zeile['budget'])} · **{_prozent(zeile['anteil'])}**"
    )
    if pd.notna(zeile["hochrechnung"]):
        text = f"Bei diesem Tempo landest du am Monatsende bei {_euro(zeile['hochrechnung'])}"
        if zeile["hochrechnung"] > zeile["budget"]:
            text += f" – {_euro(zeile['hochrechnung'] - zeile['budget'])} über dem Budget."
        mitte.caption(text)


def _zeige_budgets(
    buchungen: pd.DataFrame, monat: pd.Period | None, kategorien: list[str], modus: str
) -> None:
    """Reiter "Budgets": Zusammenfassung, Ampel-Balken und Budgets bearbeiten."""
    heute = date.today()
    aktuelle = _aktuelle_budgets(modus)
    anzeige_monat = budgets.budget_monat(buchungen, monat, heute)
    if anzeige_monat is None:
        st.info("Keine Buchungen vorhanden.")
        return

    laeuft = not budgets.ist_vorbei(anzeige_monat, heute)
    st.subheader(
        f"Budgets für {kennzahlen.monat_text(anzeige_monat)}" + (" (läuft noch)" if laeuft else "")
    )
    hinweis = "Bei „Alle Monate“ siehst du den letzten vollständigen Monat. " if monat is None else ""
    st.caption(f"{hinweis}Ampel: 🟢 unter 80 % · 🟡 80–100 % · 🔴 über 100 % des Budgets · "
               "⚪ fix = überwiegend Fixkosten, ohne Ampel")

    stand = budgets.budget_stand(buchungen, aktuelle, anzeige_monat, heute)
    if stand.empty:
        st.info("Noch keine Budgets festgelegt. Lege sie unten fest oder lass sie dir vorschlagen.")
    else:
        z = budgets.zusammenfassung(stand)
        spalten = st.columns(4)
        spalten[0].metric("Gesamtbudget", _euro(z.gesamtbudget),
                          help="Summe aller Monatsbudgets.")
        spalten[1].metric(
            "Bisher ausgegeben", _euro(z.ausgegeben),
            help=f"Ausgaben in Kategorien mit Budget – {_prozent(z.ausgegeben / z.gesamtbudget)} "
                 "des Gesamtbudgets.",
        )
        spalten[2].metric("Kategorien im roten Bereich",
                          f"{z.rote_kategorien} von {z.kategorien_mit_ampel}",
                          help="Kategorien mit überwiegend Fixkosten (grau, „fix“) zählen "
                               "hier nicht mit.")
        if z.hochrechnung is not None:
            spalten[3].metric(
                "Hochrechnung Monatsende", _euro(z.hochrechnung),
                help="Bisheriges Tempo auf den ganzen Monat hochgerechnet.",
            )
        else:
            spalten[3].metric("Übrig", _euro(z.gesamtbudget - z.ausgegeben),
                              help="Gesamtbudget minus Ausgaben. Negativ heißt: überzogen.")

        for _, zeile in stand.iterrows():
            _budget_zeile(zeile)

        ohne = budgets.ausgaben_ohne_budget(buchungen, aktuelle, anzeige_monat)
        if not ohne.empty:
            liste = ", ".join(f"{k} ({_euro(b)})" for k, b in zip(ohne["kategorie"], ohne["betrag"]))
            st.caption(f"Ausgaben ohne Budget: {liste}")

    _budgets_bearbeiten(buchungen, kategorien, aktuelle, modus, offen=stand.empty)


def _budgets_bearbeiten(
    buchungen: pd.DataFrame, kategorien: list[str], aktuelle: dict[str, float],
    modus: str, offen: bool,
) -> None:
    """Tabelle zum Festlegen der Budgets, mit Vorschlag-Knopf."""
    version = st.session_state.get("budget_version", 0)
    entwurf_schluessel = f"budget_entwurf_{modus}"

    with st.expander("Budgets festlegen", expanded=offen or entwurf_schluessel in st.session_state):
        if modus == "demo":
            st.caption("Demo-Modus: Änderungen gelten nur bis zum Neuladen der Seite. "
                       "Die Demo-Budgets bleiben unverändert.")
        else:
            st.caption("Deine Budgets werden in `private_daten/budgets.json` gespeichert.")

        if st.button("Budgets vorschlagen",
                     help="Durchschnitt der letzten 3 vollständigen Monate, leicht aufgerundet."):
            st.session_state[entwurf_schluessel] = budgets.schlage_budgets_vor(
                buchungen, kategorien, date.today()
            )
            st.session_state["budget_version"] = version + 1
            st.rerun()

        entwurf = st.session_state.get(entwurf_schluessel)
        basis = entwurf if entwurf is not None else aktuelle
        if entwurf is not None:
            st.info("Vorschlag eingetragen. Prüfe die Werte und klicke auf „Speichern“.")

        # Eigene Kategorien aus alten Budgets nicht verlieren.
        alle = kategorien + sorted(set(basis) - set(kategorien))
        tabelle = pd.DataFrame({
            "Kategorie": alle,
            "Monatsbudget": [basis.get(k) for k in alle],
        })
        bearbeitet = st.data_editor(
            tabelle,
            key=f"budget_editor_{modus}_{version}",
            hide_index=True,
            disabled=["Kategorie"],
            column_config={
                "Monatsbudget": st.column_config.NumberColumn(
                    format="euro", min_value=0, step=5,
                    help="Leer lassen oder 0 = kein Budget für diese Kategorie.",
                )
            },
        )

        spalte_speichern, spalte_verwerfen = st.columns(2)
        speichern = spalte_speichern.button("Speichern", type="primary", width="stretch",
                                            key="budget_speichern")
        verwerfen = spalte_verwerfen.button("Verwerfen", width="stretch", key="budget_verwerfen")

    if verwerfen:
        st.session_state.pop(entwurf_schluessel, None)
        st.session_state["budget_version"] = version + 1
        st.rerun()
    if speichern:
        neu = {
            kategorie: float(wert)
            for kategorie, wert in zip(bearbeitet["Kategorie"], bearbeitet["Monatsbudget"])
            if pd.notna(wert) and wert > 0
        }
        st.session_state[f"budgets_{modus}"] = neu
        if modus != "demo":
            budgets.speichere_budgets(neu, budgets.PRIVAT_PFAD)
        st.session_state.pop(entwurf_schluessel, None)
        st.session_state["budget_version"] = version + 1
        st.session_state["meldungen"] = [
            "Budgets gespeichert" if modus != "demo" else "Budgets übernommen (nur für diese Sitzung)"
        ]
        st.rerun()


# ---------------------------------------------------------------------------
# Reiter "Monatsbericht"
# ---------------------------------------------------------------------------

def _api_schluessel() -> str | None:
    """Anthropic-Schlüssel aus .streamlit/secrets.toml oder der Umgebungsvariable.

    Der Schlüssel steht nie im Code. Fehlt er, läuft alles ohne KI weiter.
    """
    try:
        schluessel = st.secrets.get("ANTHROPIC_API_KEY")
    except Exception:  # keine secrets.toml vorhanden – das ist der Normalfall
        schluessel = None
    return schluessel or os.environ.get("ANTHROPIC_API_KEY") or None


def _zeige_bericht(buchungen: pd.DataFrame, monat: pd.Period | None, modus: str) -> None:
    """Reiter "Monatsbericht": Fließtext, optional mit KI formuliert, als PDF."""
    heute = date.today()
    berichts_monat = budgets.budget_monat(buchungen, monat, heute)
    if berichts_monat is None:
        st.info("Keine Buchungen vorhanden.")
        return

    b = bericht.berechne_fakten(buchungen, berichts_monat, _aktuelle_budgets(modus), heute)
    # Der KI-Text gehört zu genau diesen Fakten. Ändern sich Budgets oder Monat,
    # passt er nicht mehr und wird nicht mehr angezeigt.
    fakten_json = json.dumps(b.fakten, ensure_ascii=False, sort_keys=True)
    ki_schluessel = "ki_bericht_" + hashlib.sha256(fakten_json.encode()).hexdigest()[:16]

    titel = f"Monatsbericht {kennzahlen.monat_text(berichts_monat)}"
    st.subheader(titel)
    if monat is None:
        st.caption("Bei „Alle Monate“ siehst du den Bericht für den letzten vollständigen Monat.")

    schluessel = _api_schluessel()
    ki_text = st.session_state.get(ki_schluessel)
    # Knöpfe nebeneinander, jeder so breit wie sein Text; bei wenig Platz rutschen sie untereinander.
    knoepfe = st.container(horizontal=True)
    if schluessel is None:
        st.caption(
            "Optional: Mit einem Anthropic-API-Schlüssel kann eine KI den Text natürlicher "
            "formulieren. Ohne Schlüssel erstellt die App den Bericht kostenlos aus Regeln – "
            "es fehlt nichts."
        )
    elif ki_text is None:
        if knoepfe.button(
            "Mit KI formulieren", type="primary", icon=":material/auto_awesome:",
            help=f"Schickt nur die berechneten Kennzahlen an {bericht.KI_MODELL_NAME} – "
                 "keine Buchungen, keine Namen.",
        ):
            with st.spinner("Die KI formuliert den Bericht …"):
                try:
                    st.session_state[ki_schluessel] = bericht.ki_text(b, schluessel)
                    st.rerun()
                except bericht.KIFehler as fehler:
                    st.error(str(fehler))
    else:
        if knoepfe.button("Regel-Version zeigen"):
            del st.session_state[ki_schluessel]
            st.rerun()

    text = ki_text if ki_text is not None else bericht.regel_text(b)
    text = bericht.ersetze_platzhalter(text, b.platzhalter)
    herkunft = (f"von KI formuliert ({bericht.KI_MODELL_NAME}) aus den berechneten Kennzahlen"
                if ki_text is not None else "automatisch aus Regeln erstellt")

    with st.container(border=True):
        # Im Bericht stehen "##"-Überschriften; in der App kleiner darstellen.
        st.markdown(text.replace("## ", "#### "))
        st.caption(f"Erstellt am {heute:%d.%m.%Y} – {herkunft}.")

    knoepfe.download_button(
        "Bericht als PDF herunterladen",
        icon=":material/download:",
        data=bericht.pdf_erstellen(titel, text, f"Erstellt am {heute:%d.%m.%Y} – {herkunft}."),
        file_name=f"monatsbericht_{berichts_monat}.pdf",
        mime="application/pdf",
    )

    with st.expander("Welche Daten würden an die KI gehen?"):
        st.caption(
            "Genau diese Kennzahlen – sonst nichts. Namen von Empfängern und Abos sind durch "
            "Platzhalter wie „[Abo 1]“ ersetzt; die echten Namen setzt die App erst danach "
            "auf deinem Rechner ein."
        )
        st.code(json.dumps(b.fakten, ensure_ascii=False, indent=2), language="json",
                wrap_lines=True, height=300)


def _zeige_buchungs_kopf(buchungen: pd.DataFrame) -> None:
    """Kleine Kacheln über der Buchungstabelle."""
    von = buchungen["datum"].min().strftime("%d.%m.%Y")
    bis = buchungen["datum"].max().strftime("%d.%m.%Y")
    # Zeitraum in zwei Kacheln, damit das Datum nicht abgeschnitten wird.
    spalten = st.columns(4)
    spalten[0].metric("Buchungen", len(buchungen))
    spalten[1].metric("Zeitraum von", von)
    spalten[2].metric("Zeitraum bis", bis)
    spalten[3].metric(
        "Kategorisiert",
        _prozent(kategorisierungsquote(buchungen)),
        help=f"Kategorisierungsquote: Anteil der Buchungen, die nicht in „{SONSTIGES}“ "
             "gelandet sind.",
    )


def _zeige_buchungen(
    buchungen: pd.DataFrame, kategorien: list[str], standard_regeln: dict, zeitraum: str
) -> None:
    """Tabelle, in der man die Kategorie per Dropdown ändern kann."""
    anzeige = _tabelle_fuer_anzeige(buchungen)
    # Falls in den eigenen Regeln eine Kategorie steht, die es sonst nicht gibt.
    optionen = kategorien + sorted(set(anzeige["Kategorie"]) - set(kategorien))

    # Die Version im Namen sorgt dafür, dass die Tabelle nach dem Verwerfen
    # frisch gezeichnet wird. Der Zeitraum steht mit im Namen, damit eine offene
    # Änderung beim Wechsel des Monats nicht in einer anderen Zeile landet.
    version = st.session_state.get("tabellen_version", 0)
    tabellen_name = f"buchungen_{version}_{zeitraum}"

    # Nach dem Speichern bleibt es dieselbe Tabelle – so springt sie nicht nach oben.
    # Sie merkt sich die gespeicherten Änderungen weiter. Passen die nicht mehr zu
    # den Daten (z. B. weil eine neue Regel dieselbe Zeile geändert hat), wird die
    # Tabelle ausnahmsweise doch frisch gezeichnet.
    gespeichert = st.session_state.setdefault("gespeicherte_zeilen", {}).get(tabellen_name, {})
    if any(
        zeile not in anzeige.index or anzeige.at[zeile, "Kategorie"] != kategorie
        for zeile, kategorie in gespeichert.items()
    ):
        st.session_state["tabellen_version"] = version + 1
        st.rerun()

    bearbeitet = st.data_editor(
        anzeige,
        key=tabellen_name,
        hide_index=True,
        width="stretch",
        # Die änderbare Kategorie steht weit vorne, damit man sie auch in schmalen
        # Fenstern ohne seitliches Scrollen sieht. Der lange Verwendungszweck kommt zuletzt.
        column_order=["Buchungstag", "Empfänger/Auftraggeber", "Betrag", "Kategorie",
                      "Verwendungszweck"],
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
        _frage_nach_geltungsbereich(
            buchungen, bearbeitet, geaendert, standard_regeln, version, tabellen_name
        )


def _frage_nach_geltungsbereich(
    buchungen: pd.DataFrame,
    bearbeitet: pd.DataFrame,
    geaendert: list,
    standard_regeln: dict,
    version: int,
    tabellen_name: str,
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
    gespeichert = st.session_state["gespeicherte_zeilen"].setdefault(tabellen_name, {})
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
        gespeichert[zeile] = kategorie

    st.session_state["meldungen"] = meldungen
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


# ---------------------------------------------------------------------------
# Startseite und Seitenleiste
# ---------------------------------------------------------------------------

FEATURES = [
    (":material/category:", "Automatisch sortiert",
     "Jede Buchung landet in einer Kategorie. Korrekturen merkt sich die App mit einem Klick."),
    (":material/autorenew:", "Abos im Blick",
     "Wiederkehrende Zahlungen, Preiserhöhungen und gekündigte Abos werden erkannt."),
    (":material/traffic:", "Budgets mit Ampel",
     "Grün, gelb, rot: Du siehst sofort, wo es knapp wird – mit Hochrechnung bis Monatsende."),
    (":material/description:", "Monatsbericht",
     "Ein kurzes Fazit mit Spartipp, auf Wunsch als PDF zum Herunterladen."),
]


def _demo_starten() -> None:
    st.session_state["modus"] = "demo"


def _startseite() -> None:
    """Was man sieht, bevor Daten geladen sind."""
    st.title(f"{APP_ICON} {APP_NAME}", anchor=False)
    st.markdown(f"#### {APP_NUTZEN}")
    st.write("")
    # 2 x 2 Karten: bleibt auch in mittleren Fensterbreiten gut lesbar.
    for reihe in (FEATURES[:2], FEATURES[2:]):
        for spalte, (icon, titel, text) in zip(st.columns(2), reihe):
            with spalte.container(border=True, height="stretch"):
                st.markdown(f"##### {icon} {titel}")
                st.caption(text)
    st.write("")
    st.info(
        f"**{DATENSCHUTZ}** Die CSV wird nur im Arbeitsspeicher ausgewertet und nirgends "
        "abgelegt – sobald du das Fenster schließt, ist sie weg.",
        icon=":material/lock:",
    )
    st.button("Mit Demo-Daten ausprobieren", type="primary", icon=":material/play_arrow:",
              on_click=_demo_starten, key="demo_start")
    st.caption("… oder lade in der Seitenleiste einen Kontoauszug als CSV hoch "
                    "(auf dem Handy über das Menü oben links).")


def _seitenleiste_oben():
    """App-Name, Upload und Demo-Knopf. Gibt die hochgeladene Datei zurück (oder None)."""
    with st.sidebar:
        st.markdown(f"## {APP_ICON} {APP_NAME}")
        hochgeladen = st.file_uploader(
            "Kontoauszug hochladen (CSV)", type=["csv"],
            help="Den Export aus deinem Online-Banking als CSV-Datei.",
        )
        st.button("Mit Demo-Daten ausprobieren", icon=":material/play_arrow:", width="stretch",
                  on_click=_demo_starten, key="demo_seitenleiste")
    return hochgeladen


def _seitenleiste_unten() -> None:
    with st.sidebar:
        st.divider()
        st.caption(f":material/lock: {DATENSCHUTZ}")


# ---------------------------------------------------------------------------
# Ablauf der App
# ---------------------------------------------------------------------------

# Volle Fensterbreite, damit KPIs und Diagramme nebeneinander Platz haben.
st.set_page_config(page_title=APP_NAME, page_icon=APP_ICON, layout="wide")
st.html(CSS)

hochgeladen = _seitenleiste_oben()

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
    quelle_text = f"Deine Datei: {hochgeladen.name}"
elif modus == "demo":
    quelle = DEMO_PFAD
    quelle_text = "Demo-Daten (erfunden)"
else:
    quelle = None
    quelle_text = ""

if quelle is None:
    _startseite()
else:
    try:
        buchungen = lade_csv(quelle)
        standard_regeln = lade_standard_regeln()
        buchungen = kategorisiere(buchungen, standard_regeln)
    except Exception as fehler:
        st.error(f"Die Datei konnte nicht gelesen werden: {fehler}")
    else:
        for meldung in st.session_state.pop("meldungen", []):
            st.toast(meldung)

        # Der Zeitraumfilter steht in der Seitenleiste und gilt für alle Reiter,
        # die nach Monat filtern (Übersicht, Budgets, Bericht, Buchungen).
        monat = _waehle_zeitraum(buchungen)
        st.sidebar.caption(f"Quelle: {quelle_text}")
        im_zeitraum = kennzahlen.filtere_monat(buchungen, monat)

        st.title("Alle Monate" if monat is None else kennzahlen.monat_text(monat), anchor=False)
        st.caption(f"{APP_NAME} · {quelle_text} · {len(im_zeitraum)} Buchungen")

        reiter_uebersicht, reiter_abos, reiter_budgets, reiter_bericht, reiter_buchungen = st.tabs(
            ["Übersicht", "Abos & Fixkosten", "Budgets", "Monatsbericht", "Buchungen"]
        )
        with reiter_uebersicht:
            _zeige_uebersicht(buchungen, monat)
        with reiter_abos:
            _zeige_abos(buchungen)
        with reiter_budgets:
            _zeige_budgets(buchungen, monat, budgets.ausgaben_kategorien(standard_regeln), modus)
        with reiter_bericht:
            _zeige_bericht(buchungen, monat, modus)
        with reiter_buchungen:
            _zeige_buchungs_kopf(im_zeitraum)
            _zeige_buchungen(
                im_zeitraum, alle_kategorien(standard_regeln), standard_regeln, str(monat)
            )

_seitenleiste_unten()
