"""Rechnungsmodell → lesbares A4-PDF (ReportLab/Platypus)."""
from __future__ import annotations

import io
import os
from decimal import Decimal
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas as rl_canvas
from reportlab.platypus import (BaseDocTemplate, CondPageBreak, Frame, KeepTogether, PageTemplate,
                                Paragraph, Spacer, Table, TableStyle)

from . import codes, fmt
from .model import AllowanceCharge, Invoice, Line, Party

INK = colors.HexColor("#1f2937")
MUTED = colors.HexColor("#5b6472")
ACCENT = colors.HexColor("#1e3a5f")
RULE = colors.HexColor("#c9ced6")
HEAD_BG = colors.HexColor("#eef1f5")
PAY_BG = colors.HexColor("#e3eaf3")

PAGE_W, PAGE_H = A4
MARGIN_X = 18 * mm
CONTENT_W = PAGE_W - 2 * MARGIN_X


# ---------------------------------------------------------------- Schriften
def _register_fonts() -> tuple[str, str, str]:
    """Arial aus dem Windows-Fontordner (deckt Umlaute, €, osteurop. Zeichen ab), sonst Helvetica."""
    windir = os.environ.get("WINDIR", r"C:\Windows")
    fontdir = os.path.join(windir, "Fonts")
    files = {"XR-Regular": "arial.ttf", "XR-Bold": "arialbd.ttf", "XR-Italic": "ariali.ttf"}
    try:
        for name, fn in files.items():
            if name not in pdfmetrics.getRegisteredFontNames():
                pdfmetrics.registerFont(TTFont(name, os.path.join(fontdir, fn)))
        from reportlab.lib.fonts import addMapping
        addMapping("XR-Regular", 0, 0, "XR-Regular")
        addMapping("XR-Regular", 1, 0, "XR-Bold")
        addMapping("XR-Regular", 0, 1, "XR-Italic")
        addMapping("XR-Regular", 1, 1, "XR-Bold")
        return "XR-Regular", "XR-Bold", "XR-Italic"
    except Exception:
        return "Helvetica", "Helvetica-Bold", "Helvetica-Oblique"


FONT, FONT_B, FONT_I = _register_fonts()


def _style(name: str, size: float = 8.5, *, bold: bool = False, color=INK, leading: float | None = None,
           align: int = 0, space_after: float = 0) -> ParagraphStyle:
    return ParagraphStyle(name, fontName=FONT_B if bold else FONT, fontSize=size,
                          leading=leading or size * 1.28, textColor=color, alignment=align,
                          spaceAfter=space_after)


S_BODY = _style("body")
S_SMALL = _style("small", 7.3, color=MUTED)
S_SMALL_R = _style("smallr", 7.3, color=MUTED, align=TA_RIGHT)
S_LABEL = _style("label", 7.3, color=MUTED)
S_BOLD = _style("bold", bold=True)
S_RIGHT = _style("right", align=TA_RIGHT)
S_RIGHT_B = _style("rightb", bold=True, align=TA_RIGHT)
S_TH = _style("th", 7.5, bold=True, color=ACCENT)
S_TH_R = _style("thr", 7.5, bold=True, color=ACCENT, align=TA_RIGHT)
S_SELLER = _style("seller", 14, bold=True, color=ACCENT, leading=17)
S_TITLE = _style("title", 15, bold=True, color=INK, leading=19)
S_H2 = _style("h2", 9.5, bold=True, color=ACCENT, leading=12)
S_PAY = _style("pay", 10, bold=True, color=ACCENT, align=TA_RIGHT)


def p(text: str, style: ParagraphStyle = S_BODY) -> Paragraph:
    return Paragraph(text, style)


def t(s: str) -> str:
    """Text für Paragraph escapen, Zeilenumbrüche erhalten."""
    return escape(s or "").replace("\n", "<br/>")


def small(s: str) -> str:
    return f'<font size="7.3" color="#5b6472">{s}</font>'


# ---------------------------------------------------------------- Seitenrahmen
class _NumberedCanvas(rl_canvas.Canvas):
    """Zweiter Durchlauf für 'Seite x von y'."""

    footer_left = ""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved = []

    def showPage(self):
        self._saved.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total = len(self._saved)
        for state in self._saved:
            self.__dict__.update(state)
            self._draw_footer(total)
            super().showPage()
        super().save()

    def _draw_footer(self, total: int):
        self.saveState()
        self.setStrokeColor(RULE)
        self.setLineWidth(0.5)
        self.line(MARGIN_X, 14 * mm, PAGE_W - MARGIN_X, 14 * mm)
        self.setFont(FONT, 6.8)
        self.setFillColor(MUTED)
        left = self.footer_left
        max_w = CONTENT_W - 25 * mm
        while left and pdfmetrics.stringWidth(left, FONT, 6.8) > max_w:
            left = left[:-2]
        self.drawString(MARGIN_X, 10.5 * mm, left)
        self.drawString(MARGIN_X, 7.5 * mm,
                        "Lesbare Darstellung einer elektronischen Rechnung. Rechtlich maßgeblich ist "
                        "die im PDF eingebettete XML-Datei.")
        self.drawRightString(PAGE_W - MARGIN_X, 10.5 * mm, f"Seite {self._pageNumber} von {total}")
        self.restoreState()


# ---------------------------------------------------------------- Bausteine
def _kv_table(rows: list[tuple[str, str]], label_w: float, total_w: float) -> Table | None:
    rows = [(k, v) for k, v in rows if v]
    if not rows:
        return None
    data = [[p(t(k), S_LABEL), p(v)] for k, v in rows]
    tbl = Table(data, colWidths=[label_w, total_w - label_w])
    tbl.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3),
        ("TOPPADDING", (0, 0), (-1, -1), 0.6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0.6),
    ]))
    return tbl


def _address_lines(party: Party) -> list[str]:
    a = party.address
    lines = [x for x in (a.line1, a.line2, a.line3) if x]
    city = " ".join(x for x in (a.postcode, a.city) if x)
    if city:
        lines.append(city)
    region = ", ".join(x for x in (a.subdivision, codes.country(a.country)) if x)
    if region and a.country.upper() != "DE":
        lines.append(region)
    elif a.subdivision:
        lines.append(a.subdivision)
    return lines


def _party_block(party: Party, *, with_name: bool = True) -> str:
    parts = []
    if with_name and party.name:
        parts.append(f"<b>{t(party.name)}</b>")
    if party.trading_name:
        parts.append(t(party.trading_name))
    parts += [t(x) for x in _address_lines(party)]
    return "<br/>".join(parts)


def _party_details(party: Party, *, seller: bool = False) -> list[tuple[str, str]]:
    rows = []
    if party.vat_id:
        rows.append(("USt-IdNr.", t(party.vat_id)))
    if party.tax_number:
        rows.append(("Steuernummer", t(party.tax_number)))
    for ident in party.ids:
        rows.append(("Kennung", t(fmt.ident(ident.value, ident.scheme))))
    if party.legal_id:
        rows.append(("Registernummer" if seller else "Rechtl. Kennung",
                     t(fmt.ident(party.legal_id.value, party.legal_id.scheme))))
    if party.legal_info:
        rows.append(("Rechtl. Angaben", t(party.legal_info)))
    c = party.contact
    if c.name:
        rows.append(("Kontakt", t(c.name)))
    if c.phone:
        rows.append(("Telefon", t(c.phone)))
    if c.email:
        rows.append(("E-Mail", t(c.email)))
    if party.endpoint:
        rows.append(("Elektr. Adresse", t(fmt.ident(party.endpoint.value, party.endpoint.scheme))))
    return rows


def _section(title: str) -> list:
    return [CondPageBreak(30 * mm), Spacer(1, 5 * mm), p(t(title), S_H2), Spacer(1, 1.5 * mm)]


def _ac_text(ac: AllowanceCharge, currency: str) -> str:
    kind = "Zuschlag" if ac.is_charge else "Nachlass"
    table = codes.CHARGE_REASONS if ac.is_charge else codes.ALLOWANCE_REASONS
    reason = ac.reason or ""
    if ac.reason_code:
        code_txt = table.get(ac.reason_code, "")
        if not reason:
            reason = code_txt or ac.reason_code
        reason += f" ({ac.reason_code})" if ac.reason_code not in reason else ""
    calc = ""
    if ac.percent is not None and ac.base is not None:
        calc = f"{fmt.percent(ac.percent)} von {fmt.money(ac.base)}"
    amount = fmt.money(ac.amount, currency)
    sign = "+" if ac.is_charge else "−"
    bits = [f"{kind}: {t(reason)}" if reason else kind]
    if calc:
        bits.append(calc)
    bits.append(f"{sign} {amount}")
    return " · ".join(bits)


def _doc_title(inv: Invoice) -> str:
    if inv.type_code in codes.TYPE_CODES:
        return codes.TYPE_CODES[inv.type_code]
    if inv.root_kind == "CreditNote":
        return "Gutschrift"
    return "Rechnung"


# ---------------------------------------------------------------- Positionen
_POS_COLS = [13 * mm, None, 17 * mm, 14 * mm, 22 * mm, 12 * mm, 23 * mm]


def _line_rows(line: Line, inv: Invoice, level: int, rows: list, styles: list) -> None:
    indent = level * 4 * mm
    desc: list[str] = []
    name = line.name or "(ohne Bezeichnung)"
    desc.append(f"<b>{t(name)}</b>")
    if line.description and line.description != line.name:
        desc.append(t(line.description))
    meta = []
    if line.seller_item_id:
        meta.append(f"Art.-Nr. {t(line.seller_item_id)}")
    if line.buyer_item_id:
        meta.append(f"Ihre Art.-Nr. {t(line.buyer_item_id)}")
    if line.standard_item_id:
        sid = line.standard_item_id
        meta.append(f"{t(codes.scheme(sid.scheme) or 'Kennung')} {t(sid.value)}")
    if line.period_start or line.period_end:
        meta.append(f"Zeitraum {fmt.period(line.period_start, line.period_end)}")
    if line.order_line_ref:
        meta.append(f"Bestellposition {t(line.order_line_ref)}")
    if line.object_id:
        meta.append(f"Objekt {t(line.object_id)}")
    if line.accounting_ref:
        meta.append(f"Buchungskonto {t(line.accounting_ref)}")
    if line.origin_country:
        meta.append(f"Herkunft {t(codes.country(line.origin_country))}")
    for c in line.classifications:
        meta.append(f"Klassifikation {t(c.value)}" + (f" ({t(c.scheme)})" if c.scheme else ""))
    if meta:
        desc.append(small(" · ".join(meta)))
    for a in line.attributes:
        desc.append(small(f"{t(a.name)}: {t(a.value)}"))
    if line.note:
        desc.append(small(t(line.note)))
    if line.gross_price is not None and (line.price_discount or line.gross_price != line.net_price):
        txt = f"Listenpreis {fmt.money(line.gross_price)}"
        if line.price_discount:
            txt += f" abzgl. Rabatt {fmt.money(line.price_discount)}"
        desc.append(small(txt))
    for ac in line.allowances_charges:
        desc.append(small(_ac_text(ac, "")))

    price = fmt.money(line.net_price) if line.net_price is not None else ""
    if line.base_quantity is not None and line.base_quantity != 1:
        price += "<br/>" + small(f"je {fmt.qty(line.base_quantity)} {t(codes.unit(line.base_unit or line.unit))}")
    tax = fmt.percent(line.tax_rate) if line.tax_rate is not None else ""
    if line.tax_category and line.tax_category != "S":
        tax = (tax + "<br/>" if tax else "") + small(t(line.tax_category))

    pos_style = S_BODY if level == 0 else S_SMALL
    desc_style = ParagraphStyle("desc", parent=S_BODY, leftIndent=indent)
    rows.append([
        p(t(line.id), pos_style),
        p("<br/>".join(desc), desc_style),
        p(fmt.qty(line.quantity), S_RIGHT),
        p(t(codes.unit(line.unit))),
        p(price, S_RIGHT),
        p(tax, S_RIGHT),
        p(fmt.money(line.net_amount), S_RIGHT_B if level == 0 else S_RIGHT),
    ])
    if level > 0:
        styles.append(("TEXTCOLOR", (0, len(rows) - 1), (-1, len(rows) - 1), MUTED))
    for sub in line.sub_lines:
        _line_rows(sub, inv, level + 1, rows, styles)


def _lines_table(inv: Invoice) -> list:
    if not inv.lines:
        return [p(small("Die Rechnung enthält keine Einzelpositionen "
                        "(z. B. ZUGFeRD-Profil MINIMUM oder BASIC WL)."))]
    cols = list(_POS_COLS)
    cols[1] = CONTENT_W - sum(c for c in cols if c)
    cur = fmt.CURRENCY_SYMBOLS.get(inv.currency, inv.currency)
    header = [p("Pos.", S_TH), p("Bezeichnung", S_TH), p("Menge", S_TH_R), p("Einheit", S_TH),
              p(f"Einzelpreis {t(cur)}", S_TH_R), p("USt", S_TH_R), p(f"Netto {t(cur)}", S_TH_R)]
    rows = [header]
    extra: list = []
    for ln in inv.lines:
        _line_rows(ln, inv, 0, rows, extra)
    tbl = Table(rows, colWidths=cols, repeatRows=1, splitInRow=1)
    tbl.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("BACKGROUND", (0, 0), (-1, 0), HEAD_BG),
        ("LINEBELOW", (0, 0), (-1, 0), 0.6, ACCENT),
        ("LINEBELOW", (0, 1), (-1, -1), 0.3, RULE),
        ("LEFTPADDING", (0, 0), (-1, -1), 2.5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 2.5),
        ("TOPPADDING", (0, 0), (-1, -1), 2.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ] + extra))
    return [tbl]


# ---------------------------------------------------------------- Summen & Steuern
def _totals(inv: Invoice) -> Table:
    tt = inv.totals
    cur = inv.currency
    rows: list[tuple[str, str, bool]] = []

    def add(label: str, value: Decimal | None, bold: bool = False, sign: str = "", show_zero: bool = True):
        if value is None or (not show_zero and value == 0):
            return
        rows.append((label, (sign + " " if sign else "") + fmt.money(value, cur), bold))

    add("Summe Positionen (netto)", tt.line_total)
    add("Nachlässe", tt.allowance_total, sign="−", show_zero=False)
    add("Zuschläge", tt.charge_total, sign="+", show_zero=False)
    add("Gesamtbetrag netto", tt.tax_exclusive)
    add("Umsatzsteuer", tt.tax_total, sign="+")
    add("Gesamtbetrag brutto", tt.tax_inclusive, bold=True)
    add("Bereits gezahlt", tt.prepaid, sign="−", show_zero=False)
    add("Rundungsbetrag", tt.rounding, show_zero=False)
    data = [[p(t(lbl), S_RIGHT_B if b else S_RIGHT), p(val, S_RIGHT_B if b else S_RIGHT)]
            for lbl, val, b in rows]
    data.append([p("Zahlbetrag", S_PAY), p(fmt.money(tt.payable, cur), S_PAY)])
    pay = len(data) - 1
    style = [
        ("LEFTPADDING", (0, 0), (-1, -1), 3), ("RIGHTPADDING", (0, 0), (-1, -1), 3),
        ("TOPPADDING", (0, 0), (-1, -1), 1.4), ("BOTTOMPADDING", (0, 0), (-1, -1), 1.4),
        ("BACKGROUND", (0, pay), (-1, pay), PAY_BG),
        ("TOPPADDING", (0, pay), (-1, pay), 4), ("BOTTOMPADDING", (0, pay), (-1, pay), 5),
    ]
    for i, (_, _, b) in enumerate(rows):
        if b:
            style.append(("LINEABOVE", (0, i), (-1, i), 0.5, INK))
    if tt.tax_total_accounting is not None and inv.tax_currency:
        data.append([p(f"Umsatzsteuer in {t(inv.tax_currency)}", S_SMALL_R),
                     p(fmt.money(tt.tax_total_accounting, inv.tax_currency), S_SMALL_R)])
    tbl = Table(data, colWidths=[52 * mm, 34 * mm], hAlign="RIGHT")
    tbl.setStyle(TableStyle(style))
    return tbl


def _tax_table(inv: Invoice) -> list:
    if not inv.tax_breakdown:
        return []
    cur = fmt.CURRENCY_SYMBOLS.get(inv.currency, inv.currency)
    rows = [[p("Steuerkategorie", S_TH), p("Satz", S_TH_R), p(f"Bemessungsgrundl. {t(cur)}", S_TH_R),
             p(f"Steuerbetrag {t(cur)}", S_TH_R), p("Befreiungsgrund", S_TH)]]
    for tb in inv.tax_breakdown:
        reason = t(tb.exemption_reason)
        if tb.exemption_code:
            reason = (reason + "<br/>" if reason else "") + small(t(tb.exemption_code))
        rows.append([p(t(codes.label(codes.TAX_CATEGORIES, tb.category))), p(fmt.percent(tb.rate), S_RIGHT),
                     p(fmt.money(tb.taxable), S_RIGHT), p(fmt.money(tb.amount), S_RIGHT), p(reason)])
    tbl = Table(rows, colWidths=[48 * mm, 14 * mm, 34 * mm, 28 * mm, CONTENT_W - 124 * mm], repeatRows=1)
    tbl.setStyle(_grid_style())
    tbl.setStyle(TableStyle([("LEFTPADDING", (4, 0), (4, -1), 8)]))
    return [tbl]


def _ac_table(inv: Invoice) -> list:
    if not inv.allowances_charges:
        return []
    cur = fmt.CURRENCY_SYMBOLS.get(inv.currency, inv.currency)
    rows = [[p("Art", S_TH), p("Grund", S_TH), p(f"Basis {t(cur)}", S_TH_R), p("Prozent", S_TH_R),
             p(f"Betrag {t(cur)}", S_TH_R), p("USt", S_TH)]]
    for ac in inv.allowances_charges:
        table = codes.CHARGE_REASONS if ac.is_charge else codes.ALLOWANCE_REASONS
        reason = t(ac.reason)
        if ac.reason_code:
            code_txt = table.get(ac.reason_code)
            extra = f"{code_txt} ({ac.reason_code})" if code_txt else ac.reason_code
            reason = (reason + "<br/>" if reason else "") + small(t(extra))
        amount = fmt.money(ac.amount)
        if amount:
            amount = ("+ " if ac.is_charge else "− ") + amount
        tax = fmt.percent(ac.tax_rate) if ac.tax_rate is not None else ""
        if ac.tax_category:
            tax = f"{tax} ({ac.tax_category})" if tax else ac.tax_category
        rows.append([p("Zuschlag" if ac.is_charge else "Nachlass"), p(reason), p(fmt.money(ac.base), S_RIGHT),
                     p(fmt.percent(ac.percent), S_RIGHT), p(amount, S_RIGHT), p(t(tax))])
    tbl = Table(rows, colWidths=[20 * mm, CONTENT_W - 112 * mm, 26 * mm, 18 * mm, 26 * mm, 22 * mm],
                repeatRows=1)
    tbl.setStyle(_grid_style())
    tbl.setStyle(TableStyle([("LEFTPADDING", (5, 0), (5, -1), 8)]))
    return [tbl]


def _grid_style() -> TableStyle:
    return TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("BACKGROUND", (0, 0), (-1, 0), HEAD_BG),
        ("LINEBELOW", (0, 0), (-1, 0), 0.6, ACCENT),
        ("LINEBELOW", (0, 1), (-1, -1), 0.3, RULE),
        ("LEFTPADDING", (0, 0), (-1, -1), 2.5), ("RIGHTPADDING", (0, 0), (-1, -1), 2.5),
        ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
    ])


# ---------------------------------------------------------------- Zahlung
def _payment(inv: Invoice) -> list:
    rows: list[tuple[str, str]] = []
    for i, pm in enumerate(inv.payment_means):
        label = codes.label(codes.PAYMENT_MEANS, pm.code)
        if pm.text and pm.text not in label:
            label = f"{label} – {pm.text}" if label else pm.text
        prefix = f"Zahlungsweg {i + 1}" if len(inv.payment_means) > 1 else "Zahlungsart"
        rows.append((prefix, t(label)))
        if pm.iban:
            rows.append(("IBAN / Konto", f"<b>{t(fmt.iban(pm.iban))}</b>"))
        if pm.bic:
            rows.append(("BIC", t(pm.bic)))
        if pm.account_name:
            rows.append(("Kontoinhaber", t(pm.account_name)))
        if pm.card_number:
            rows.append(("Karte", t(pm.card_number) + (f" ({t(pm.card_holder)})" if pm.card_holder else "")))
        if pm.debit_account:
            rows.append(("Belastetes Konto", t(fmt.iban(pm.debit_account))))
    if inv.payment_reference:
        rows.append(("Verwendungszweck", f"<b>{t(inv.payment_reference)}</b>"))
    if inv.due_date:
        rows.append(("Fällig am", fmt.day(inv.due_date)))
    if inv.mandate_ref:
        rows.append(("Mandatsreferenz", t(inv.mandate_ref)))
    if inv.creditor_id:
        rows.append(("Gläubiger-ID", t(inv.creditor_id)))
    if inv.payment_terms:
        rows.append(("Zahlungsbedingungen", t(inv.payment_terms)))
    tbl = _kv_table(rows, 34 * mm, CONTENT_W)
    if not tbl:
        return []
    return _section("Zahlungsinformationen") + [tbl]


# ---------------------------------------------------------------- weitere Angaben
def _two_col(blocks: list[tuple[str, list]]) -> list:
    """Kästen mit Überschrift paarweise nebeneinander."""
    blocks = [(title, content) for title, content in blocks if content]
    if not blocks:
        return []
    col_w = (CONTENT_W - 6 * mm) / 2
    out = []
    for i in range(0, len(blocks), 2):
        pair = blocks[i:i + 2]
        cells = []
        for title, content in pair:
            cells.append([p(t(title), S_H2), Spacer(1, 1 * mm)] + content)
        # Kästen werden nicht über Seiten geteilt (geteilte Zeilen verrutschen in ReportLab).
        # Ausnahme: ein Kasten ist so hoch, dass er nicht auf eine Seite passt → untereinander setzen.
        heights = [sum(f.wrap(col_w, PAGE_H)[1] for f in cell if hasattr(f, "wrap")) for cell in cells]
        if max(heights) > 200 * mm:
            for cell in cells:
                out.extend(cell)
                out.append(Spacer(1, 4 * mm))
            continue
        if len(cells) == 1:
            cells.append("")
        # erste Spalte enthält den Zwischenraum, damit die Tabelle exakt CONTENT_W breit ist
        tbl = Table([cells], colWidths=[col_w + 6 * mm, col_w], hAlign="LEFT")
        tbl.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (0, -1), 6 * mm),
            ("RIGHTPADDING", (1, 0), (1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 4 * mm),
        ]))
        out.append(KeepTogether([tbl]))
    return out


def _details(inv: Invoice) -> list:
    col_w = (CONTENT_W - 6 * mm) / 2
    label_w = 27 * mm
    blocks: list[tuple[str, list]] = []

    def kv(rows):
        tbl = _kv_table(rows, label_w, col_w)
        return [tbl] if tbl else []

    seller_rows = [("Name", t(inv.seller.name))] if inv.seller.trading_name else []
    blocks.append(("Verkäufer", kv(seller_rows + _party_details(inv.seller, seller=True))))
    blocks.append(("Käufer", kv(_party_details(inv.buyer))))

    if not inv.payee.is_empty():
        rows = [("Name", t(inv.payee.name))] + _party_details(inv.payee)
        blocks.append(("Abweichender Zahlungsempfänger", kv(rows)))
    if not inv.tax_rep.is_empty():
        rows = [("Name", t(inv.tax_rep.name)),
                ("Anschrift", "<br/>".join(t(x) for x in _address_lines(inv.tax_rep)))]
        rows += _party_details(inv.tax_rep)
        blocks.append(("Steuerlicher Vertreter des Verkäufers", kv(rows)))

    dl_rows = []
    if inv.delivery_name:
        dl_rows.append(("Empfänger", t(inv.delivery_name)))
    if not inv.delivery_address.is_empty():
        dl_party = Party(address=inv.delivery_address)
        dl_rows.append(("Anschrift", "<br/>".join(t(x) for x in _address_lines(dl_party))
                        + ("<br/>" + t(codes.country(inv.delivery_address.country))
                           if inv.delivery_address.country.upper() == "DE" else "")))
    if inv.delivery_location_id:
        loc = inv.delivery_location_id
        dl_rows.append(("Lieferort-ID", t(fmt.ident(loc.value, loc.scheme))))
    if inv.delivery_date:
        dl_rows.append(("Lieferdatum", fmt.day(inv.delivery_date)))
    if dl_rows:
        blocks.append(("Lieferung", kv(dl_rows)))

    ref_rows = []
    for pr in inv.preceding:
        ref_rows.append(("Vorausgegangene Rechnung",
                         t(pr.id) + (f" vom {fmt.day(pr.date)}" if pr.date else "")))
    if inv.sales_order_ref:
        ref_rows.append(("Auftragsnummer", t(inv.sales_order_ref)))
    if inv.despatch_ref:
        ref_rows.append(("Lieferschein", t(inv.despatch_ref)))
    if inv.receipt_ref:
        ref_rows.append(("Wareneingang", t(inv.receipt_ref)))
    if inv.tender_ref:
        ref_rows.append(("Vergabe / Los", t(inv.tender_ref)))
    for o in inv.object_refs:
        ref_rows.append(("Objektkennung", t(o.id) + (f" ({t(o.scheme)})" if o.scheme else "")))
    if inv.accounting_ref:
        ref_rows.append(("Buchungsreferenz", t(inv.accounting_ref)))
    if inv.tax_point_date:
        ref_rows.append(("Steuerfälligkeit", fmt.day(inv.tax_point_date)))
    if ref_rows:
        blocks.append(("Weitere Referenzen", kv(ref_rows)))

    return _section("Weitere Angaben") + _two_col(blocks)


def _attachments(inv: Invoice) -> list:
    if not inv.attachments:
        return []
    rows = [[p("Kennung", S_TH), p("Beschreibung", S_TH), p("Datei / Verweis", S_TH), p("Größe", S_TH_R)]]
    for a in inv.attachments:
        where = t(a.filename) if a.filename else ""
        if a.mime:
            where += (" " if where else "") + small(t(a.mime))
        if a.uri:
            where += ("<br/>" if where else "") + small(t(a.uri))
        size = f"{len(a.data) / 1024:,.0f} KB".replace(",", ".") if a.data else ""
        if a.data and len(a.data) < 1024:
            size = f"{len(a.data)} B"
        rows.append([p(t(a.id)), p(t(a.description)), p(where), p(size, S_RIGHT)])
    tbl = Table(rows, colWidths=[38 * mm, CONTENT_W - 118 * mm, 62 * mm, 18 * mm], repeatRows=1)
    tbl.setStyle(_grid_style())
    note = p(small("Eingebettete Anlagen sind diesem PDF als Dateianhang beigefügt "
                   "(im PDF-Programm über die Büroklammer bzw. die Anhang-Leiste öffnen)."))
    return _section("Rechnungsbegründende Unterlagen") + [tbl, Spacer(1, 1.5 * mm), note]


# ---------------------------------------------------------------- Kopf
def _header(inv: Invoice) -> list:
    out = []
    seller = inv.seller
    out.append(p(t(seller.trading_name or seller.name or "Unbekannter Verkäufer"), S_SELLER))
    sub = []
    if seller.trading_name and seller.name:
        sub.append(seller.name)
    sub += _address_lines(seller)
    if seller.address.country.upper() == "DE":
        sub.append("Deutschland")
    contact = [x for x in (seller.contact.phone and f"Tel. {seller.contact.phone}", seller.contact.email) if x]
    out.append(p(t(" · ".join(sub)) + ("<br/>" + t(" · ".join(contact)) if contact else ""), S_SMALL))
    out.append(Spacer(1, 3 * mm))
    out.append(Table([[""]], colWidths=[CONTENT_W], rowHeights=[0.8],
                     style=[("LINEABOVE", (0, 0), (-1, -1), 1.2, ACCENT)]))
    out.append(Spacer(1, 5 * mm))

    # Empfänger links, Rechnungsdaten rechts
    left_w = CONTENT_W * 0.5
    right_w = CONTENT_W - left_w
    buyer_html = _party_block(inv.buyer) or "<i>kein Käufer angegeben</i>"
    if inv.buyer.address.country.upper() == "DE":
        buyer_html += "<br/>Deutschland"
    left = [p("Rechnungsempfänger", S_LABEL), Spacer(1, 1 * mm), p(buyer_html, _style("buyer", 9.5, leading=12.5))]

    info_rows = [
        ("Rechnungsnummer", f"<b>{t(inv.number)}</b>"),
        ("Rechnungsdatum", f"<b>{fmt.day(inv.issue_date)}</b>"),
        ("Fällig am", fmt.day(inv.due_date)),
        ("Leistungszeitraum", fmt.period(inv.period_start, inv.period_end)),
        ("Liefer-/Leistungsdatum", fmt.day(inv.delivery_date)),
        ("Käuferreferenz", t(inv.buyer_reference)),
        ("Bestellnummer", t(inv.order_ref)),
        ("Vertragsnummer", t(inv.contract_ref)),
        ("Projekt", t(" – ".join(x for x in (inv.project_ref, inv.project_name) if x))),
        ("Währung", t(inv.currency)),
    ]
    if inv.buyer_reference and _looks_like_leitweg(inv.buyer_reference):
        info_rows[5] = ("Leitweg-ID", t(inv.buyer_reference))
    info = _kv_table(info_rows, 33 * mm, right_w)
    tbl = Table([[left, info]], colWidths=[left_w, right_w])
    tbl.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"),
                             ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0)]))
    out.append(tbl)
    out.append(Spacer(1, 7 * mm))
    title = _doc_title(inv)
    out.append(p(f"{t(title)} {t(inv.number)}", S_TITLE))
    if inv.type_code and inv.type_code not in ("380",):
        out.append(p(small(f"Rechnungsart {t(codes.label(codes.TYPE_CODES, inv.type_code))}")))
    out.append(Spacer(1, 3 * mm))
    for n in inv.notes:
        prefix = ""
        if n.subject:
            prefix = f'<font color="#5b6472">{t(codes.NOTE_SUBJECTS.get(n.subject, n.subject))}:</font> '
        out.append(p(prefix + t(n.text), _style("note", 8.5, space_after=2)))
    if inv.notes:
        out.append(Spacer(1, 3 * mm))
    return out


def _looks_like_leitweg(s: str) -> bool:
    # Leitweg-ID: Grobadressierung (2–12 Ziffern) - Feinadressierung - Prüfziffer, z. B. 991-12345-67
    parts = s.split("-")
    return len(parts) in (2, 3) and parts[0].isdigit() and parts[-1].isalnum() and len(parts[-1]) == 2


# ---------------------------------------------------------------- Einstieg
def render(inv: Invoice, source_name: str, app_version: str) -> bytes:
    buf = io.BytesIO()
    title = f"{_doc_title(inv)} {inv.number}".strip()
    seller = inv.seller.trading_name or inv.seller.name
    doc = BaseDocTemplate(
        buf, pagesize=A4, leftMargin=MARGIN_X, rightMargin=MARGIN_X, topMargin=16 * mm,
        bottomMargin=20 * mm, title=title + (f" – {seller}" if seller else ""), author=seller,
        subject=f"{fmt.spec_label(inv.customization_id)} ({inv.syntax})",
        creator=f"XRechnung-PDF {app_version}",
    )
    # Rahmen ohne Innenabstand, damit Tabellen (CONTENT_W) und Absätze bündig stehen
    frame = Frame(MARGIN_X, doc.bottomMargin, CONTENT_W, PAGE_H - doc.topMargin - doc.bottomMargin,
                  leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0, id="body")
    doc.addPageTemplates([PageTemplate(id="page", frames=[frame])])
    story: list = []
    story += _header(inv)
    story += _lines_table(inv)
    story.append(Spacer(1, 4 * mm))
    story.append(KeepTogether([_totals(inv)]))
    if inv.allowances_charges:
        story += _section("Nachlässe und Zuschläge auf Belegebene") + _ac_table(inv)
    if inv.tax_breakdown:
        story += _section("Umsatzsteueraufschlüsselung") + _tax_table(inv)
    story += _payment(inv)
    story += _details(inv)
    story += _attachments(inv)

    footer = (f"{fmt.spec_label(inv.customization_id)} · Syntax {inv.syntax} · Quelle: {source_name}")

    class Canvas(_NumberedCanvas):
        footer_left = footer

    doc.build(story, canvasmaker=Canvas)
    return buf.getvalue()
