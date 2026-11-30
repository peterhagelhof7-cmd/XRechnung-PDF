"""Deutsche Zahlen-, Datums- und Textformatierung für die Ausgabe."""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from . import codes

CURRENCY_SYMBOLS = {"EUR": "€", "USD": "$", "GBP": "£", "CHF": "CHF"}


def _group(int_part: str) -> str:
    neg = int_part.startswith("-")
    digits = int_part.lstrip("-")
    groups = []
    while len(digits) > 3:
        groups.insert(0, digits[-3:])
        digits = digits[:-3]
    groups.insert(0, digits)
    return ("-" if neg else "") + ".".join(groups)


def number(d: Decimal | None, min_dec: int = 2, max_dec: int | None = None) -> str:
    """Decimal → '1.234,56'. Mindestens min_dec Nachkommastellen, weitere nur wenn vorhanden.

    Es wird nie gerundet, außer max_dec ist gesetzt – angezeigt wird, was in der XML steht.
    """
    if d is None:
        return ""
    if max_dec is not None:
        d = round(d, max_dec)
    d = d.normalize() if d != 0 else Decimal(0)
    sign, digits, exp = d.as_tuple()
    decimals = max(-exp, 0) if isinstance(exp, int) else 0
    s = f"{abs(d):.{max(decimals, min_dec)}f}"
    int_part, _, frac = s.partition(".")
    out = _group(int_part)
    if frac:
        out += "," + frac
    if d < 0:
        out = "-" + out
    return out


def money(d: Decimal | None, currency: str = "") -> str:
    if d is None:
        return ""
    s = number(d, 2)
    if currency:
        s += " " + CURRENCY_SYMBOLS.get(currency, currency)
    return s


def qty(d: Decimal | None) -> str:
    return number(d, 0)


def percent(d: Decimal | None) -> str:
    if d is None:
        return ""
    return number(d, 0) + " %"


def day(d: date | None) -> str:
    return d.strftime("%d.%m.%Y") if d else ""


def period(start: date | None, end: date | None) -> str:
    if start and end:
        return day(start) if start == end else f"{day(start)} – {day(end)}"
    if start:
        return f"ab {day(start)}"
    if end:
        return f"bis {day(end)}"
    return ""


def iban(s: str) -> str:
    raw = "".join(s.split())
    if len(raw) >= 15 and raw[:2].isalpha() and raw[2:4].isdigit():
        return " ".join(raw[i:i + 4] for i in range(0, len(raw), 4))
    return s


def ident(value: str, scheme: str = "") -> str:
    if not value:
        return ""
    if scheme:
        return f"{value} ({codes.scheme(scheme)})"
    return value


def spec_label(customization_id: str) -> str:
    """Spezifikationskennung (BT-24) in lesbare Kurzform übersetzen."""
    c = (customization_id or "").lower()
    if "xrechnung_3" in c:
        base = "XRechnung 3"
        return base + (" (Extension)" if "extension" in c else "")
    if "xrechnung_2" in c:
        return "XRechnung 2"
    if "xrechnung" in c:
        return "XRechnung"
    if "extended" in c:
        return "ZUGFeRD/Factur-X EXTENDED"
    if "factur-x.eu:1p0:basicwl" in c:
        return "ZUGFeRD/Factur-X BASIC WL"
    if "factur-x.eu:1p0:basic" in c:
        return "ZUGFeRD/Factur-X BASIC"
    if "factur-x.eu:1p0:minimum" in c:
        return "ZUGFeRD/Factur-X MINIMUM"
    if "peppol" in c:
        return "Peppol BIS Billing 3"
    if c.startswith("urn:cen.eu:en16931:2017"):
        return "EN 16931 (ZUGFeRD/Factur-X EN16931)"
    return customization_id or "unbekannt"
