"""Erzeugt THIRD-PARTY-LICENSES.txt aus den Lizenzdateien der in der EXE enthaltenen Komponenten.

Nach jeder Änderung an Abhängigkeiten ausführen:  .venv\\Scripts\\python tools\\make_third_party.py
"""
from __future__ import annotations

import sys
from importlib.metadata import distribution
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# (Anzeigename, Distribution, Zweck)
PACKAGES = [
    ("ReportLab", "reportlab", "PDF-Erzeugung"),
    ("pypdf", "pypdf", "Lesen von ZUGFeRD-PDFs, Einbetten der Anhänge"),
    ("Pillow", "pillow", "Bildverarbeitung (von ReportLab benötigt)"),
    ("charset-normalizer", "charset-normalizer", "Zeichensatzerkennung (von ReportLab benötigt)"),
    ("PyInstaller", "pyinstaller", "Startprogramm (Bootloader) der EXE"),
]


def _license_text(dist_name: str) -> tuple[str, str]:
    dist = distribution(dist_name)
    texts = []
    for f in dist.files or []:
        name = f.name.lower()
        if "licen" in name or name.startswith("copying"):
            texts.append(Path(dist.locate_file(f)).read_text(encoding="utf-8", errors="replace"))
    if not texts:
        raise SystemExit(f"Keine Lizenzdatei für {dist_name} gefunden")
    return "\n".join(texts), dist.version


def main() -> None:
    base = Path(sys.base_prefix)
    parts = [
        "Lizenzen von Drittkomponenten in XRechnung-PDF.exe\n"
        "==================================================\n\n"
        "XRechnung-PDF selbst steht unter der GNU General Public License v3.0 (siehe LICENSE).\n"
        "Die EXE enthält zusätzlich folgende Komponenten unter ihren eigenen Lizenzen.\n\n"
    ]
    entries = []
    for title, dist_name, purpose in PACKAGES:
        text, version = _license_text(dist_name)
        entries.append((f"{title} {version}", purpose, text))
    py_ver = ".".join(map(str, sys.version_info[:3]))
    entries.append((f"Python {py_ver}", "Laufzeitumgebung",
                    (base / "LICENSE.txt").read_text(encoding="utf-8", errors="replace")))
    entries.append(("Tcl/Tk 8.6", "Fensteroberfläche (tkinter)",
                    (base / "tcl" / "tk8.6" / "license.terms").read_text(encoding="utf-8", errors="replace")))
    for name, purpose, _ in entries:
        parts.append(f"  - {name}: {purpose}\n")
    for name, purpose, text in entries:
        parts.append("\n\n" + "=" * 78 + f"\n{name}  ({purpose})\n" + "=" * 78 + "\n\n" + text.strip() + "\n")
    out = ROOT / "THIRD-PARTY-LICENSES.txt"
    out.write_text("".join(parts), encoding="utf-8", newline="\n")
    print(out, f"{out.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
