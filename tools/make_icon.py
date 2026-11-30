"""Erzeugt assets/xrechnung-pdf.ico (Dokument mit Rechnungszeilen). Einmalig ausführen."""
from pathlib import Path

from PIL import Image, ImageDraw

ACCENT = (30, 58, 95, 255)
LINE = (150, 163, 180, 255)


def draw(size: int) -> Image.Image:
    s = size / 256
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    # Blatt mit Eselsohr
    fold = 56 * s
    page = [(40 * s, 12 * s), (216 * s - fold, 12 * s), (216 * s, 12 * s + fold), (216 * s, 244 * s), (40 * s, 244 * s)]
    d.polygon(page, fill=(255, 255, 255, 255), outline=ACCENT)
    d.line(page + [page[0]], fill=ACCENT, width=max(1, round(8 * s)), joint="curve")
    d.polygon([(216 * s - fold, 12 * s), (216 * s - fold, 12 * s + fold), (216 * s, 12 * s + fold)], fill=ACCENT)
    # Kopfbalken + Zeilen
    d.rectangle([64 * s, 52 * s, 140 * s, 74 * s], fill=ACCENT)
    for i, w in enumerate((128, 104, 128, 92)):
        y = (102 + i * 26) * s
        d.rectangle([64 * s, y, (64 + w) * s, y + 9 * s], fill=LINE)
    # Summenfeld
    d.rectangle([112 * s, 204 * s, 192 * s, 226 * s], fill=ACCENT)
    return img


if __name__ == "__main__":
    out = Path(__file__).resolve().parent.parent / "assets" / "xrechnung-pdf.ico"
    sizes = [16, 24, 32, 48, 64, 128, 256]
    big = draw(256)
    big.save(out, sizes=[(n, n) for n in sizes])
    big.save(out.with_suffix(".png"))
    print(out)
