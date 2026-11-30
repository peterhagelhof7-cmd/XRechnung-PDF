"""Syntax-neutrales Datenmodell einer Rechnung nach EN 16931 / XRechnung.

UBL- und CII-Parser füllen dieselben Klassen; der PDF-Renderer kennt nur dieses Modell.
Beträge bleiben als Decimal (nie float), Datumswerte als datetime.date.
Die BT-/BG-Nummern in den Kommentaren verweisen auf EN 16931-1.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal


@dataclass
class Address:
    line1: str = ""            # BT-35
    line2: str = ""            # BT-36
    line3: str = ""            # BT-162
    city: str = ""             # BT-37
    postcode: str = ""         # BT-38
    subdivision: str = ""      # BT-39
    country: str = ""          # BT-40

    def is_empty(self) -> bool:
        return not any((self.line1, self.line2, self.line3, self.city, self.postcode,
                        self.subdivision, self.country))


@dataclass
class Contact:
    name: str = ""             # BT-41
    phone: str = ""            # BT-42
    email: str = ""            # BT-43

    def is_empty(self) -> bool:
        return not (self.name or self.phone or self.email)


@dataclass
class Identifier:
    value: str
    scheme: str = ""


@dataclass
class Party:
    name: str = ""                         # BT-27 / BT-44 / BT-59 / BT-62 / BT-70
    trading_name: str = ""                 # BT-28 / BT-45
    ids: list[Identifier] = field(default_factory=list)   # BT-29 / BT-46 / BT-60
    legal_id: Identifier | None = None     # BT-30 / BT-47 / BT-61
    vat_id: str = ""                       # BT-31 / BT-48 / BT-63
    tax_number: str = ""                   # BT-32 (Steuernummer)
    legal_info: str = ""                   # BT-33 (Registerangaben)
    endpoint: Identifier | None = None     # BT-34 / BT-49
    address: Address = field(default_factory=Address)
    contact: Contact = field(default_factory=Contact)

    def is_empty(self) -> bool:
        return not (self.name or self.trading_name or self.ids or self.legal_id or self.vat_id
                    or self.tax_number or not self.address.is_empty())


@dataclass
class Note:
    text: str
    subject: str = ""          # BT-21


@dataclass
class DocRef:
    """Verweis auf ein Dokument (Bestellung, Vertrag, Vorrechnung, Anlage …)."""
    id: str
    date: date | None = None
    type_code: str = ""
    scheme: str = ""
    description: str = ""


@dataclass
class Attachment:              # BG-24
    id: str
    description: str = ""
    uri: str = ""
    filename: str = ""
    mime: str = ""
    data: bytes | None = None


@dataclass
class AllowanceCharge:         # BG-20 / BG-21 / BG-27 / BG-28
    is_charge: bool
    amount: Decimal | None = None
    base: Decimal | None = None
    percent: Decimal | None = None
    reason: str = ""
    reason_code: str = ""
    tax_category: str = ""
    tax_rate: Decimal | None = None


@dataclass
class TaxBreakdown:            # BG-23
    category: str
    rate: Decimal | None
    taxable: Decimal | None
    amount: Decimal | None
    exemption_reason: str = ""
    exemption_code: str = ""


@dataclass
class PaymentMeans:            # BG-16
    code: str = ""             # BT-81
    text: str = ""             # BT-82
    iban: str = ""             # BT-84
    account_name: str = ""     # BT-85
    bic: str = ""              # BT-86
    card_number: str = ""      # BT-87
    card_holder: str = ""      # BT-88
    debit_account: str = ""    # BT-91


@dataclass
class Totals:                  # BG-22
    line_total: Decimal | None = None          # BT-106
    allowance_total: Decimal | None = None     # BT-107
    charge_total: Decimal | None = None        # BT-108
    tax_exclusive: Decimal | None = None       # BT-109
    tax_total: Decimal | None = None           # BT-110
    tax_total_accounting: Decimal | None = None  # BT-111
    tax_inclusive: Decimal | None = None       # BT-112
    prepaid: Decimal | None = None             # BT-113
    rounding: Decimal | None = None            # BT-114
    payable: Decimal | None = None             # BT-115


@dataclass
class ItemAttribute:
    name: str
    value: str


@dataclass
class Line:                    # BG-25 (+ XRechnung-Extension: Unterpositionen)
    id: str = ""
    note: str = ""
    quantity: Decimal | None = None
    unit: str = ""
    net_amount: Decimal | None = None
    order_line_ref: str = ""
    object_id: str = ""
    accounting_ref: str = ""
    period_start: date | None = None
    period_end: date | None = None
    allowances_charges: list[AllowanceCharge] = field(default_factory=list)
    net_price: Decimal | None = None           # BT-146
    price_discount: Decimal | None = None      # BT-147
    gross_price: Decimal | None = None         # BT-148
    base_quantity: Decimal | None = None       # BT-149
    base_unit: str = ""                        # BT-150
    tax_category: str = ""
    tax_rate: Decimal | None = None
    name: str = ""                             # BT-153
    description: str = ""                      # BT-154
    seller_item_id: str = ""
    buyer_item_id: str = ""
    standard_item_id: Identifier | None = None
    classifications: list[Identifier] = field(default_factory=list)
    origin_country: str = ""
    attributes: list[ItemAttribute] = field(default_factory=list)
    sub_lines: list["Line"] = field(default_factory=list)
    parent_id: str = ""                        # nur CII (ParentLineID), wird beim Parsen aufgelöst


@dataclass
class Invoice:
    syntax: str = ""                   # "UBL" | "CII"
    root_kind: str = ""                # "Invoice" | "CreditNote" | "CrossIndustryInvoice"
    customization_id: str = ""         # BT-24
    profile_id: str = ""               # BT-23
    number: str = ""                   # BT-1
    issue_date: date | None = None     # BT-2
    type_code: str = ""                # BT-3
    currency: str = ""                 # BT-5
    tax_currency: str = ""             # BT-6
    tax_point_date: date | None = None  # BT-7
    due_date: date | None = None       # BT-9
    buyer_reference: str = ""          # BT-10 (Leitweg-ID)
    project_ref: str = ""              # BT-11
    project_name: str = ""
    contract_ref: str = ""             # BT-12
    order_ref: str = ""                # BT-13
    sales_order_ref: str = ""          # BT-14
    receipt_ref: str = ""              # BT-15
    despatch_ref: str = ""             # BT-16
    tender_ref: str = ""               # BT-17
    object_refs: list[DocRef] = field(default_factory=list)  # BT-18
    accounting_ref: str = ""           # BT-19
    payment_terms: str = ""            # BT-20
    notes: list[Note] = field(default_factory=list)          # BG-1
    preceding: list[DocRef] = field(default_factory=list)    # BG-3
    seller: Party = field(default_factory=Party)             # BG-4
    buyer: Party = field(default_factory=Party)              # BG-7
    payee: Party = field(default_factory=Party)              # BG-10
    tax_rep: Party = field(default_factory=Party)            # BG-11
    delivery_name: str = ""                                  # BT-70
    delivery_location_id: Identifier | None = None           # BT-71
    delivery_date: date | None = None                        # BT-72
    delivery_address: Address = field(default_factory=Address)  # BG-15
    period_start: date | None = None                         # BT-73
    period_end: date | None = None                           # BT-74
    payment_means: list[PaymentMeans] = field(default_factory=list)
    payment_reference: str = ""                              # BT-83
    mandate_ref: str = ""                                    # BT-89
    creditor_id: str = ""                                    # BT-90
    allowances_charges: list[AllowanceCharge] = field(default_factory=list)
    totals: Totals = field(default_factory=Totals)
    tax_breakdown: list[TaxBreakdown] = field(default_factory=list)
    attachments: list[Attachment] = field(default_factory=list)
    lines: list[Line] = field(default_factory=list)
