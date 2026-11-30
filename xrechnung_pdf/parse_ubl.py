"""Parser für XRechnung in UBL-Syntax (Invoice und CreditNote)."""
from __future__ import annotations

import base64
import binascii

from .model import (Address, AllowanceCharge, Attachment, Contact, DocRef, Identifier, Invoice,
                    ItemAttribute, Line, Note, Party, PaymentMeans, TaxBreakdown)
from .xmlutil import X, parse_iso_date, to_bool


def _address(a: X) -> Address:
    return Address(
        line1=a.text("cbc:StreetName"),
        line2=a.text("cbc:AdditionalStreetName"),
        line3=a.text("cac:AddressLine/cbc:Line"),
        city=a.text("cbc:CityName"),
        postcode=a.text("cbc:PostalZone"),
        subdivision=a.text("cbc:CountrySubentity"),
        country=a.text("cac:Country/cbc:IdentificationCode"),
    )


def _ident(x: X) -> Identifier | None:
    v = x.text()
    return Identifier(v, x.attr("schemeID")) if v else None


def _party(p: X, inv: Invoice | None = None) -> Party:
    party = Party()
    if not p:
        return party
    party.name = p.text("cac:PartyLegalEntity/cbc:RegistrationName")
    party.trading_name = p.text("cac:PartyName/cbc:Name")
    if not party.name:
        party.name, party.trading_name = party.trading_name, ""
    if party.name == party.trading_name:
        party.trading_name = ""
    for pid in p.all("cac:PartyIdentification/cbc:ID"):
        ident = _ident(pid)
        if not ident:
            continue
        if ident.scheme.upper() == "SEPA" and inv is not None:
            inv.creditor_id = ident.value          # BT-90 Gläubiger-ID
        else:
            party.ids.append(ident)
    party.legal_id = _ident(p.find("cac:PartyLegalEntity/cbc:CompanyID"))
    party.legal_info = p.text("cac:PartyLegalEntity/cbc:CompanyLegalForm")
    for ts in p.all("cac:PartyTaxScheme"):
        cid = ts.text("cbc:CompanyID")
        if ts.text("cac:TaxScheme/cbc:ID").upper() == "VAT":
            party.vat_id = party.vat_id or cid
        else:
            party.tax_number = party.tax_number or cid
    party.endpoint = _ident(p.find("cbc:EndpointID"))
    party.address = _address(p.find("cac:PostalAddress"))
    c = p.find("cac:Contact")
    party.contact = Contact(c.text("cbc:Name"), c.text("cbc:Telephone"), c.text("cbc:ElectronicMail"))
    return party


def _allowance_charge(ac: X, tax_path: str = "cac:TaxCategory") -> AllowanceCharge:
    return AllowanceCharge(
        is_charge=to_bool(ac.text("cbc:ChargeIndicator")),
        amount=ac.dec("cbc:Amount"),
        base=ac.dec("cbc:BaseAmount"),
        percent=ac.dec("cbc:MultiplierFactorNumeric"),
        reason=ac.text("cbc:AllowanceChargeReason"),
        reason_code=ac.text("cbc:AllowanceChargeReasonCode"),
        tax_category=ac.text(f"{tax_path}/cbc:ID"),
        tax_rate=ac.dec(f"{tax_path}/cbc:Percent"),
    )


def decode_b64(s: str) -> bytes | None:
    s = "".join((s or "").split())
    if not s:
        return None
    try:
        return base64.b64decode(s, validate=False)
    except (binascii.Error, ValueError):
        return None


def _line(ln: X, credit: bool) -> Line:
    qty_path = "cbc:CreditedQuantity" if credit else "cbc:InvoicedQuantity"
    line = Line(
        id=ln.text("cbc:ID"),
        note="\n".join(ln.texts("cbc:Note")),
        quantity=ln.dec(qty_path),
        unit=ln.attr("unitCode", qty_path),
        net_amount=ln.dec("cbc:LineExtensionAmount"),
        accounting_ref=ln.text("cbc:AccountingCost"),
        period_start=parse_iso_date(ln.text("cac:InvoicePeriod/cbc:StartDate")),
        period_end=parse_iso_date(ln.text("cac:InvoicePeriod/cbc:EndDate")),
        order_line_ref=ln.text("cac:OrderLineReference/cbc:LineID"),
        object_id=ln.text("cac:DocumentReference/cbc:ID"),
    )
    line.allowances_charges = [_allowance_charge(a) for a in ln.all("cac:AllowanceCharge")]
    item = ln.find("cac:Item")
    line.name = item.text("cbc:Name")
    line.description = item.text("cbc:Description")
    line.seller_item_id = item.text("cac:SellersItemIdentification/cbc:ID")
    line.buyer_item_id = item.text("cac:BuyersItemIdentification/cbc:ID")
    line.standard_item_id = _ident(item.find("cac:StandardItemIdentification/cbc:ID"))
    line.origin_country = item.text("cac:OriginCountry/cbc:IdentificationCode")
    for cc in item.all("cac:CommodityClassification/cbc:ItemClassificationCode"):
        if cc.text():
            line.classifications.append(Identifier(cc.text(), cc.attr("listID")))
    line.tax_category = item.text("cac:ClassifiedTaxCategory/cbc:ID")
    line.tax_rate = item.dec("cac:ClassifiedTaxCategory/cbc:Percent")
    for prop in item.all("cac:AdditionalItemProperty"):
        line.attributes.append(ItemAttribute(prop.text("cbc:Name"), prop.text("cbc:Value")))
    price = ln.find("cac:Price")
    line.net_price = price.dec("cbc:PriceAmount")
    line.base_quantity = price.dec("cbc:BaseQuantity")
    line.base_unit = price.attr("unitCode", "cbc:BaseQuantity")
    line.price_discount = price.dec("cac:AllowanceCharge/cbc:Amount")
    line.gross_price = price.dec("cac:AllowanceCharge/cbc:BaseAmount")
    # XRechnung-Extension: verschachtelte Unterpositionen
    sub_tag = "cac:SubCreditNoteLine" if credit else "cac:SubInvoiceLine"
    line.sub_lines = [_line(s, credit) for s in ln.all(sub_tag)]
    return line


def parse(root: X, root_kind: str) -> Invoice:
    credit = root_kind == "CreditNote"
    inv = Invoice(syntax="UBL", root_kind=root_kind)
    inv.customization_id = root.text("cbc:CustomizationID")
    inv.profile_id = root.text("cbc:ProfileID")
    inv.number = root.text("cbc:ID")
    inv.issue_date = parse_iso_date(root.text("cbc:IssueDate"))
    inv.type_code = root.text("cbc:CreditNoteTypeCode" if credit else "cbc:InvoiceTypeCode")
    inv.currency = root.text("cbc:DocumentCurrencyCode")
    inv.tax_currency = root.text("cbc:TaxCurrencyCode")
    inv.tax_point_date = parse_iso_date(root.text("cbc:TaxPointDate"))
    inv.due_date = parse_iso_date(root.text("cbc:DueDate")) or parse_iso_date(
        root.text("cac:PaymentMeans/cbc:PaymentDueDate"))
    inv.buyer_reference = root.text("cbc:BuyerReference")
    inv.accounting_ref = root.text("cbc:AccountingCost")

    for n in root.texts("cbc:Note"):
        subject = ""
        # Konvention aus EN 16931 UBL-Binding: "#AAC#Text"
        if n.startswith("#") and n.count("#") >= 2:
            _, subject, rest = n.split("#", 2)
            n = rest.strip()
        inv.notes.append(Note(n, subject))

    inv.period_start = parse_iso_date(root.text("cac:InvoicePeriod/cbc:StartDate"))
    inv.period_end = parse_iso_date(root.text("cac:InvoicePeriod/cbc:EndDate"))
    inv.order_ref = root.text("cac:OrderReference/cbc:ID")
    inv.sales_order_ref = root.text("cac:OrderReference/cbc:SalesOrderID")
    for br in root.all("cac:BillingReference/cac:InvoiceDocumentReference"):
        inv.preceding.append(DocRef(br.text("cbc:ID"), parse_iso_date(br.text("cbc:IssueDate"))))
    inv.despatch_ref = root.text("cac:DespatchDocumentReference/cbc:ID")
    inv.receipt_ref = root.text("cac:ReceiptDocumentReference/cbc:ID")
    inv.tender_ref = root.text("cac:OriginatorDocumentReference/cbc:ID")
    inv.contract_ref = root.text("cac:ContractDocumentReference/cbc:ID")
    inv.project_ref = root.text("cac:ProjectReference/cbc:ID")

    for ad in root.all("cac:AdditionalDocumentReference"):
        if ad.text("cbc:DocumentTypeCode") == "130":        # BT-18 Objektkennung
            inv.object_refs.append(DocRef(ad.text("cbc:ID"), scheme=ad.attr("schemeID", "cbc:ID"),
                                          type_code="130"))
            continue
        bo = ad.find("cac:Attachment/cbc:EmbeddedDocumentBinaryObject")
        inv.attachments.append(Attachment(
            id=ad.text("cbc:ID"),
            description=ad.text("cbc:DocumentDescription"),
            uri=ad.text("cac:Attachment/cac:ExternalReference/cbc:URI"),
            filename=bo.attr("filename"),
            mime=bo.attr("mimeCode"),
            data=decode_b64(bo.el.text) if bo else None,
        ))

    inv.seller = _party(root.find("cac:AccountingSupplierParty/cac:Party"), inv)
    inv.buyer = _party(root.find("cac:AccountingCustomerParty/cac:Party"))
    inv.payee = _party(root.find("cac:PayeeParty"), inv)
    inv.tax_rep = _party(root.find("cac:TaxRepresentativeParty"))

    dl = root.find("cac:Delivery")
    inv.delivery_date = parse_iso_date(dl.text("cbc:ActualDeliveryDate"))
    inv.delivery_location_id = _ident(dl.find("cac:DeliveryLocation/cbc:ID"))
    inv.delivery_address = _address(dl.find("cac:DeliveryLocation/cac:Address"))
    inv.delivery_name = dl.text("cac:DeliveryParty/cac:PartyName/cbc:Name")

    for pm in root.all("cac:PaymentMeans"):
        inv.payment_means.append(PaymentMeans(
            code=pm.text("cbc:PaymentMeansCode"),
            text=pm.attr("name", "cbc:PaymentMeansCode"),
            iban=pm.text("cac:PayeeFinancialAccount/cbc:ID"),
            account_name=pm.text("cac:PayeeFinancialAccount/cbc:Name"),
            bic=pm.text("cac:PayeeFinancialAccount/cac:FinancialInstitutionBranch/cbc:ID"),
            card_number=pm.text("cac:CardAccount/cbc:PrimaryAccountNumberID"),
            card_holder=pm.text("cac:CardAccount/cbc:HolderName"),
            debit_account=pm.text("cac:PaymentMandate/cac:PayerFinancialAccount/cbc:ID"),
        ))
        inv.payment_reference = inv.payment_reference or pm.text("cbc:PaymentID")
        inv.mandate_ref = inv.mandate_ref or pm.text("cac:PaymentMandate/cbc:ID")
    inv.payment_terms = "\n".join(root.texts("cac:PaymentTerms/cbc:Note"))

    inv.allowances_charges = [_allowance_charge(a) for a in root.all("cac:AllowanceCharge")]

    for tt in root.all("cac:TaxTotal"):
        amount = tt.dec("cbc:TaxAmount")
        cur = tt.attr("currencyID", "cbc:TaxAmount")
        if inv.tax_currency and cur == inv.tax_currency and cur != inv.currency:
            inv.totals.tax_total_accounting = amount     # BT-111
            continue
        inv.totals.tax_total = amount
        for st in tt.all("cac:TaxSubtotal"):
            inv.tax_breakdown.append(TaxBreakdown(
                category=st.text("cac:TaxCategory/cbc:ID"),
                rate=st.dec("cac:TaxCategory/cbc:Percent"),
                taxable=st.dec("cbc:TaxableAmount"),
                amount=st.dec("cbc:TaxAmount"),
                exemption_reason=st.text("cac:TaxCategory/cbc:TaxExemptionReason"),
                exemption_code=st.text("cac:TaxCategory/cbc:TaxExemptionReasonCode"),
            ))

    mt = root.find("cac:LegalMonetaryTotal")
    t = inv.totals
    t.line_total = mt.dec("cbc:LineExtensionAmount")
    t.tax_exclusive = mt.dec("cbc:TaxExclusiveAmount")
    t.tax_inclusive = mt.dec("cbc:TaxInclusiveAmount")
    t.allowance_total = mt.dec("cbc:AllowanceTotalAmount")
    t.charge_total = mt.dec("cbc:ChargeTotalAmount")
    t.prepaid = mt.dec("cbc:PrepaidAmount")
    t.rounding = mt.dec("cbc:PayableRoundingAmount")
    t.payable = mt.dec("cbc:PayableAmount")

    line_tag = "cac:CreditNoteLine" if credit else "cac:InvoiceLine"
    inv.lines = [_line(ln, credit) for ln in root.all(line_tag)]
    return inv
