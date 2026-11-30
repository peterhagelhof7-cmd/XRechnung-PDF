"""Eine Eingabedatei in ein PDF umwandeln (Rendern + Original-XML und Anlagen einbetten)."""
from __future__ import annotations

import io
import os
import re
import tempfile
from pathlib import Path

from pypdf import PdfReader, PdfWriter
from pypdf.generic import NameObject

from . import __version__
from .load import Source, load
from .render import render

OUTPUT_SUFFIX = "_XRechnung"
_BAD_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def safe_filename(name: str, fallback: str) -> str:
    name = _BAD_CHARS.sub("_", os.path.basename(name or "")).strip(" .")
    return name[:150] or fallback


def output_path(src: Path, out_dir: Path | None) -> Path:
    """<Name>_XRechnung.pdf – überschreibt nie die Eingabedatei oder ein PDF gleichen Namens."""
    target_dir = out_dir or src.parent
    return target_dir / f"{src.stem}{OUTPUT_SUFFIX}.pdf"


def build_pdf(source: Source) -> bytes:
    inv = source.invoice
    rendered = render(inv, source.path.name, __version__)
    writer = PdfWriter(clone_from=PdfReader(io.BytesIO(rendered)))

    used: set[str] = set()

    def unique(name: str) -> str:
        base, ext = os.path.splitext(name)
        candidate, i = name, 2
        while candidate.lower() in used:
            candidate = f"{base}_{i}{ext}"
            i += 1
        used.add(candidate.lower())
        return candidate

    xml_name = safe_filename(source.xml_name, "rechnung.xml")
    if not xml_name.lower().endswith(".xml"):
        xml_name += ".xml"
    writer.add_attachment(unique(xml_name), source.xml)
    for n, att in enumerate(inv.attachments, 1):
        if not att.data:
            continue
        name = safe_filename(att.filename or att.id, f"anlage_{n}")
        writer.add_attachment(unique(name), att.data)
    if any(a.data for a in inv.attachments):
        # Anhang-Leiste beim Öffnen zeigen, damit die Anlagen nicht übersehen werden
        writer._root_object[NameObject("/PageMode")] = NameObject("/UseAttachments")

    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


def convert(src: Path, out_dir: Path | None = None) -> Path:
    """Datei umwandeln, Ergebnis atomar schreiben. Wirft InvoiceError bei inhaltlichen Problemen."""
    src = Path(src)
    source = load(src)
    pdf = build_pdf(source)
    target = output_path(src, out_dir)
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".xr-", suffix=".pdf", dir=target.parent)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(pdf)
        os.replace(tmp, target)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
    return target
