"""Deutsche Klartexte für Codelisten (Auswahl der in der Praxis relevanten Werte).

Unbekannte Codes werden im PDF unverändert angezeigt – es geht nie eine Information verloren.
"""
from __future__ import annotations

# UNTDID 1001 – Rechnungsart (BT-3)
TYPE_CODES = {
    "71": "Rechnung (Selbstfakturierung/Gutschriftsverfahren)",
    "80": "Belastungsanzeige",
    "81": "Gutschrift (Waren/Dienstleistungen)",
    "82": "Rechnung (Messwerte)",
    "84": "Belastungsanzeige (Finanzanpassung)",
    "102": "Rechnung (Mengen)",
    "130": "Rechnungsdatenblatt",
    "202": "Abschlagsaufstellung",
    "203": "Schlussaufstellung",
    "204": "Zahlungsaufstellung",
    "211": "Abschlagsrechnung (Zwischenaufstellung)",
    "261": "Selbstfakturierte Gutschrift",
    "262": "Konsolidierte Gutschrift",
    "295": "Proforma-Rechnung (Preisänderung)",
    "296": "Gutschrift (Preisänderung)",
    "308": "Delkredere-Gutschrift",
    "325": "Proforma-Rechnung",
    "326": "Teilrechnung",
    "380": "Rechnung",
    "381": "Gutschrift",
    "383": "Belastungsanzeige",
    "384": "Rechnungskorrektur",
    "385": "Konsolidierte Rechnung",
    "386": "Vorauszahlungsrechnung",
    "387": "Mietrechnung",
    "388": "Steuerrechnung",
    "389": "Selbstfakturierte Rechnung (Gutschriftsverfahren)",
    "390": "Delkredere-Rechnung",
    "393": "Factoring-Rechnung",
    "394": "Leasingrechnung",
    "395": "Konsignationsrechnung",
    "396": "Factoring-Gutschrift",
    "420": "Optikerrechnung",
    "456": "Belastungsanzeige (Korrektur)",
    "457": "Storno einer Belastung",
    "458": "Storno einer Gutschrift",
    "527": "Selbstfakturierte Belastungsanzeige",
    "532": "Spediteursgutschrift",
    "553": "Reisebürorechnung",
    "575": "Versicherungsmaklerrechnung",
    "623": "Spediteursrechnung",
    "633": "Hafenkostenrechnung",
    "751": "Rechnungsinformation für Buchungszwecke",
    "780": "Frachtrechnung",
    "817": "Reparaturrechnung",
    "870": "Konsularrechnung",
    "875": "Teilrechnung für Bauleistungen",
    "876": "Teilschlussrechnung für Bauleistungen",
    "877": "Schlussrechnung für Bauleistungen",
    "935": "Zollrechnung",
}

CREDIT_TYPES = {"81", "261", "262", "296", "308", "381", "396", "458", "532"}

# UNTDID 4461 – Zahlungsart (BT-81)
PAYMENT_MEANS = {
    "1": "Nicht definiert",
    "10": "Bargeld",
    "20": "Scheck",
    "30": "Überweisung",
    "31": "Überweisung (Lastschriftverfahren nicht SEPA)",
    "42": "Zahlung auf Bankkonto",
    "48": "Bankkarte",
    "49": "Lastschrift",
    "54": "Kreditkarte",
    "55": "Debitkarte",
    "57": "Dauerauftrag",
    "58": "SEPA-Überweisung",
    "59": "SEPA-Lastschrift",
    "68": "Online-Zahlungsdienst",
    "97": "Verrechnung",
    "ZZZ": "Gegenseitig vereinbart",
}

# UNCL 5305 – Umsatzsteuerkategorie
TAX_CATEGORIES = {
    "S": "Normalsatz",
    "Z": "Nullsatz",
    "E": "Steuerbefreit",
    "AE": "Umkehr der Steuerschuld (Reverse Charge)",
    "K": "Innergemeinschaftliche Lieferung",
    "G": "Ausfuhr (nicht steuerbar in der EU)",
    "O": "Nicht steuerbar",
    "L": "IGIC (Kanarische Inseln)",
    "M": "IPSI (Ceuta/Melilla)",
}

# UNTDID 4451 – Betreff von Bemerkungen (BT-21)
NOTE_SUBJECTS = {
    "AAB": "Zahlungsbedingungen",
    "AAI": "Allgemeine Information",
    "ABL": "Behördliche Information",
    "ACB": "Zusatzinformation",
    "ADU": "Hinweis",
    "CUS": "Zollinformation",
    "PMD": "Zahlungsinformation",
    "PMT": "Zahlungsdetails",
    "REG": "Regulatorische Information",
    "SUR": "Anmerkung des Verkäufers",
    "TXD": "Steuerliche Information",
}

# UN/ECE Rec. 20/21 – Mengeneinheiten (Auswahl)
UNITS = {
    "C62": "Stk", "H87": "Stk", "EA": "Stk", "XPP": "Stk", "PCE": "Stk", "NAR": "Anz.",
    "XPK": "Pkg", "XBX": "Karton", "XCT": "Karton", "XPA": "Pkg", "XBG": "Beutel", "XRO": "Rolle",
    "XPL": "Palette", "XPX": "Palette", "PR": "Paar", "SET": "Satz", "LS": "pauschal", "E48": "Leistung",
    "SEC": "s", "MIN": "min", "HUR": "Std", "DAY": "Tag", "WEE": "Woche", "MON": "Monat",
    "QAN": "Quartal", "ANN": "Jahr",
    "MMT": "mm", "CMT": "cm", "MTR": "m", "KMT": "km", "MTK": "m²", "CMK": "cm²", "MTQ": "m³",
    "LTR": "l", "MLT": "ml", "HLT": "hl", "GRM": "g", "KGM": "kg", "TNE": "t", "MGM": "mg",
    "KWH": "kWh", "MWH": "MWh", "KWT": "kW", "WTT": "W", "MAW": "MW", "MTS": "m/s",
    "P1": "%", "B10": "bit/s", "E34": "GB", "4L": "MB", "2P": "kB", "AD": "Byte",
}

# UNTDID 5189 – Gründe für Nachlässe
ALLOWANCE_REASONS = {
    "41": "Bonus für vorzeitige Arbeiten",
    "42": "Sonstiger Bonus",
    "60": "Herstellerrabatt",
    "62": "Rabatt für Militär",
    "63": "Unfallrabatt",
    "64": "Sondervereinbarung",
    "65": "Rabatt für Produktionsfehler",
    "66": "Rabatt für neuen Lieferanten",
    "67": "Musterrabatt",
    "68": "Rabatt für Lagerabbau",
    "70": "Rabatt für Unterlieferung",
    "71": "Rabatt",
    "88": "Material-/Teuerungszuschlag",
    "95": "Rabatt",
    "100": "Sonderrabatt",
    "102": "Fester Langzeitrabatt",
    "103": "Temporärer Rabatt",
    "104": "Standardrabatt",
    "105": "Jahresumsatzrabatt",
}

# UNTDID 7161 – Gründe für Zuschläge (Auswahl)
CHARGE_REASONS = {
    "AA": "Werbung",
    "AAA": "Telekommunikation",
    "ABK": "Sonstiges",
    "ABL": "Verpackungszuschlag",
    "ADR": "Sonstige Dienstleistungen",
    "ADT": "Abholung",
    "FC": "Frachtkosten",
    "FI": "Finanzierung",
    "LA": "Etikettierung",
    "PC": "Verpackung",
    "SAA": "Montage",
    "TAC": "Prüfung/Test",
    "TV": "Transport",
    "ZZZ": "Gegenseitig vereinbart",
}

COUNTRIES = {
    "DE": "Deutschland", "AT": "Österreich", "CH": "Schweiz", "LI": "Liechtenstein",
    "BE": "Belgien", "BG": "Bulgarien", "CZ": "Tschechien", "DK": "Dänemark", "EE": "Estland",
    "ES": "Spanien", "FI": "Finnland", "FR": "Frankreich", "GB": "Vereinigtes Königreich",
    "GR": "Griechenland", "HR": "Kroatien", "HU": "Ungarn", "IE": "Irland", "IT": "Italien",
    "LT": "Litauen", "LU": "Luxemburg", "LV": "Lettland", "MT": "Malta", "NL": "Niederlande",
    "NO": "Norwegen", "PL": "Polen", "PT": "Portugal", "RO": "Rumänien", "SE": "Schweden",
    "SI": "Slowenien", "SK": "Slowakei", "CY": "Zypern", "US": "USA", "TR": "Türkei",
}

# ISO 6523 ICD / EAS – Kennungsschemata (Auswahl)
SCHEMES = {
    "EM": "E-Mail",
    "0088": "GLN",
    "0160": "GTIN",
    "0060": "DUNS",
    "0204": "Leitweg-ID",
    "9930": "USt-IdNr. DE",
    "9958": "Leitweg-ID",
    "0007": "Org.-Nr. SE",
    "0002": "SIRENE",
    "0009": "SIRET",
    "0192": "Org.-Nr. NO",
    "0208": "Unternehmensnr. BE",
    "9915": "USt-IdNr. AT",
    "SEPA": "Gläubiger-ID",
    "XR01": "DiGA-VE-ID",
    "XR03": "IK-Nummer",
}

# UNTDID 1153 – Referenzarten für Objektkennungen (Auswahl)
DOCUMENT_TYPES = {
    "50": "Ausschreibung/Los",
    "130": "Rechnungsdatenblatt",
    "916": "Rechnungsbegründende Unterlage",
}


def label(table: dict[str, str], code: str) -> str:
    """'Klartext (Code)' – oder nur der Code, wenn unbekannt."""
    if not code:
        return ""
    name = table.get(code) or table.get(code.upper())
    return f"{name} ({code})" if name else code


def unit(code: str) -> str:
    if not code:
        return ""
    return UNITS.get(code) or UNITS.get(code.upper()) or code


def country(code: str) -> str:
    return COUNTRIES.get(code.upper(), code) if code else ""


def scheme(code: str) -> str:
    return SCHEMES.get(code, code) if code else ""
