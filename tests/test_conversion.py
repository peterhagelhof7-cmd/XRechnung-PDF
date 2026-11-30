"""Tests gegen echte Beispielrechnungen (KoSIT-Testsuite, ZUGFeRD-2.5.2-Beispiele).

Testdaten vorher holen:  powershell -File tools\\fetch-testdata.ps1
"""
from __future__ import annotations

import re
import time
from decimal import Decimal
from pathlib import Path

import pymupdf
import pytest

from xrechnung_pdf import fmt
from xrechnung_pdf.convert import OUTPUT_SUFFIX, convert, output_path
from xrechnung_pdf.load import InvoiceError, load, parse_xml

DATA = Path(__file__).parent / "data"
KOSIT = sorted((DATA / "kosit").glob("*.xml"))
ZF_ALL = sorted((DATA / "zugferd").glob("*.pdf"))
ZF_OK = [p for p in ZF_ALL if p.stem.endswith("_fx") or "_fx-" in p.stem]

needs_kosit = pytest.mark.skipif(not KOSIT, reason="Testdaten fehlen: tools\\fetch-testdata.ps1")
needs_zf = pytest.mark.skipif(not ZF_ALL, reason="Testdaten fehlen: tools\\fetch-testdata.ps1")


def _flat(lines):
    for ln in lines:
        yield ln
        yield from _flat(ln.sub_lines)


def _pdf_text_and_files(pdf: Path) -> tuple[str, dict[str, bytes]]:
    doc = pymupdf.open(pdf)
    text = "\n".join(page.get_text() for page in doc)
    files = {n: doc.embfile_get(n) for n in doc.embfile_names()}
    doc.close()
    return text, files


# ------------------------------------------------------------------ KoSIT
@needs_kosit
@pytest.mark.parametrize("src", KOSIT, ids=lambda p: p.name)
def test_kosit_convert(src: Path, tmp_path: Path):
    source = load(src)
    inv = source.invoice
    out = convert(src, tmp_path)
    assert out.name == f"{src.stem}{OUTPUT_SUFFIX}.pdf"
    text, files = _pdf_text_and_files(out)
    assert inv.number and inv.number in text
    assert fmt.money(inv.totals.payable) in text, "Zahlbetrag fehlt im PDF"
    # Original-XML byte-genau eingebettet
    assert files[src.name] == src.read_bytes()
    # jede eingebettete Anlage der Rechnung ist auch im PDF
    assert len(files) == 1 + sum(1 for a in inv.attachments if a.data)
    # jede Position taucht mit ihrem Nettobetrag auf
    for ln in _flat(inv.lines):
        if ln.net_amount is not None:
            assert fmt.money(ln.net_amount) in text, f"Position {ln.id}"


def _pairs():
    by_key: dict[str, dict[str, Path]] = {}
    for p in KOSIT:
        key, _, syntax = p.stem.rpartition("_")
        by_key.setdefault(key, {})[syntax] = p
    return [(k, v["ubl"], v["uncefact"]) for k, v in sorted(by_key.items()) if {"ubl", "uncefact"} <= v.keys()]


@needs_kosit
@pytest.mark.parametrize("key,ubl,cii", _pairs(), ids=lambda x: x if isinstance(x, str) else "")
def test_ubl_and_cii_parsers_agree(key, ubl: Path, cii: Path):
    """Dieselbe Rechnung in beiden Syntaxen muss dieselben Kernwerte liefern."""
    a, b = load(ubl).invoice, load(cii).invoice
    for attr in ("number", "issue_date", "type_code", "currency", "due_date", "buyer_reference"):
        assert getattr(a, attr) == getattr(b, attr), attr
    for attr in ("line_total", "tax_exclusive", "tax_inclusive", "payable"):
        assert getattr(a.totals, attr) == getattr(b.totals, attr), attr
    la, lb = list(_flat(a.lines)), list(_flat(b.lines))
    assert [(x.id, x.quantity, x.unit, x.net_amount, x.net_price) for x in la] == \
           [(x.id, x.quantity, x.unit, x.net_amount, x.net_price) for x in lb]
    assert [(t.category, t.rate, t.taxable, t.amount) for t in a.tax_breakdown] == \
           [(t.category, t.rate, t.taxable, t.amount) for t in b.tax_breakdown]
    assert [x.data for x in a.attachments] == [x.data for x in b.attachments]
    assert [(p.code, p.iban) for p in a.payment_means] == [(p.code, p.iban) for p in b.payment_means]


@needs_kosit
def test_ubl_sub_invoice_lines_nested():
    inv = load(DATA / "kosit" / "04.01a-INVOICE_ubl.xml").invoice
    first = inv.lines[0]
    assert [s.id for s in first.sub_lines] == ["1 1", "1 2"]
    assert [s.id for s in first.sub_lines[0].sub_lines] == ["1 1 1", "1 1 2", "1 1 3"]


@needs_kosit
def test_umlauts_survive(tmp_path: Path):
    text, _ = _pdf_text_and_files(convert(DATA / "kosit" / "03.06a-INVOICE_uncefact.xml", tmp_path))
    assert "Teststraße" in text


@needs_kosit
def test_ubl_credit_note(tmp_path: Path):
    xml = (DATA / "kosit" / "01.01a-INVOICE_ubl.xml").read_text(encoding="utf-8")
    xml = xml.replace("urn:oasis:names:specification:ubl:schema:xsd:Invoice-2",
                      "urn:oasis:names:specification:ubl:schema:xsd:CreditNote-2")
    xml = re.sub(r"<(/?)(\w+:)?Invoice([\s>])", r"<\1\2CreditNote\3", xml)
    xml = re.sub(r"<cbc:InvoiceTypeCode>\d+</cbc:InvoiceTypeCode>",
                 "<cbc:CreditNoteTypeCode>381</cbc:CreditNoteTypeCode>", xml)
    xml = xml.replace("cac:InvoiceLine>", "cac:CreditNoteLine>").replace("cbc:InvoicedQuantity",
                                                                          "cbc:CreditedQuantity")
    src = tmp_path / "gutschrift.xml"
    src.write_text(xml, encoding="utf-8")
    inv = load(src).invoice
    assert inv.root_kind == "CreditNote" and inv.type_code == "381"
    assert inv.lines and all(ln.quantity is not None for ln in inv.lines)
    text, _ = _pdf_text_and_files(convert(src, tmp_path))
    assert "Gutschrift" in text


# ------------------------------------------------------------------ ZUGFeRD / Factur-X
@needs_zf
@pytest.mark.parametrize("src", ZF_OK, ids=lambda p: p.name)
def test_zugferd_convert(src: Path, tmp_path: Path):
    source = load(src)
    assert source.from_pdf and source.xml_name in ("factur-x.xml", "xrechnung.xml", "zugferd-invoice.xml")
    out = convert(src, tmp_path)
    assert out != src
    text, files = _pdf_text_and_files(out)
    assert source.invoice.number in text
    assert files[source.xml_name] == source.xml


@needs_zf
def test_zugferd_parent_line_ids_nested():
    inv = load(DATA / "zugferd" / "X02_01_SubInvoiceLines_Buero_Material_Bsp3___fx.pdf").invoice
    assert [ln.id for ln in inv.lines] == ["01", "02"]
    assert [s.id for s in inv.lines[0].sub_lines] == ["0101", "0102", "0103"]


@needs_zf
@pytest.mark.parametrize("name,expected", [
    ("EmptyPDFA1.pdf", "keine eingebettete Rechnungs-XML"),
    ("MustangGnuaccountingBeispielRE-20170509_505.pdf", "ZUGFeRD 1.0"),
    ("ORDER-X_EX01_ORDER_FULL_DATA-COMFORT.pdf", "Order-X"),
])
def test_zugferd_rejects_clearly(name: str, expected: str):
    with pytest.raises(InvoiceError, match=expected):
        load(DATA / "zugferd" / name)


# ------------------------------------------------------------------ Robustheit
def test_not_xml(tmp_path: Path):
    p = tmp_path / "kaputt.xml"
    p.write_bytes(b"\x00\x01 das ist kein XML")
    with pytest.raises(InvoiceError, match="Keine gültige XML"):
        load(p)


def test_foreign_xml_root():
    with pytest.raises(InvoiceError, match="unbekanntes Wurzelelement <Order>"):
        parse_xml(b"<Order xmlns='urn:x'/>")


def test_external_entities_not_resolved(tmp_path: Path):
    secret = tmp_path / "geheim.txt"
    secret.write_text("GEHEIMNIS", encoding="utf-8")
    xml = (f'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY e SYSTEM "{secret.as_uri()}">]>'
           '<Invoice xmlns="urn:oasis:names:specification:ubl:schema:xsd:Invoice-2" '
           'xmlns:cbc="urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2">'
           '<cbc:ID>&e;</cbc:ID></Invoice>').encode()
    try:
        inv = parse_xml(xml)
    except InvoiceError:
        return  # ebenfalls in Ordnung: Datei wird abgelehnt
    assert "GEHEIMNIS" not in inv.number


def test_output_name_never_hits_input(tmp_path: Path):
    for name in ("a.xml", "a.pdf", "Rechnung.PDF"):
        src = tmp_path / name
        assert output_path(src, None) != src
        assert output_path(src, None).name.endswith(f"{OUTPUT_SUFFIX}.pdf")


@pytest.mark.parametrize("value,expected", [
    ("1234.5", "1.234,50"), ("-20", "-20,00"), ("0", "0,00"), ("158.1250000000", "158,125"),
    ("1000000", "1.000.000,00"), ("0.005", "0,005"), ("1E+3", "1.000,00"),
])
def test_number_format(value, expected):
    assert fmt.number(Decimal(value)) == expected


def test_qty_format():
    assert fmt.qty(Decimal("30.00000000000")) == "30"
    assert fmt.qty(Decimal("32.5")) == "32,5"


# ------------------------------------------------------------------ Oberfläche (Smoke-Test)
@needs_kosit
def test_gui_converts_batch(tmp_path: Path, monkeypatch):
    import tkinter as tk

    from xrechnung_pdf import gui

    monkeypatch.setattr(gui, "SETTINGS_FILE", tmp_path / "settings.json")
    monkeypatch.setattr(gui, "_open", lambda p: None)
    srcs = [DATA / "kosit" / "01.01a-INVOICE_ubl.xml", DATA / "kosit" / "01.01a-INVOICE_uncefact.xml"]
    bad = tmp_path / "kein.xml"
    bad.write_text("<x/>", encoding="utf-8")
    root = tk.Tk()
    root.withdraw()
    try:
        app = gui.App(root, [])
        app.out_mode.set("folder")
        app.out_dir.set(str(tmp_path / "out"))
        app._add_paths(srcs + [bad], from_folder=False)
        app.start()
        deadline = time.time() + 60
        while app._busy() or not app.queue.empty() or app.convert_btn.instate(["disabled"]):
            root.update()
            assert time.time() < deadline, "GUI-Umwandlung hängt"
            time.sleep(0.02)
        app.show_about()          # Info-Fenster muss sich öffnen lassen
        root.update()
        statuses = sorted(j.status for j in app.jobs.values())
        assert statuses == ["Fehler", "fertig", "fertig"]
        assert len(list((tmp_path / "out").glob(f"*{OUTPUT_SUFFIX}.pdf"))) == 2
    finally:
        root.destroy()
