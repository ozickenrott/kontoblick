"""Baut die plotly-Diagramme für die Übersicht.

Hier wird nur gezeichnet – die Zahlen kommen fertig aus kennzahlen.py.

Farben: Jede Farbe steht immer für dasselbe Ding – Einnahmen blau, Ausgaben
orange, Sparquote violett. Für helles und dunkles Design gibt es je eine
passend abgestufte Variante.
"""

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from kennzahlen import monat_kurz

FARBEN = {
    "hell": {"einnahmen": "#2a78d6", "ausgaben": "#eb6834", "sparquote": "#6250d6",
             "markierung": "rgba(0,0,0,0.06)", "nulllinie": "#a3a29b"},
    "dunkel": {"einnahmen": "#3987e5", "ausgaben": "#d95926", "sparquote": "#9085e9",
               "markierung": "rgba(255,255,255,0.08)", "nulllinie": "#6b6a64"},
}

# Deutsche Zahlen: Komma als Dezimal-, Punkt als Tausendertrennzeichen.
_GRUNDLAYOUT = dict(
    separators=",.",
    margin=dict(l=10, r=10, t=40, b=10),
    hoverlabel=dict(namelength=-1),
    barcornerradius=4,
)


def _farben(design: str) -> dict[str, str]:
    return FARBEN["dunkel" if design == "dark" else "hell"]


def _waagerechte_balken(
    namen: pd.Series, betraege: pd.Series, hover_extra: list[str], titel: str, farbe: str
) -> go.Figure:
    """Rangliste als liegende Balken, größter oben, Betrag am Balkenende."""
    hoehe = 80 + 32 * len(namen)
    fig = go.Figure(
        go.Bar(
            x=betraege,
            y=namen,
            orientation="h",
            marker=dict(color=farbe),
            texttemplate="%{x:,.0f} €",
            textposition="outside",
            cliponaxis=False,
            customdata=hover_extra,
            hovertemplate="<b>%{y}</b><br>%{x:,.2f} €<br>%{customdata}<extra></extra>",
        )
    )
    fig.update_layout(
        **_GRUNDLAYOUT,
        title=titel,
        height=hoehe,
        bargap=0.35,
        showlegend=False,
    )
    # Platz rechts lassen, damit die Beträge am Balkenende nicht abgeschnitten werden.
    fig.update_xaxes(showticklabels=False, showgrid=False, range=[0, betraege.max() * 1.25])
    fig.update_yaxes(autorange="reversed", title=None)
    return fig


def ausgaben_nach_kategorie(tabelle: pd.DataFrame, design: str) -> go.Figure:
    gesamt = tabelle["betrag"].sum()
    anteile = [f"{b / gesamt * 100:.1f} % der Ausgaben".replace(".", ",") for b in tabelle["betrag"]]
    return _waagerechte_balken(
        tabelle["kategorie"], tabelle["betrag"], anteile,
        "Ausgaben nach Kategorie", _farben(design)["ausgaben"],
    )


def top_empfaenger(tabelle: pd.DataFrame, design: str) -> go.Figure:
    anzahl = [f"{n} Buchung" + ("" if n == 1 else "en") for n in tabelle["buchungen"]]
    return _waagerechte_balken(
        tabelle["empfaenger"], tabelle["betrag"], anzahl,
        f"Top {len(tabelle)} Empfänger nach Ausgaben", _farben(design)["ausgaben"],
    )


def einnahmen_ausgaben_pro_monat(
    uebersicht: pd.DataFrame, gewaehlter_monat: pd.Period | None, design: str
) -> go.Figure:
    """Oben: Einnahmen und Ausgaben als Balken. Unten: Sparquote als Linie.

    Zwei Felder übereinander mit gemeinsamer Monatsachse statt einer zweiten
    y-Achse – so kann man Euro und Prozent nicht verwechseln.
    """
    farben = _farben(design)
    monate = [monat_kurz(m) for m in uebersicht["monat"]]
    sparquote_prozent = uebersicht["sparquote"] * 100

    fig = make_subplots(
        rows=2, cols=1, shared_xaxes=True, row_heights=[0.68, 0.32], vertical_spacing=0.12,
        subplot_titles=("Einnahmen und Ausgaben pro Monat", "Sparquote"),
    )
    for spalte, name in (("einnahmen", "Einnahmen"), ("ausgaben", "Ausgaben")):
        fig.add_trace(
            go.Bar(
                x=monate, y=uebersicht[spalte], name=name,
                marker=dict(color=farben[spalte]),
                hovertemplate=f"{name}: %{{y:,.2f}} €<extra></extra>",
            ),
            row=1, col=1,
        )
    fig.add_trace(
        go.Scatter(
            x=monate, y=sparquote_prozent, name="Sparquote",
            mode="lines+markers",
            line=dict(color=farben["sparquote"], width=2),
            marker=dict(size=8),
            hovertemplate="Sparquote: %{y:,.1f} %<extra></extra>",
            showlegend=False,  # das Feld hat seine eigene Überschrift
        ),
        row=2, col=1,
    )

    # Den gewählten Monat in beiden Feldern leicht hinterlegen.
    if gewaehlter_monat is not None and gewaehlter_monat in set(uebersicht["monat"]):
        position = list(uebersicht["monat"]).index(gewaehlter_monat)
        for zeile in (1, 2):
            fig.add_vrect(
                x0=position - 0.5, x1=position + 0.5, fillcolor=farben["markierung"],
                line_width=0, layer="below", row=zeile, col=1,
            )

    fig.add_hline(y=0, line=dict(color=farben["nulllinie"], width=1), row=2, col=1)
    fig.update_layout(
        **_GRUNDLAYOUT,
        height=520,
        barmode="group",
        bargap=0.3,
        bargroupgap=0.08,
        hovermode="x unified",
        # Links oben, damit die plotly-Werkzeugleiste (rechts oben) sie nicht verdeckt.
        legend=dict(orientation="h", yanchor="bottom", y=1.06, xanchor="left", x=0),
    )
    fig.update_yaxes(ticksuffix=" €", tickformat=",.0f", row=1, col=1)
    fig.update_yaxes(ticksuffix=" %", tickformat=",.0f", row=2, col=1)
    return fig
