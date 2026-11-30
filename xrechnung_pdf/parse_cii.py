"""Parser für XRechnung / ZUGFeRD / Factur-X in UN/CEFACT-CII-Syntax (D16B)."""
from __future__ import annotations

from .model import (Address, AllowanceCharge, Attachment, Contact, DocRef, Identifier, Invoice,
                    ItemAttribute, Line, Note, Party, PaymentMeans, TaxBreakdown)
from .parse_ubl import decode_b64
from .xmlutil import X, parse_cii_date, to_bool


def _date(x: X, path: str) -> object:
    d = x.find(path)
    if not d:
        return None
    return parse_cii_date(d.text(), d.attr("format"))


def _address(a: X) -> Address:
    return Address(
        line1=a.text("ram:LineOne"),
        line2=a.text("ram:LineTwo"),
        line3=a.text("ram:LineThree"),
        city=a.text("ram:CityName"),
        postcode=a.text("ram:PostcodeCode"),
        subdivision=a.text("ram:CountrySubDivisionName"),
        country=a.text("ram:CountryID"),
    )


def _ident(x: X) -> Identifier | None:
    v = x.text()
    return Identifier(v, x.attr("schemeID")) if v else None


def _party(p: X) -> Party:
    party = Party()
    if not p:
        return party
    party.name = p.text("ram:Name")
    party.trading_name = p.text("ram:SpecifiedLegalOrganization/ram:TradingBusinessName")
    if party.name == party.trading_name:
        party.trading_name = ""
    for tag in ("ram:ID", "ram:GlobalID"):
        for pid in p.all(tag):
            ident = _ident(pid)
            if ident:
                party.ids.append(ident)
    party.legal_id = _ident(p.find("ram:SpecifiedLegalOrganization/ram:ID"))
    party.legal_info = p.text("ram:Description")
    for reg in p.all("ram:SpecifiedTaxRegistration/ram:ID"):
        if reg.attr("schemeID").upper() == "VA":
            party.vat_id = party.vat_id or reg.text()
        else:
            party.tax_number = party.tax_number or reg.text()
    party.endpoint = _ident(p.find("ram:URIUniversalCommunication/ram:URIID"))
    party.address = _address(p.find("ram:PostalTradeAddress"))
    c = p.find("ram:DefinedTradeContact")
    name = c.text("ram:PersonName")
    dept = c.text("ram:DepartmentName")
    if dept:
        name = f"{name} ({dept})" if name else dept
    party.contact = Contact(name, c.text("ram:TelephoneUniversalCommunication/ram:CompleteNumber"),
                            c.text("ram:EmailURIUniversalCommunication/ram:URIID"))
    return party


def _allowance_charge(ac: X) -> AllowanceCharge:
    return AllowanceCharge(
        is_charge=to_bool(ac.text("ram:ChargeIndicator/udt:Indicator")),
        amount=ac.dec("ram:ActualAmount"),
        base=ac.dec("ram:BasisAmount"),
        percent=ac.dec("ram:CalculationPercent"),
        reason=ac.text("ram:Reason"),
        reason_code=ac.text("ram:ReasonCode"),
        tax_category=ac.text("ram:CategoryTradeTax/ram:CategoryCode"),
        tax_rate=ac.dec("ram:CategoryTradeTax/ram:RateApplicablePercent"),
    )


def _line(li: X) -> Line:
    doc = li.find("ram:AssociatedDocumentLineDocument")
    prod = li.find("ram:SpecifiedTradeProduct")
    agr = li.find("ram:SpecifiedLineTradeAgreement")
    dlv = li.find("ram:SpecifiedLineTradeDelivery")
    stl = li.find("ram:SpecifiedLineTradeSettlement")
    line = Line(
        id=doc.text("ram:LineID"),
        parent_id=doc.text("ram:ParentLineID"),
        note="\n".join(doc.texts("ram:IncludedNote/ram:Content")),
        quantity=dlv.dec("ram:BilledQuantity"),
        unit=dlv.attr("unitCode", "ram:BilledQuantity"),
        net_amount=stl.dec("ram:SpecifiedTradeSettlementLineMonetarySummation/ram:LineTotalAmount"),
        order_line_ref=agr.text("ram:BuyerOrderReferencedDocument/ram:LineID"),
        object_id=stl.text("ram:AdditionalReferencedDocument/ram:IssuerAssignedID"),
        accounting_ref=stl.text("ram:ReceivableSpecifiedTradeAccountingAccount/ram:ID"),
        period_start=_date(stl, "ram:BillingSpecifiedPeriod/ram:StartDateTime/udt:DateTimeString"),
        period_end=_date(stl, "ram:BillingSpecifiedPeriod/ram:EndDateTime/udt:DateTimeString"),
        tax_category=stl.text("ram:ApplicableTradeTax/ram:CategoryCode"),
        tax_rate=stl.dec("ram:ApplicableTradeTax/ram:RateApplicablePercent"),
        name=prod.text("ram:Name"),
        description=prod.text("ram:Description"),
        seller_item_id=prod.text("ram:SellerAssignedID"),
        buyer_item_id=prod.text("ram:BuyerAssignedID"),
        standard_item_id=_ident(prod.find("ram:GlobalID")),
        origin_country=prod.text("ram:OriginTradeCountry/ram:ID"),
    )
    line.allowances_charges = [_allowance_charge(a) for a in stl.all("ram:SpecifiedTradeAllowanceCharge")]
    for cc in prod.all("ram:DesignatedProductClassification/ram:ClassCode"):
        if cc.text():
            line.classifications.append(Identifier(cc.text(), cc.attr("listID")))
    for ch in prod.all("ram:ApplicableProductCharacteristic"):
        line.attributes.append(ItemAttribute(ch.text("ram:Description"), ch.text("ram:Value")))
    net = agr.find("ram:NetPriceProductTradePrice")
    gross = agr.find("ram:GrossPriceProductTradePrice")
    line.net_price = net.dec("ram:ChargeAmount")
    line.gross_price = gross.dec("ram:ChargeAmount")
    line.price_discount = gross.dec("ram:AppliedTradeAllowanceCharge/ram:ActualAmount")
    bq = net.find("ram:BasisQuantity") or gross.find("ram:BasisQuantity")
    line.base_quantity = bq.dec()
    line.base_unit = bq.attr("unitCode")
    return line


def _nest(lines: list[Line]) -> list[Line]:
    """ParentLineID (ZUGFeRD EXTENDED / XRechnung-Extension) in Baumstruktur überführen."""
    if not any(ln.parent_id for ln in lines):
        return lines
    by_id = {ln.id: ln for ln in lines if ln.id}
    top: list[Line] = []
    for ln in lines:
        parent = by_id.get(ln.parent_id) if ln.parent_id else None
        if parent is not None and parent is not ln:
            parent.sub_lines.append(ln)
        else:
            top.append(ln)
    return top


def parse(root: X) -> Invoice:
    inv = Invoice(syntax="CII", root_kind="CrossIndustryInvoice")
    ctx = root.find("rsm:ExchangedDocumentContext")
    inv.customization_id = ctx.text("ram:GuidelineSpecifiedDocumentContextParameter/ram:ID")
    inv.profile_id = ctx.text("ram:BusinessProcessSpecifiedDocumentContextParameter/ram:ID")

    doc = root.find("rsm:ExchangedDocument")
    inv.number = doc.text("ram:ID")
    inv.type_code = doc.text("ram:TypeCode")
    inv.issue_date = _date(doc, "ram:IssueDateTime/udt:DateTimeString")
    for n in doc.all("ram:IncludedNote"):
        text = n.text("ram:Content")
        if text:
            inv.notes.append(Note(text, n.text("ram:SubjectCode")))

    tx = root.find("rsm:SupplyChainTradeTransaction")
    agr = tx.find("ram:ApplicableHeaderTradeAgreement")
    dlv = tx.find("ram:ApplicableHeaderTradeDelivery")
    stl = tx.find("ram:ApplicableHeaderTradeSettlement")

    inv.buyer_reference = agr.text("ram:BuyerReference")
    inv.seller = _party(agr.find("ram:SellerTradeParty"))
    inv.buyer = _party(agr.find("ram:BuyerTradeParty"))
    inv.tax_rep = _party(agr.find("ram:SellerTaxRepresentativeTradeParty"))
    inv.sales_order_ref = agr.text("ram:SellerOrderReferencedDocument/ram:IssuerAssignedID")
    inv.order_ref = agr.text("ram:BuyerOrderReferencedDocument/ram:IssuerAssignedID")
    inv.contract_ref = agr.text("ram:ContractReferencedDocument/ram:IssuerAssignedID")
    inv.project_ref = agr.text("ram:SpecifiedProcuringProject/ram:ID")
    inv.project_name = agr.text("ram:SpecifiedProcuringProject/ram:Name")
    for ad in agr.all("ram:AdditionalReferencedDocument"):
        tc = ad.text("ram:TypeCode")
        if tc == "50":                                   # BT-17 Vergabe-/Losnummer
            inv.tender_ref = inv.tender_ref or ad.text("ram:IssuerAssignedID")
            continue
        if tc == "130":                                  # BT-18 Objektkennung
            inv.object_refs.append(DocRef(ad.text("ram:IssuerAssignedID"),
                                          scheme=ad.text("ram:ReferenceTypeCode"), type_code="130"))
            continue
        bo = ad.find("ram:AttachmentBinaryObject")
        inv.attachments.append(Attachment(
            id=ad.text("ram:IssuerAssignedID"),
            description=ad.text("ram:Name"),
            uri=ad.text("ram:URIID"),
            filename=bo.attr("filename"),
            mime=bo.attr("mimeCode"),
            data=decode_b64(bo.el.text) if bo else None,
        ))

    ship = dlv.find("ram:ShipToTradeParty")
    inv.delivery_name = ship.text("ram:Name")
    inv.delivery_location_id = _ident(ship.find("ram:GlobalID")) or _ident(ship.find("ram:ID"))
    inv.delivery_address = _address(ship.find("ram:PostalTradeAddress"))
    inv.delivery_date = _date(dlv, "ram:ActualDeliverySupplyChainEvent/ram:OccurrenceDateTime/udt:DateTimeString")
    inv.despatch_ref = dlv.text("ram:DespatchAdviceReferencedDocument/ram:IssuerAssignedID")
    inv.receipt_ref = dlv.text("ram:ReceivingAdviceReferencedDocument/ram:IssuerAssignedID")

    inv.creditor_id = stl.text("ram:CreditorReferenceID")
    inv.payment_reference = stl.text("ram:PaymentReference")
    inv.currency = stl.text("ram:InvoiceCurrencyCode")
    inv.tax_currency = stl.text("ram:TaxCurrencyCode")
    inv.payee = _party(stl.find("ram:PayeeTradeParty"))
    for pm in stl.all("ram:SpecifiedTradeSettlementPaymentMeans"):
        acct = pm.find("ram:PayeePartyCreditorFinancialAccount")
        inv.payment_means.append(PaymentMeans(
            code=pm.text("ram:TypeCode"),
            text=pm.text("ram:Information"),
            iban=acct.text("ram:IBANID") or acct.text("ram:ProprietaryID"),
            account_name=acct.text("ram:AccountName"),
            bic=pm.text("ram:PayeeSpecifiedCreditorFinancialInstitution/ram:BICID"),
            card_number=pm.text("ram:ApplicableTradeSettlementFinancialCard/ram:ID"),
            card_holder=pm.text("ram:ApplicableTradeSettlementFinancialCard/ram:CardholderName"),
            debit_account=pm.text("ram:PayerPartyDebtorFinancialAccount/ram:IBANID"),
        ))
    for tax in stl.all("ram:ApplicableTradeTax"):
        inv.tax_breakdown.append(TaxBreakdown(
            category=tax.text("ram:CategoryCode"),
            rate=tax.dec("ram:RateApplicablePercent"),
            taxable=tax.dec("ram:BasisAmount"),
            amount=tax.dec("ram:CalculatedAmount"),
            exemption_reason=tax.text("ram:ExemptionReason"),
            exemption_code=tax.text("ram:ExemptionReasonCode"),
        ))
        inv.tax_point_date = inv.tax_point_date or _date(tax, "ram:TaxPointDate/udt:DateString")
    inv.period_start = _date(stl, "ram:BillingSpecifiedPeriod/ram:StartDateTime/udt:DateTimeString")
    inv.period_end = _date(stl, "ram:BillingSpecifiedPeriod/ram:EndDateTime/udt:DateTimeString")
    inv.allowances_charges = [_allowance_charge(a) for a in stl.all("ram:SpecifiedTradeAllowanceCharge")]

    terms: list[str] = []
    for pt in stl.all("ram:SpecifiedTradePaymentTerms"):
        if pt.text("ram:Description"):
            terms.append(pt.text("ram:Description"))
        inv.due_date = inv.due_date or _date(pt, "ram:DueDateDateTime/udt:DateTimeString")
        inv.mandate_ref = inv.mandate_ref or pt.text("ram:DirectDebitMandateID")
    inv.payment_terms = "\n".join(terms)

    ms = stl.find("ram:SpecifiedTradeSettlementHeaderMonetarySummation")
    t = inv.totals
    t.line_total = ms.dec("ram:LineTotalAmount")
    t.charge_total = ms.dec("ram:ChargeTotalAmount")
    t.allowance_total = ms.dec("ram:AllowanceTotalAmount")
    t.tax_exclusive = ms.dec("ram:TaxBasisTotalAmount")
    for tt in ms.all("ram:TaxTotalAmount"):
        cur = tt.attr("currencyID")
        if inv.tax_currency and cur == inv.tax_currency and cur != inv.currency:
            t.tax_total_accounting = tt.dec()
        else:
            t.tax_total = tt.dec()
    t.rounding = ms.dec("ram:RoundingAmount")
    t.tax_inclusive = ms.dec("ram:GrandTotalAmount")
    t.prepaid = ms.dec("ram:TotalPrepaidAmount")
    t.payable = ms.dec("ram:DuePayableAmount")

    for ref in stl.all("ram:InvoiceReferencedDocument"):
        inv.preceding.append(DocRef(ref.text("ram:IssuerAssignedID"),
                                    _date(ref, "ram:FormattedIssueDateTime/qdt:DateTimeString")))
    inv.accounting_ref = stl.text("ram:ReceivableSpecifiedTradeAccountingAccount/ram:ID")

    inv.lines = _nest([_line(li) for li in tx.all("ram:IncludedSupplyChainTradeLineItem")])
    return inv
