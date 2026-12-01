"""Baut die plotly-Diagramme für die Übersicht.

Hier wird nur gezeichnet – die Zahlen kommen fertig aus kennzahlen.py.

Farben kommen aus farben.py (einheitliches Schema für die ganze App):
Ausgaben in der Akzentfarbe, Einnahmen in einem hellen Ton derselben Farbe.
Grün und Rot nur für gut/schlecht – hier: Sparquote über bzw. unter null.
"""

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from farben import farben as _farben
from kennzahlen import monat_kurz

# Ohne plotly-Werkzeugleiste: Sie verdeckt sonst die Titel. Vollbild bietet Streamlit selbst.
KONFIG = {"displayModeBar": False}

MAX_NAME = 24  # Zeichen pro Name in den Ranglisten

# Deutsche Zahlen: Komma als Dezimal-, Punkt als Tausendertrennzeichen.
_GRUNDLAYOUT = dict(
    separators=",.",
    margin=dict(l=10, r=10, t=40, b=10),
    hoverlabel=dict(namelength=-1),
    barcornerradius=4,
)


def _waagerechte_balken(
    namen: pd.Series, betraege: pd.Series, hover_extra: list[str], titel: str, farbe: str
) -> go.Figure:
    """Rangliste als liegende Balken, größter oben, Betrag am Balkenende.

    Die Namen stehen klein über dem Balken statt links daneben. So braucht das
    Diagramm kaum Breite und nichts wird abgeschnitten – auch nicht auf dem Handy.
    """
    zeile = 46  # Pixel pro Eintrag (Name + Balken)
    positionen = list(range(len(namen)))
    # Sehr lange Namen kürzen; der volle Name steht im Tooltip.
    kurz = [n if len(n) <= MAX_NAME else n[: MAX_NAME - 1] + "…" for n in namen]
    fig = go.Figure(
        go.Bar(
            x=betraege,
            y=positionen,
            orientation="h",
            width=0.42,
            marker=dict(color=farbe),
            texttemplate="%{x:,.0f} €",
            textposition="outside",
            cliponaxis=False,
            customdata=list(zip(namen, hover_extra)),
            hovertemplate="<b>%{customdata[0]}</b><br>%{x:,.2f} €<br>%{customdata[1]}<extra></extra>",
        )
    )
    for position, name in zip(positionen, kurz):
        fig.add_annotation(
            x=0, y=position, xref="x", yref="y", text=name, showarrow=False,
            xanchor="left", yanchor="bottom", yshift=zeile * 0.21, font=dict(size=13),
        )
    fig.update_layout(
        **_GRUNDLAYOUT,
        height=60 + zeile * len(namen),
        showlegend=False,
    )
    fig.update_layout(
        title=dict(text=titel, font=dict(size=16)),
        # Rechts fester Rand in Pixeln für die Beträge am Balkenende.
        margin=dict(l=4, r=70, t=50, b=4),
    )
    fig.update_xaxes(showticklabels=False, showgrid=False, zeroline=False,
                     range=[0, betraege.max() * 1.02])
    fig.update_yaxes(showticklabels=False, showgrid=False, zeroline=False,
                     autorange="reversed", range=None)
    return fig


def ausgaben_nach_kategorie(tabelle: pd.DataFrame, design: str) -> go.Figure:
    gesamt = tabelle["betrag"].sum()
    anteile = [f"{b / gesamt * 100:.1f} % der Ausgaben".replace(".", ",") for b in tabelle["betrag"]]
    return _waagerechte_balken(
        tabelle["kategorie"], tabelle["betrag"], anteile,
        "Ausgaben nach Kategorie", _farben(design)["akzent"],
    )


def top_empfaenger(tabelle: pd.DataFrame, design: str) -> go.Figure:
    anzahl = [f"{n} Buchung" + ("" if n == 1 else "en") for n in tabelle["buchungen"]]
    return _waagerechte_balken(
        tabelle["empfaenger"], tabelle["betrag"], anzahl,
        f"Top {len(tabelle)} Empfänger nach Ausgaben", _farben(design)["akzent"],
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
    for spalte, name, farbe in (("einnahmen", "Einnahmen", farben["akzent_hell"]),
                                ("ausgaben", "Ausgaben", farben["akzent"])):
        fig.add_trace(
            go.Bar(
                x=monate, y=uebersicht[spalte], name=name,
                marker=dict(color=farbe),
                hovertemplate=f"{name}: %{{y:,.2f}} €<extra></extra>",
            ),
            row=1, col=1,
        )
    fig.add_trace(
        go.Scatter(
            x=monate, y=sparquote_prozent, name="Sparquote",
            mode="lines+markers",
            line=dict(color=farben["linie"], width=2),
            # Punkt grün, wenn etwas übrig blieb – rot, wenn du im Minus warst.
            marker=dict(size=9, color=[
                farben["gut"] if wert >= 0 else farben["schlecht"]
                for wert in sparquote_prozent.fillna(0)
            ]),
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
        # Rechts oben, in einer Zeile mit dem Titel (links).
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )
    # Feldüberschriften links und so groß wie die übrigen Diagrammtitel.
    fig.update_annotations(font_size=16, x=0, xanchor="left")
    fig.update_yaxes(gridcolor=farben["raster"])
    fig.update_yaxes(ticksuffix=" €", tickformat=",.0f", row=1, col=1)
    fig.update_yaxes(ticksuffix=" %", tickformat=",.0f", row=2, col=1)
    return fig
