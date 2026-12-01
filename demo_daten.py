"""Erzeugt eine Beispiel-CSV, die wie ein deutscher Kontoauszug aussieht."""

import calendar
import random
from datetime import date, timedelta
from pathlib import Path

SEED = 42
AUSGABE = Path(__file__).parent / "demo_daten" / "kontoauszug_demo.csv"

# Zwölf volle Monate bis kurz vor heute (1. Dezember 2026).
MONATE = [(2025, 12)] + [(2026, monat) for monat in range(1, 12)]

LAEDEN = [
    ("REWE Markt GmbH Muenchen", 16.0, 62.0, "REWE SAGT DANKE. MUENCHEN"),
    ("EDEKA Active Muenchen", 20.0, 68.0, "Kartenzahlung EDEKA"),
    ("LIDL Dienstleistung GmbH", 11.0, 42.0, "LIDL SAGT DANKE"),
    ("ALDI SUED", 9.0, 38.0, "Kartenzahlung ALDI"),
]

RESTAURANTS = [
    "Augustiner Braustuben",
    "Wirtshaus in der Au",
    "Hans im Glueck Muenchen",
    "Cafe Kosmos",
    "Sapori Muenchen",
]

TANKSTELLEN = [
    "Aral Station Muenchen",
    "Shell Station Schwabing",
    "JET Tankstelle Muenchen",
]

PAYPAL_EINKAEUFE = [
    ("PAYPAL *EBAY", "Einkauf bei eBay", 8.0, 45.0),
    ("PAYPAL *KLEINANZEIGEN", "Kauf ueber Kleinanzeigen", 10.0, 60.0),
    ("PAYPAL *STEAMGAMES", "Steam", 5.0, 30.0),
]


def euro_csv(wert: float) -> str:
    """Zahl als Text, wie ihn die Bank schreibt: -12,50"""
    gerundet = round(float(wert), 2)
    text = f"{abs(gerundet):.2f}".replace(".", ",")
    if gerundet < 0:
        return f"-{text}"
    return text


def naechster_werktag_im_monat(jahr: int, monat: int, tag: int) -> date:
    """Dauerauftrag: liegt der Tag auf einem Wochenende, auf den nächsten Werktag schieben."""
    letzter = calendar.monthrange(jahr, monat)[1]
    aktuell = date(jahr, monat, min(tag, letzter))
    if aktuell.weekday() < 5:
        return aktuell
    vorwaerts = aktuell
    while vorwaerts.weekday() >= 5:
        vorwaerts += timedelta(days=1)
    if vorwaerts.month == monat:
        return vorwaerts
    rueckwaerts = aktuell
    while rueckwaerts.weekday() >= 5:
        rueckwaerts -= timedelta(days=1)
    return rueckwaerts


def letzter_werktag(jahr: int, monat: int) -> date:
    tag = date(jahr, monat, calendar.monthrange(jahr, monat)[1])
    while tag.weekday() >= 5:
        tag -= timedelta(days=1)
    return tag


def werktage(jahr: int, monat: int) -> list[date]:
    letzter = calendar.monthrange(jahr, monat)[1]
    return [
        date(jahr, monat, tag)
        for tag in range(1, letzter + 1)
        if date(jahr, monat, tag).weekday() < 5
    ]


def alle_tage(jahr: int, monat: int) -> list[date]:
    letzter = calendar.monthrange(jahr, monat)[1]
    return [date(jahr, monat, tag) for tag in range(1, letzter + 1)]


def betrag_zwischen(unten: float, oben: float) -> float:
    return round(random.uniform(unten, oben), 2)


def monatliche_buchungen(jahr: int, monat: int) -> list[tuple]:
    buchungen = []
    monats_name = f"{monat:02d}/{jahr}"

    # Nach der Probezeit gibt es ab Juli etwas mehr Gehalt.
    gehalt = 3120.45 if (jahr, monat) < (2026, 7) else 3280.45
    buchungen.append(
        (
            letzter_werktag(jahr, monat),
            "TechStart Muenchen GmbH",
            f"Lohn/Gehalt {monats_name}",
            gehalt,
        )
    )
    buchungen.append(
        (
            naechster_werktag_im_monat(jahr, monat, 3),
            "Hausverwaltung Bergmann KG",
            f"Miete und Nebenkosten Schwabing {monats_name}",
            -1180.00,
        )
    )
    buchungen.append(
        (
            naechster_werktag_im_monat(jahr, monat, 12),
            "Stadtwerke Muenchen GmbH",
            "Abschlag Strom Kunden-Nr. 448291",
            -76.00,  # fester monatlicher Abschlag, wie bei echten Stromverträgen
        )
    )
    buchungen.append(
        (
            naechster_werktag_im_monat(jahr, monat, 18),
            "Telekom Deutschland GmbH",
            "Mobilfunk Rechnung KD 8829103",
            -34.99,
        )
    )
    buchungen.append(
        (
            naechster_werktag_im_monat(jahr, monat, 1),
            "FitX Muenchen GmbH",
            "Mitgliedsbeitrag",
            -29.90,
        )
    )
    buchungen.append(
        (
            naechster_werktag_im_monat(jahr, monat, 4),
            "PAYPAL *NETFLIX",
            "Ihr Einkauf bei NETFLIX",
            # Preiserhöhung ab September (für die Warnung im Abo-Detektor).
            -13.99 if (jahr, monat) < (2026, 9) else -17.99,
        )
    )
    # Disney+ wurde im Juli zum letzten Mal bezahlt, also gekündigt.
    if (jahr, monat) <= (2026, 7):
        buchungen.append(
            (
                naechster_werktag_im_monat(jahr, monat, 22),
                "PAYPAL *DISNEYPLUS",
                "Ihr Einkauf bei DISNEY PLUS",
                -9.99,
            )
        )
    buchungen.append(
        (
            naechster_werktag_im_monat(jahr, monat, 9),
            "PAYPAL *SPOTIFY",
            "Ihr Einkauf bei SPOTIFY",
            -10.99,
        )
    )
    buchungen.append(
        (
            naechster_werktag_im_monat(jahr, monat, 15),
            "AMAZON EU S.A R.L.",
            "AMAZON PRIME",
            -8.99,
        )
    )
    buchungen.append(
        (
            naechster_werktag_im_monat(jahr, monat, 1),
            "MVG Muenchen",
            "Deutschlandticket",
            -58.00,
        )
    )
    buchungen.append(
        (
            naechster_werktag_im_monat(jahr, monat, 20),
            "HUK-COBURG",
            "Haftpflichtversicherung",
            -6.50,
        )
    )

    freie_werktage = werktage(jahr, monat)
    random.shuffle(freie_werktage)

    for _ in range(random.randint(7, 10)):
        laden, unten, oben, zweck = random.choice(LAEDEN)
        buchungen.append((freie_werktage.pop(), laden, zweck, -betrag_zwischen(unten, oben)))

    for _ in range(random.randint(1, 3)):
        buchungen.append(
            (
                random.choice(alle_tage(jahr, monat)),
                random.choice(RESTAURANTS),
                "Kartenzahlung",
                -betrag_zwischen(18, 46),
            )
        )

    for _ in range(random.randint(1, 3)):
        buchungen.append(
            (
                random.choice(alle_tage(jahr, monat)),
                "Lieferando.de",
                "Bestellung Lieferando",
                -betrag_zwischen(14, 32),
            )
        )

    for _ in range(random.randint(0, 2)):
        buchungen.append(
            (
                random.choice(freie_werktage),
                random.choice(TANKSTELLEN),
                "Tanken",
                -betrag_zwischen(46, 82),
            )
        )

    for _ in range(random.randint(0, 3)):
        buchungen.append(
            (
                random.choice(freie_werktage),
                "AMAZON EU S.A R.L.",
                "AMAZON MARKETPLACE",
                -betrag_zwischen(9, 79),
            )
        )

    for _ in range(random.randint(0, 2)):
        empfaenger, zweck, unten, oben = random.choice(PAYPAL_EINKAEUFE)
        buchungen.append(
            (
                random.choice(freie_werktage),
                empfaenger,
                zweck,
                -betrag_zwischen(unten, oben),
            )
        )

    for _ in range(random.randint(1, 2)):
        buchungen.append(
            (
                random.choice(freie_werktage),
                "Bargeldauszahlung",
                "GA NR.4821 MUENCHEN SCHWABING",
                -float(random.choice([50, 80, 100, 150, 200])),
            )
        )

    return buchungen


def sonderbuchungen() -> list[tuple]:
    """Größere Anschaffungen, der Urlaub und ein paar feste Zahlungen."""
    buchungen = [
        (date(2026, 1, 15), "Beitragsservice ARD ZDF", "Rundfunkbeitrag", -55.08),
        (date(2026, 2, 14), "IKEA Deutschland GmbH", "IKEA Eching Einrichtung", -412.80),
        (date(2026, 4, 15), "Beitragsservice ARD ZDF", "Rundfunkbeitrag", -55.08),
        (date(2026, 5, 21), "Media Markt Muenchen", "Notebook", -949.00),
        (date(2026, 7, 15), "Beitragsservice ARD ZDF", "Rundfunkbeitrag", -55.08),
        (date(2026, 8, 6), "Deutsche Lufthansa AG", "Flug MUC-BCN LH1814", -214.36),
        (date(2026, 8, 6), "Booking.com BV", "Hotel Barcelona 10 Naechte", -687.50),
        (date(2026, 8, 11), "Bargeldauszahlung", "Auslandsabhebung Barcelona", -200.00),
        (date(2026, 9, 18), "Decathlon Muenchen", "Fahrrad", -559.00),
        (date(2026, 10, 15), "Beitragsservice ARD ZDF", "Rundfunkbeitrag", -55.08),
        (date(2026, 11, 27), "TechStart Muenchen GmbH", "Sonderzahlung Weihnachten", 600.00),
        (date(2026, 3, 22), "PAYPAL", "Geld von Anna Schmidt Abendessen", 32.50),
        (date(2026, 10, 4), "PAYPAL", "Geld von Jonas Keller Konzertkarte", 28.00),
    ]
    # Wochenenden bei den festen Tagen auf den nächsten Werktag legen.
    verschoben = []
    for tag, empfaenger, zweck, betrag in buchungen:
        verschoben.append(
            (naechster_werktag_im_monat(tag.year, tag.month, tag.day), empfaenger, zweck, betrag)
        )
    return verschoben


def erzeuge_demo_csv(pfad: Path = AUSGABE) -> Path:
    random.seed(SEED)
    buchungen = []
    for jahr, monat in MONATE:
        buchungen.extend(monatliche_buchungen(jahr, monat))
    buchungen.extend(sonderbuchungen())

    # Neueste Buchung zuerst, so wie bei den meisten Banken.
    buchungen.sort(key=lambda eintrag: (eintrag[0], eintrag[1]), reverse=True)

    zeilen = ["Buchungstag;Empfänger/Auftraggeber;Verwendungszweck;Betrag"]
    for tag, empfaenger, zweck, betrag in buchungen:
        zeilen.append(
            f"{tag.strftime('%d.%m.%Y')};{empfaenger};{zweck};{euro_csv(betrag)}"
        )

    pfad.parent.mkdir(parents=True, exist_ok=True)
    pfad.write_text("\n".join(zeilen) + "\n", encoding="utf-8")
    return pfad


if __name__ == "__main__":
    ziel = erzeuge_demo_csv()
    anzahl = len(ziel.read_text(encoding="utf-8").splitlines()) - 1
    print(f"{anzahl} Buchungen geschrieben nach {ziel}")
