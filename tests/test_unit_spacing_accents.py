#!/usr/bin/env python
# SPDX-License-Identifier: MIT
"""Accents that pdfLaTeX paints as glyphs of their own are composed with
their letter.

With the default OT1 encoding (Computer Modern), TeX has no glyph for `ü`: it
paints the dieresis and the `u` on top of each other. The font's /ToUnicode
maps the accent to a spacing character (U+00A8 `¨`), not to a combining
mark, so the text read `M¨uller`. The accent is composed with the letter it
lies on: `Müller`. An accent that lies on no letter keeps its spacing form.

The operators below are copied from a pdfLaTeX document, scaled from 9.9626
to 10 pt. The font has the widths of cmr10 and TeX's /ToUnicode for it, in
which slot 0x20 (`suppress`, the stroke of `Ł` and `ł`) has no entry.
"""

import string
from io import BytesIO

import pytest

from docling_parse.pdf_parser import DoclingPdfParser
from tests.pdf_builder import content_stream, simple_page_pdf

# cmr10 widths of A-Z and a-z, in 1/1000 em
LETTER_WIDTHS = (
    "750 708 722 764 681 653 785 750 361 514 778 625 917 "
    "750 778 681 778 736 556 722 750 750 1028 750 750 611 "
    "500 556 444 556 444 306 500 556 278 306 528 278 833 "
    "556 500 556 528 392 394 389 556 528 722 528 528 444"
)

# OT1 code -> (unicode in TeX's /ToUnicode or None, cmr10 width in 1/1000 em)
GLYPHS = {
    0x10: ("0131", 278),  # dotlessi
    0x11: ("0237", 306),  # dotlessj
    0x12: ("0060", 500),  # grave
    0x13: ("00B4", 500),  # acute
    0x14: ("02C7", 500),  # caron
    0x15: ("02D8", 500),  # breve
    0x16: ("00AF", 500),  # macron
    0x17: ("02DA", 750),  # ring
    0x18: ("00B8", 444),  # cedilla
    0x20: (None, 278),  # suppress
    0x5E: ("02C6", 500),  # circumflex
    0x5F: ("02D9", 278),  # dotaccent
    0x7D: ("02DD", 500),  # hungarumlaut
    0x7E: ("02DC", 500),  # tilde
    0x7F: ("00A8", 500),  # dieresis
    **{
        ord(c): (f"{ord(c):04X}", int(width))
        for c, width in zip(
            string.ascii_uppercase + string.ascii_lowercase, LETTER_WIDTHS.split()
        )
    },
}

# the glyph names of OT1, as in the encoding built into cmr10
DIFFERENCES = (
    "16 /dotlessi /dotlessj /grave /acute /caron /breve /macron /ring /cedilla "
    "32 /suppress 94 /circumflex /dotaccent 125 /hungarumlaut /tilde /dieresis"
)


def _font_objects() -> list:
    widths = " ".join(
        str(GLYPHS[code][1]) if code in GLYPHS else "0" for code in range(128)
    )
    mapped = sorted(code for code, (uni, _) in GLYPHS.items() if uni is not None)
    bfchars = "\n".join(f"<{code:02X}> <{GLYPHS[code][0]}>" for code in mapped)
    cmap = (
        "/CIDInit /ProcSet findresource begin\n"
        "12 dict begin\nbegincmap\n"
        "/CIDSystemInfo << /Registry (TeX) /Ordering (cmr10) /Supplement 0 >> def\n"
        "/CMapName /TeX-cmr10 def\n/CMapType 2 def\n"
        "1 begincodespacerange\n<00> <FF>\nendcodespacerange\n"
        f"{len(mapped)} beginbfchar\n{bfchars}\nendbfchar\n"
        "endcmap\nCMapName currentdict /CMap defineresource pop\nend\nend"
    )
    return [
        "<< /Type /Font /Subtype /Type1 /BaseFont /ULZVNB+CMR10 "
        f"/FirstChar 0 /LastChar 127 /Widths [{widths}] "
        f"/Encoding << /Type /Encoding /Differences [{DIFFERENCES}] >> "
        "/ToUnicode 6 0 R >>",
        content_stream(cmap),
    ]


def _parse(operators: str):
    """Paints `operators` in one text object, at 10 pt from (50, 100)."""
    pdf = simple_page_pdf(
        f"BT /F1 10 Tf 50 100 Td {operators} ET",
        resources="/Font << /F1 5 0 R >>",
        media_box="[0 0 400 200]",
        extra_objects=_font_objects(),
    )
    return DoclingPdfParser(loglevel="fatal").load(BytesIO(pdf)).get_page(1)


def _assert_words(operators: str, words: list[str]):
    page = _parse(operators)
    assert [cell.text for cell in page.word_cells] == words
    assert [cell.text for cell in page.textline_cells] == [" ".join(words)]


# TeX paints the accent first, then kerns back so that the letter is painted
# under it, all in one TJ.
@pytest.mark.parametrize(
    "operators, words",
    [
        (r"[(M)-28(\177)528(uller)]TJ", ["Müller"]),
        (r"[(f)28(^)472(ete)]TJ", ["fête"]),
        (r"[(Dv)28(o)54(\024)446(r\023)500(ak)]TJ", ["Dvořák"]),
        (r"[(Erd})500(os)]TJ", ["Erdős"]),
        (r"[(gar\030)445(c)-1(on)]TJ", ["garçon"]),
        (r"[(M\026)500(aori)]TJ", ["Māori"]),
        (r"[(Lietuv)-83(_)361(e)]TJ", ["Lietuvė"]),
        (r"[(ja)-28(\025)528(ude)]TJ", ["jaŭde"]),
        (r"[(ma\176)500(nana)]TJ", ["mañana"]),
        (r"[(\022)500(a)-333(la)]TJ", ["à", "la"]),
    ],
)
def test_accent_painted_before_its_letter(operators, words):
    _assert_words(operators, words)


# OT1 has no `ï`: TeX paints the accent over a dotless i (and j).
@pytest.mark.parametrize(
    "operators, words",
    [
        (r"[(na)111(\177)389(\020v)28(e)]TJ", ["naïve"]),
        (r"[(R)111(\026)389(\020ga)]TJ", ["Rīga"]),
        (r"[(ciu)97(^)403(\021a)]TJ", ["ciuĵa"]),
    ],
)
def test_accent_on_dotless_letter(operators, words):
    _assert_words(operators, words)


# Over a capital, TeX raises the accent: it is painted in a TJ of its own,
# on another baseline, and `Td` moves back and down to the letter.
@pytest.mark.parametrize(
    "operators, words",
    [
        (
            r"[(na)-333(h)]TJ 20.84 2.52 Td [(\023)]TJ -1.39 -2.52 Td [(Oighe)]TJ",
            ["na", "hÓighe"],
        ),
        (r"1.25 2.52 Td [(\177)]TJ -1.25 -2.52 Td [(Uber)]TJ", ["Über"]),
        (r"1.11 2.52 Td [(\024)]TJ -1.11 -2.52 Td [(Cap)-28(ek)]TJ", ["Čapek"]),
        (
            r"0 1.76 Td [(\027)]TJ 0 -1.76 Td [(Angstr\177)500(om)]TJ",
            ["Ångström"],
        ),
    ],
)
def test_raised_accent_over_capital(operators, words):
    _assert_words(operators, words)


# Under a capital, TeX paints the letter first and the cedilla after it.
def test_cedilla_painted_after_its_letter():
    _assert_words(r"[(C)583(\030)-139(S)500(\030)]TJ", ["ÇŞ"])


# OT1 builds `Ł` and `ł` from the letter and a stroke named `suppress`.
@pytest.mark.parametrize(
    "operators, words",
    [
        (r"[(\040)319(L\023)500(od)28(\023)472(z)]TJ", ["Łódź"]),
        (r"[(\040)278(l\023)500(od)28(\023)472(z)]TJ", ["łódź"]),
    ],
)
def test_stroke_on_l(operators, words):
    _assert_words(operators, words)


# An accent that lies on no letter is text of its own and stays spacing.
@pytest.mark.parametrize(
    "operators, words",
    [
        (r"[(the)-333(sign)-333(\177)-333(here)]TJ", ["the", "sign", "¨", "here"]),
        (r"[(sign\177)]TJ", ["sign¨"]),
    ],
)
def test_accent_on_no_letter_stays_spacing(operators, words):
    _assert_words(operators, words)


# Music fonts paint note heads and dots with accent glyphs, one on another.
# An accent is not a letter: the dots stay as they are.
def test_accent_on_accent_stays_spacing():
    page = _parse(r"[(\026)500(_)]TJ")
    assert [cell.text for cell in page.char_cells] == ["¯", "˙"]


# The next glyph in the content stream starts the line below, right under
# the accent: it is not the accent's letter.
def test_accent_above_the_next_line_stays_spacing():
    page = _parse(r"[(\177)]TJ 0 -12 Td [(here)]TJ")
    assert [cell.text for cell in page.char_cells] == ["¨", "h", "e", "r", "e"]
