"""Eingabe einlesen: XRechnung-XML (UBL/CII) oder ZUGFeRD-/Factur-X-PDF mit eingebetteter XML."""
from __future__ import annotations

import io
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

from . import parse_cii, parse_ubl
from .model import Invoice
from .xmlutil import NS, X

UBL_INVOICE = "{%s}Invoice" % NS["inv"]
UBL_CREDIT = "{%s}CreditNote" % NS["cn"]
CII_ROOT = "{%s}CrossIndustryInvoice" % NS["rsm"]
ZUGFERD1_NS = "urn:ferd:CrossIndustryDocument:invoice:1p0"

# Dateinamen der eingebetteten Rechnungs-XML in hybriden PDFs, in dieser Reihenfolge bevorzugt
PREFERRED_XML_NAMES = ("factur-x.xml", "zugferd-invoice.xml", "xrechnung.xml", "zugferd_invoice.xml")

MAX_INPUT_BYTES = 200 * 1024 * 1024


class InvoiceError(Exception):
    """Fehler mit verständlicher Meldung für die Oberfläche."""


@dataclass
class Source:
    path: Path
    xml: bytes
    xml_name: str          # Name, unter dem die XML im Ergebnis-PDF eingebettet wird
    from_pdf: bool         # True = aus ZUGFeRD/Factur-X-PDF extrahiert
    invoice: Invoice


def _root_kind(xml: bytes) -> tuple[ET.Element, str]:
    try:
        root = ET.fromstring(xml)
    except ET.ParseError as e:
        raise InvoiceError(f"Keine gültige XML-Datei ({e}).") from None
    tag = root.tag
    if tag == UBL_INVOICE:
        return root, "Invoice"
    if tag == UBL_CREDIT:
        return root, "CreditNote"
    if tag == CII_ROOT:
        return root, "CrossIndustryInvoice"
    if tag.startswith("{" + ZUGFERD1_NS):
        raise InvoiceError("ZUGFeRD 1.0 (veraltetes Format von 2014) wird nicht unterstützt.")
    local = tag.split("}")[-1]
    raise InvoiceError(f"Keine XRechnung: unbekanntes Wurzelelement <{local}>. "
                       "Erwartet wird UBL (Invoice/CreditNote) oder CII (CrossIndustryInvoice).")


def parse_xml(xml: bytes) -> Invoice:
    root, kind = _root_kind(xml)
    if kind == "CrossIndustryInvoice":
        return parse_cii.parse(X(root))
    return parse_ubl.parse(X(root), kind)


def _looks_like_invoice(xml: bytes) -> bool:
    try:
        _root_kind(xml)
        return True
    except InvoiceError:
        return False


def extract_from_pdf(data: bytes) -> tuple[str, bytes]:
    """Eingebettete Rechnungs-XML aus einem ZUGFeRD-/Factur-X-/XRechnung-Hybrid-PDF holen."""
    from pypdf import PdfReader
    from pypdf.errors import PdfReadError

    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            reader.decrypt("")
        candidates: list[tuple[str, bytes]] = []
        for name, blobs in (reader.attachments or {}).items():
            for blob in blobs:
                candidates.append((name, blob))
        # Fallback: Dateianhänge als Seiten-Annotation (selten, aber vorkommend)
        for page in reader.pages:
            for annot in page.get("/Annots") or []:
                a = annot.get_object()
                if a.get("/Subtype") != "/FileAttachment":
                    continue
                fs = a.get("/FS")
                fs = fs.get_object() if fs is not None else None
                if not fs or "/EF" not in fs:
                    continue
                ef = fs["/EF"].get_object()
                stream = (ef.get("/UF") or ef.get("/F"))
                if stream is None:
                    continue
                name = str(fs.get("/UF") or fs.get("/F") or "anhang.xml")
                candidates.append((name, stream.get_object().get_data()))
    except PdfReadError as e:
        raise InvoiceError(f"PDF kann nicht gelesen werden ({e}).") from None
    except Exception as e:  # pypdf wirft bei kaputten Dateien diverse Typen
        raise InvoiceError(f"PDF kann nicht gelesen werden ({type(e).__name__}: {e}).") from None

    xmls = [(n, b) for n, b in candidates if n.lower().endswith(".xml")]
    for pref in PREFERRED_XML_NAMES:
        for n, b in xmls:
            if n.lower() == pref and _looks_like_invoice(b):
                return n, b
    for n, b in xmls:
        if _looks_like_invoice(b):
            return n, b
    if not candidates:
        raise InvoiceError("Das PDF enthält keine eingebettete Rechnungs-XML "
                           "(kein ZUGFeRD/Factur-X, sondern ein normales PDF).")
    for _, b in xmls:
        try:
            _root_kind(b)
        except InvoiceError as e:
            if "ZUGFeRD 1.0" in str(e):
                raise
    if any(n.lower() == "order-x.xml" for n, _ in xmls):
        raise InvoiceError("Das PDF enthält eine Order-X-Bestellung, keine Rechnung.")
    names = ", ".join(n for n, _ in candidates[:5])
    raise InvoiceError(f"Im PDF ist keine XRechnung/ZUGFeRD-XML eingebettet (gefundene Anhänge: {names}).")


def load(path: Path) -> Source:
    path = Path(path)
    try:
        size = path.stat().st_size
        if size > MAX_INPUT_BYTES:
            raise InvoiceError("Datei ist zu groß (> 200 MB).")
        data = path.read_bytes()
    except OSError as e:
        raise InvoiceError(f"Datei kann nicht gelesen werden: {e.strerror or e}") from None
    if data[:5] == b"%PDF-" or path.suffix.lower() == ".pdf":
        name, xml = extract_from_pdf(data)
        return Source(path, xml, name, True, parse_xml(xml))
    return Source(path, data, path.name, False, parse_xml(data))
