# XRechnung-PDF

Windows-Programm (eine einzelne EXE, keine Installation, kein Python nötig), das elektronische
Rechnungen in **lesbare PDF-Rechnungen** umwandelt.

| Eingabe | Erkennung |
|---|---|
| XRechnung **UBL** (`Invoice`, `CreditNote`) | XML-Wurzelelement |
| XRechnung **CII** (`CrossIndustryInvoice`) | XML-Wurzelelement |
| **ZUGFeRD 2.x / Factur-X**-PDF (alle Profile MINIMUM … EXTENDED, auch XRechnung-Profil) | eingebettete `factur-x.xml` / `zugferd-invoice.xml` / `xrechnung.xml` |

Das Ergebnis-PDF enthält:

- Rechnungskopf (Verkäufer, Empfänger, Rechnungsdaten, Leitweg-ID), Bemerkungen
- alle Positionen inkl. Unterpositionen (XRechnung-Extension / ZUGFeRD EXTENDED), Artikelnummern,
  Zeiträume, Positions-Nachlässe/-Zuschläge, Merkmale
- Summenblock bis zum Zahlbetrag, Nachlässe/Zuschläge auf Belegebene, USt-Aufschlüsselung
- Zahlungsinformationen (IBAN/BIC, Verwendungszweck, Lastschriftmandat, Karte)
- weitere Angaben: Register-/Steuerdaten, Zahlungsempfänger, Steuervertreter, Lieferung, Referenzen
- **eingebettet als PDF-Dateianhang:** die Original-XML (byte-genau) und alle in der Rechnung
  eingebetteten Anlagen (rechnungsbegründende Unterlagen)

Hinweis im Fuß jeder Seite: rechtlich maßgeblich bleibt die XML.
Es findet **keine** Validierung gegen die KoSIT-Prüfregeln statt – angezeigt wird, was in der Datei steht.

## Bedienung

`XRechnung-PDF.exe` unter [Releases](https://github.com/peterhagelhof7-cmd/XRechnung-PDF/releases)
herunterladen und starten (die EXE ist nicht signiert – Windows SmartScreen fragt beim ersten Start
ggf. nach: „Weitere Informationen“ → „Trotzdem ausführen“) → **Dateien hinzufügen** oder **Ordner hinzufügen** (inkl.
Unterordner) → **Umwandeln**.

- Speicherort: neben der Quelldatei oder in einem festen Ordner. Dateiname: `<Name>_XRechnung.pdf`
  (überschreibt nie die Quelldatei oder ein mitgeschicktes PDF gleichen Namens; ein früheres
  Ergebnis gleichen Namens wird ersetzt).
- Doppelklick auf eine Zeile öffnet das PDF bzw. zeigt die vollständige Fehlermeldung.
- Dateien auf die EXE ziehen oder „Öffnen mit …“ → Fenster öffnet sich und wandelt sofort um.
- Beim Ordner-Scan werden normale PDFs ohne Rechnungsdaten als „übersprungen“ markiert, nicht als Fehler.
- Einstellungen (Speicherort, „Ergebnis öffnen“) liegen in `%APPDATA%\XRechnung-PDF\einstellungen.json`.

## Entwickeln

```powershell
py -3.12 -m venv .venv
.venv\Scripts\pip install -r requirements-dev.txt     # exakte Stände: requirements-lock.txt
powershell -File tools\fetch-testdata.ps1             # KoSIT-Testsuite + ZUGFeRD-Beispiele nach tests\data
.venv\Scripts\python -m pytest -q
.venv\Scripts\python xrechnung_pdf_app.py             # Oberfläche ohne Build starten
.venv\Scripts\pyinstaller XRechnung-PDF.spec --noconfirm --workpath build\work
```

Aufbau (`xrechnung_pdf\`):

| Datei | Aufgabe |
|---|---|
| `model.py` | syntaxneutrales Datenmodell nach EN 16931 (BT-/BG-Nummern im Kommentar) |
| `parse_ubl.py`, `parse_cii.py` | je ein Parser pro Syntax → Modell |
| `load.py` | Syntaxerkennung, ZUGFeRD-Extraktion aus PDF, verständliche Fehlermeldungen |
| `render.py`, `fmt.py`, `codes.py` | PDF-Layout (ReportLab), deutsche Formatierung, Klartexte für Codelisten |
| `convert.py` | Rendern + Einbetten der Anhänge (pypdf), atomares Schreiben |
| `gui.py` | tkinter-Oberfläche, Umwandlung im Hintergrund-Thread |

Entscheidungen und bekannte Grenzen: [docs/entscheidungen.md](docs/entscheidungen.md).

## Lizenz

Copyright © 2026 Peter Hagelhof. Veröffentlicht unter der
[GNU General Public License v3.0](LICENSE).

Die EXE enthält Komponenten Dritter (ReportLab, pypdf, Pillow, charset-normalizer, PyInstaller-Bootloader,
Python, Tcl/Tk) unter ihren eigenen, GPL-verträglichen Lizenzen – siehe
[THIRD-PARTY-LICENSES.txt](THIRD-PARTY-LICENSES.txt) (erzeugt mit `tools\make_third_party.py`).
Beide Texte sind auch in der EXE über **Info** erreichbar.
