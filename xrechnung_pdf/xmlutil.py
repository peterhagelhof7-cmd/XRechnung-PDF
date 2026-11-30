"""Kleine Helfer für namespace-behaftetes XML (ElementTree) und Wertumwandlung."""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from datetime import date
from decimal import Decimal, InvalidOperation

NS = {
    # UBL
    "inv": "urn:oasis:names:specification:ubl:schema:xsd:Invoice-2",
    "cn": "urn:oasis:names:specification:ubl:schema:xsd:CreditNote-2",
    "cac": "urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2",
    "cbc": "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2",
    # CII
    "rsm": "urn:un:unece:uncefact:data:standard:CrossIndustryInvoice:100",
    "ram": "urn:un:unece:uncefact:data:standard:ReusableAggregateBusinessInformationEntity:100",
    "udt": "urn:un:unece:uncefact:data:standard:UnqualifiedDataType:100",
    "qdt": "urn:un:unece:uncefact:data:standard:QualifiedDataType:100",
}

_WS = re.compile(r"[ \t\r\f\v]+")


def clean(s: str | None) -> str:
    """Text trimmen; Zeilenumbrüche bleiben erhalten (Notizen sind oft mehrzeilig)."""
    if not s:
        return ""
    lines = [_WS.sub(" ", ln).strip() for ln in s.replace("\r\n", "\n").split("\n")]
    # Leere Zeilen am Anfang/Ende weg, mehrfache Leerzeilen zusammenfassen
    out: list[str] = []
    for ln in lines:
        if not ln and (not out or not out[-1]):
            continue
        out.append(ln)
    while out and not out[-1]:
        out.pop()
    return "\n".join(out)


class X:
    """Wrapper um ein Element mit Kurzzugriffen über Präfix-Pfade."""

    __slots__ = ("el",)

    def __init__(self, el: ET.Element | None):
        self.el = el

    def __bool__(self) -> bool:
        return self.el is not None

    def find(self, path: str) -> "X":
        if self.el is None:
            return X(None)
        return X(self.el.find(path, NS))

    def all(self, path: str) -> list["X"]:
        if self.el is None:
            return []
        return [X(e) for e in self.el.findall(path, NS)]

    def text(self, path: str = "") -> str:
        if self.el is None:
            return ""
        if not path:
            return clean(self.el.text)
        e = self.el.find(path, NS)
        return clean(e.text) if e is not None else ""

    def attr(self, name: str, path: str = "") -> str:
        if self.el is None:
            return ""
        e = self.el if not path else self.el.find(path, NS)
        return (e.get(name) or "").strip() if e is not None else ""

    def dec(self, path: str = "") -> Decimal | None:
        return to_decimal(self.text(path))

    def texts(self, path: str) -> list[str]:
        return [t for t in (x.text() for x in self.all(path)) if t]


def to_decimal(s: str) -> Decimal | None:
    s = (s or "").strip()
    if not s:
        return None
    try:
        return Decimal(s)
    except InvalidOperation:
        return None


def parse_iso_date(s: str) -> date | None:
    s = (s or "").strip()
    if not s:
        return None
    try:
        return date.fromisoformat(s[:10])
    except ValueError:
        return None


def parse_cii_date(s: str, fmt: str = "102") -> date | None:
    """UN/CEFACT-Datumsformate: 102 = JJJJMMTT (XRechnung-Pflicht), 610 = JJJJMM, 616 = JJJJWW."""
    s = (s or "").strip()
    if not s:
        return None
    try:
        if fmt in ("", "102") and len(s) >= 8:
            return date(int(s[0:4]), int(s[4:6]), int(s[6:8]))
        if fmt == "610" and len(s) >= 6:
            return date(int(s[0:4]), int(s[4:6]), 1)
        if fmt == "616" and len(s) >= 6:
            return date.fromisocalendar(int(s[0:4]), int(s[4:6]), 1)
    except ValueError:
        return None
    # Manche Erzeuger schreiben trotz format="102" ISO-Datum
    return parse_iso_date(s)


def to_bool(s: str) -> bool:
    return (s or "").strip().lower() in ("true", "1")
