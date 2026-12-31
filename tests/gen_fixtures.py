#!/usr/bin/env python3
"""Generate the pypdf fixture PDFs under tests/data/.

Run with the venv that has pypdf 7.4.2:
    ~/.hermes/cache/scratch/bench-venv/bin/python tests/gen_fixtures.py
"""
from pathlib import Path
from pypdf import PdfWriter
from pypdf.generic import (
    DictionaryObject,
    NameObject,
    DecodedStreamObject,
)


def make_pdf(path: Path, pages, compress: bool = False) -> None:
    w = PdfWriter()
    font = DictionaryObject({
        NameObject("/Type"): NameObject("/Font"),
        NameObject("/Subtype"): NameObject("/Type1"),
        NameObject("/BaseFont"): NameObject("/Helvetica"),
        NameObject("/Encoding"): NameObject("/WinAnsiEncoding"),
    })
    font_ref = w._add_object(font)
    for lines in pages:
        page = w.add_blank_page(width=612, height=792)
        parts = []
        for i, line in enumerate(lines):
            esc = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
            parts.append(("0 -16 Td " if i else "") + "(" + esc + ") Tj")
        content = "BT /F1 12 Tf 72 720 Td " + " ".join(parts) + " ET"
        cs = DecodedStreamObject()
        cs.set_data(content.encode("latin-1"))
        if compress:
            cs = cs.flate_encode()
        cs_ref = w._add_object(cs)
        page[NameObject("/Contents")] = cs_ref
        page[NameObject("/Resources")] = DictionaryObject({
            NameObject("/Font"): DictionaryObject({NameObject("/F1"): font_ref})
        })
    with open(path, "wb") as f:
        w.write(f)


def main() -> None:
    out = Path(__file__).resolve().parent / "data"
    out.mkdir(parents=True, exist_ok=True)
    make_pdf(out / "simple.pdf", [["Hello from a real pypdf document", "Second line with search terms"]])
    make_pdf(
        out / "two_pages.pdf",
        [["First page of the fixture"], ["Second page mentions inverted index"]],
        compress=True,
    )
    print(f"wrote {out}/simple.pdf and {out}/two_pages.pdf")


if __name__ == "__main__":
    main()
