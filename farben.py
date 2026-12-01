"""Das Farbschema der App an einer Stelle.

Regel: eine ruhige Akzentfarbe (Blau) für alles Normale. Grün und Rot gibt es
nur, wenn etwas gut oder schlecht ist (z. B. Sparquote positiv/negativ,
Budget-Ampel). Die Werte passen zu .streamlit/config.toml.

Für helles und dunkles Design gibt es je eine abgestimmte Variante.
"""

FARBEN = {
    "hell": {
        "akzent": "#2f6db5",       # Ausgaben – das Hauptthema jedes Diagramms
        "akzent_hell": "#a9c1e0",  # Einnahmen – gleiche Farbfamilie, zurückhaltend
        "linie": "#6b7684",        # neutrale Linie (Sparquote)
        "gut": "#2e9e5b",
        "warnung": "#d99a00",
        "schlecht": "#d64545",
        "neutral": "#9aa4b2",
        "markierung": "rgba(47,109,181,0.08)",
        "nulllinie": "#c7ced8",
        "raster": "rgba(0,0,0,0.06)",
    },
    "dunkel": {
        "akzent": "#5b93d6",
        "akzent_hell": "#3e5573",
        "linie": "#9aa4b2",
        "gut": "#3fb871",
        "warnung": "#e0b030",
        "schlecht": "#e05d5d",
        "neutral": "#6b7684",
        "markierung": "rgba(91,147,214,0.12)",
        "nulllinie": "#4a525e",
        "raster": "rgba(255,255,255,0.07)",
    },
}


def farben(design: str | None) -> dict[str, str]:
    """design ist "light" oder "dark" (aus st.context.theme.type)."""
    return FARBEN["dunkel" if design == "dark" else "hell"]
