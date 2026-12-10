#!/usr/bin/env python
# SPDX-License-Identifier: MIT
"""The letters of the Latin-1 block below U+00C0 are left-to-right letters.

U+00B5 MICRO SIGN, U+00AA and U+00BA (the ordinal indicators) are letters of
bidi class L, though they sit among the signs and punctuation of Latin-1.
Fonts often map the Greek mu to the micro sign. Inside right-to-left text, a
Latin phrase that ends in `µ` is read left to right like any other.
"""

from io import BytesIO

from docling_parse.pdf_parser import DoclingPdfParser
from tests.pdf_builder import content_stream, simple_page_pdf

# code -> (unicode, width in 1/1000 em)
GLYPHS = {
    "H": ("05D4", 500),  # he
    "E": ("05E2", 500),  # ayin
    "R": ("05E8", 500),  # resh
    "K": ("05DA", 500),  # final kaf
    "N": ("05E0", 500),  # nun
    "M": ("05DE", 500),  # mem
    "D": ("05D3", 500),  # dalet
    "m": ("006D", 500),
    "e": ("0065", 500),
    "a": ("0061", 500),
    "n": ("006E", 500),
    "u": ("00B5", 500),  # micro sign
    " ": ("0020", 500),
}


def _font_objects() -> list:
    codes = sorted(GLYPHS, key=ord)
    first, last = ord(codes[0]), ord(codes[-1])
    widths = " ".join(
        str(GLYPHS[chr(c)][1]) if chr(c) in GLYPHS else "0"
        for c in range(first, last + 1)
    )
    bfchars = "\n".join(f"<{ord(c):02X}> <{GLYPHS[c][0]}>" for c in codes)
    cmap = (
        "/CIDInit /ProcSet findresource begin\n"
        "12 dict begin\nbegincmap\n"
        "/CIDSystemInfo << /Registry (Adobe) /Ordering (UCS) /Supplement 0 >> def\n"
        "/CMapName /Test-UCS def\n/CMapType 2 def\n"
        "1 begincodespacerange\n<00> <FF>\nendcodespacerange\n"
        f"{len(codes)} beginbfchar\n{bfchars}\nendbfchar\n"
        "endcmap\nCMapName currentdict /CMap defineresource pop\nend\nend"
    )
    return [
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica "
        f"/FirstChar {first} /LastChar {last} /Widths [{widths}] "
        "/ToUnicode 6 0 R >>",
        content_stream(cmap),
    ]


def _text(codes: str) -> str:
    return "".join(chr(int(GLYPHS[code][0], 16)) for code in codes)


def test_latin_phrase_ending_in_micro_sign_reads_left_to_right():
    # «הערך mean µ נמדד», painted in visual order: «נמדד» on the left, then
    # the Latin phrase, then «הערך» on the right
    pdf = simple_page_pdf(
        "BT /F1 12 Tf 1 0 0 1 50 70 Tm (DDMN mean u KREH) Tj ET",
        resources="/Font << /F1 5 0 R >>",
        media_box="[0 0 300 100]",
        extra_objects=_font_objects(),
    )
    page = DoclingPdfParser(loglevel="fatal").load(BytesIO(pdf)).get_page(1)
    assert [cell.text for cell in page.textline_cells] == [_text("HERK mean u NMDD")]
