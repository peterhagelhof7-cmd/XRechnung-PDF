# Entscheidungen und Erkenntnisse

## 2026-12-01 – v0.1.0

**Vorgaben des Users:** Windows-EXE, nur Oberfläche (kein CLI); Eingabe UBL + CII + ZUGFeRD-PDF;
Ausgabe lesbare Rechnung mit eingebetteter Original-XML.

### Technik
- **Python 3.12 + tkinter + ReportLab + pypdf, PyInstaller-Onefile** – gleiches Muster wie
  UTM-Config-Export / RMM-infogetter. EXE ≈ 21 MB.
- **Eigene Parser + eigenes Layout statt KoSIT-Visualisierung.** Die offizielle
  xrechnung-visualization braucht XSLT 2.0 (Saxon/Java) und für PDF zusätzlich Apache FOP –
  das wäre eine Java-Laufzeit in der EXE (> 100 MB). Eigene Parser decken beide Syntaxen über
  ein gemeinsames Modell ab; Absicherung über Tests gegen die offiziellen Beispiele (s. u.).
- **XML-Parser:** stdlib `xml.etree` (expat). Externe Entitäten werden nicht aufgelöst (Test
  `test_external_entities_not_resolved`), Entity-Expansion ist durch expat ≥ 2.4 begrenzt.
  Daher kein defusedxml als zusätzliche Abhängigkeit.
- **Schrift:** Arial wird zur Laufzeit aus `%WINDIR%\Fonts` eingebunden (Umlaute, €, osteurop.
  Zeichen); nicht mitgeliefert (Lizenz). Fallback Helvetica.
- **Anhänge** werden mit pypdf als normale PDF-Dateianhänge eingebettet; sind Anlagen vorhanden,
  öffnet das PDF mit eingeblendeter Anhang-Leiste (`/PageMode /UseAttachments`), damit sie nicht
  übersehen werden. Kein PDF/A-3 (nicht gefordert; wäre ein eigener Ausbauschritt).
- **Ausgabename** `<Name>_XRechnung.pdf`: Lieferanten schicken oft `rechnung.xml` + `rechnung.pdf`
  zusammen – `<Name>.pdf` würde deren PDF überschreiben. Schreiben atomar (Temp-Datei + replace).
- Start mit Dateien als Argument (Ziehen auf EXE / „Öffnen mit“) wandelt sofort um – das ist
  Fensterbedienung, kein CLI.

### Darstellung
- Beträge werden **nicht gerundet**: angezeigt wird mindestens 2 Nachkommastellen, mehr nur wenn
  die XML mehr enthält (z. B. Einzelpreis 158,125).
- Codelisten (Rechnungsart, Zahlungsart, Steuerkategorie, Einheiten, Gründe) als „Klartext (Code)“;
  unbekannte Codes erscheinen unverändert. Bewusst weggelassen wurden Codes, deren Bedeutung ich nicht
  sicher belegen konnte (z. B. Bemerkungsbetreff AAC, AAK), statt eine falsche Übersetzung zu zeigen.
- „Käuferreferenz“ wird als „Leitweg-ID“ beschriftet, wenn der Wert wie eine Leitweg-ID aussieht.
- Unterpositionen: UBL über verschachtelte `SubInvoiceLine`, CII über `ParentLineID` → beides wird
  zur selben Baumstruktur und eingerückt dargestellt.

### Tests (`tests\test_conversion.py`, 208 grün)
- KoSIT-Testsuite v2026-08-31 (XRechnung 3.0.2): alle 86 Dateien → PDF; geprüft werden
  Rechnungsnummer, Zahlbetrag, jeder Positionsbetrag im Text, Original-XML byte-genau eingebettet,
  Anzahl Anlagen.
- **UBL ↔ CII-Abgleich:** dieselbe Rechnung in beiden Syntaxen muss gleiche Kernwerte liefern
  (Kopf, Summen, Positionen, USt, Anlagen, Zahlungswege) – fängt Mapping-Fehler in einem der Parser.
- ZUGFeRD 2.5.2-Beispiele (Mustang-Projekt, festgenagelter Commit): alle 61 Rechnungs-PDFs;
  Negativfälle mit klarer Meldung: PDF ohne XML, ZUGFeRD 1.0, Order-X.
- GUI-Smoke-Test (Stapel mit 2 guten + 1 schlechter Datei) und EXE-Test von Hand (Start mit
  Dateiargumenten, Screenshot geprüft).

### Auffälligkeiten in den offiziellen Testdaten (nicht im Tool „korrigiert“)
- KoSIT `01.01–01.04_comprehensive_test_ubl.xml`: `PartyName` = „[Buyer name]“ und
  `RegistrationName` = „[Buyer trading name]“ – vertauscht gegenüber der CII-Fassung. Das Tool folgt
  dem EN-16931-Binding (BT-44 = RegistrationName).
- KoSIT `03.06a-INVOICE_ubl.xml`: PLZ und Ort vertauscht (`CityName`=12345).
- Einige UBL-Dateien enthalten `OrderReference/ID` = „Dummywert“, die CII-Fassung keine Bestellnummer
  (UBL verlangt das Element, sobald SalesOrderID vorhanden ist).

### Bekannte Grenzen / mögliche nächste Schritte
- ZUGFeRD **1.0** (2014–2019, Namespace `urn:ferd:CrossIndustryDocument:invoice:1p0`) wird mit
  klarer Meldung abgelehnt; Unterstützung wäre ein dritter Parser.
- Keine Validierung (Schema/Schematron) – könnte als optionaler „Prüfbericht“ ergänzt werden.
- Kein PDF/A-3-Ausgabeformat.
- EXE ist nicht signiert → SmartScreen-Hinweis beim ersten Start möglich.

## 2026-12-01 – Veröffentlichung vorbereitet
- Lizenz **GPL-3.0** (wie die übrigen öffentlichen Projekte). Alle in der EXE enthaltenen Komponenten
  sind GPL-verträglich (BSD/MIT/PSF/Tcl-Lizenz; PyInstaller-Bootloader mit Ausnahmeklausel).
  PyMuPDF (AGPL) ist nur Testabhängigkeit und nicht in der EXE (Spec-Excludes).
- `THIRD-PARTY-LICENSES.txt` wird aus den installierten Paketen erzeugt und in die EXE gepackt;
  „Info“-Fenster zeigt Copyright, GPL-Hinweis, Projekt-URL und beide Lizenztexte.
- Commits mit der GitHub-noreply-Adresse (repo-lokal gesetzt), nicht mit der privaten Mailadresse.
