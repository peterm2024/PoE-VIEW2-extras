"""Tests für ``pvx_delve/digits``, ohne Schriftdatei und ohne Windows: Die
Bilder sind aus den Mustern selbst gemalt, an den gemessenen Stellen."""

import pytest
from PySide6.QtCore import QRect
from PySide6.QtGui import QColor, QImage

from poe_view.services.digit_patterns import PATTERNS
from pvx_delve import digits as dd
from pvx_delve.ocr import Tooltip, Word

WEISS, GRAU, GOLD, GELB = (254, 254, 254), (127, 127, 127), (231, 180, 119), (230, 200, 40)
TIEFE = Word("DEPTH:", 1355, 424, 72, 18)
KOSTEN = Word("COST:", 1354, 552, 56, 18)


def _muster(ziffer: str, hoehe: int = 17) -> list[list[int]]:
    """Das Muster der Ziffer, dessen Höhe ``hoehe`` am nächsten kommt."""
    breite, zeilen = min(PATTERNS[ziffer], key=lambda m: abs(len(m[1]) - hoehe))
    return [[(z >> (breite - 1 - i)) & 1 for i in range(breite)] for z in zeilen]


def _bild(hoehe: int = 1440) -> QImage:
    bild = QImage(hoehe * 16 // 9, hoehe, QImage.Format.Format_RGB32)
    bild.fill(QColor(8, 12, 22))
    return bild


def _male(bild: QImage, g: list[list[int]], x: int, y: int, farbe=WEISS) -> None:
    for dy, zeile in enumerate(g):
        for dx, an in enumerate(zeile):
            if an:
                bild.setPixel(x + dx, y + dy, QColor(*farbe).rgb())


def _zahl(bild: QImage, text: str, x: int, y: int, farbe=WEISS, abstand: int = 2) -> None:
    for ziffer in text:
        g = _muster(ziffer)
        _male(bild, g, x, y, farbe)
        x += len(g[0]) + abstand


def _block(bild: QImage, x: int, y: int, b: int, h: int, farbe) -> None:
    for yy in range(y, y + h):
        for xx in range(x, x + b):
            bild.setPixel(xx, yy, QColor(*farbe).rgb())


def _tooltip(bild: QImage, tiefe="74", level="77", kosten="547") -> Tooltip:
    """So liegt es im echten Tooltip: Tiefe 82 px rechts von "Depth:",
    Level 181 px rechts und 39 px tiefer, Kosten 67 px rechts von "Cost:"."""
    _block(bild, 1355, 425, 72, 16, GRAU)                 # "DEPTH:"
    _block(bild, 1355, 464, 171, 16, GRAU)                # "MONSTER LEVEL:"
    _zahl(bild, tiefe, 1437, 425)
    _zahl(bild, level, 1536, 464)
    if kosten:
        _block(bild, 1354, 553, 56, 16, GOLD)             # "COST:"
        _zahl(bild, kosten, 1421, 553, GOLD)
        _block(bild, 1462, 551, 24, 20, GOLD)             # Sulphite-Symbol
        _block(bild, 1493, 553, 97, 16, GOLD)             # "SULPHITE"
    return Tooltip(TIEFE, KOSTEN, no_cost=not kosten)


def test_the_three_numbers_are_read_beside_their_labels(qapp) -> None:
    bild = _bild()
    tooltip = _tooltip(bild)
    assert dd.read_tooltip(bild, tooltip) == {"node_depth": 74, "node_level": 77,
                                              "node_cost": 547}


def test_a_visited_node_has_no_cost(qapp) -> None:
    bild = _bild()
    assert dd.read_tooltip(bild, _tooltip(bild, "38", "68", "")) == {
        "node_depth": 38, "node_level": 68}


def test_a_yellow_path_through_the_field_does_not_count(qapp) -> None:
    """Die Wege der Karte scheinen durch den halb durchsichtigen Tooltip."""
    bild = _bild()
    tooltip = _tooltip(bild)
    _block(bild, 1430, 400, 3, 120, GELB)
    _block(bild, 1470, 430, 60, 3, GELB)
    assert dd.read_tooltip(bild, tooltip)["node_depth"] == 74


def test_the_icon_after_the_cost_ends_the_number(qapp) -> None:
    bild = _bild()
    _tooltip(bild)
    zahl = dd.read_number(bild, QRect(1415, 546, 160, 29), 18, gold=True)
    assert zahl == 547


def test_the_line_height_follows_the_image_not_the_word_box(qapp) -> None:
    """Die Windows-Erkennung maß "Depth:" einmal 20,7 statt 18 px hoch, und
    die Felder rutschten mit. Die breiteren Felder verkraften das inzwischen
    — anderthalbfach (27 px) aber nicht mehr."""
    assert dd.line_height(_bild(1440)) == 18
    assert dd.line_height(_bild(1080)) == 13.5
    bild = _bild()
    tooltip = _tooltip(bild)
    for hoehe in (20.7, 27):
        schief = tooltip._replace(depth=tooltip.depth._replace(h=hoehe))
        assert dd.read_tooltip(bild, schief)["node_level"] == 77


def test_nothing_where_nothing_is(qapp) -> None:
    bild = _bild()
    assert dd.read_tooltip(bild, Tooltip(TIEFE, KOSTEN)) == {
        "node_depth": None, "node_level": None, "node_cost": None}


def _vorrat(text: str, x: int = 12, davor: int | None = None) -> QImage:
    """Eine Vorratszeile der Karte, 70x36; der Schrägstrich ragt oben und
    unten über die Ziffern hinaus."""
    bild = QImage(70, 36, QImage.Format.Format_RGB32)
    bild.fill(QColor(8, 12, 22))
    if davor is not None:
        _block(bild, x - 6, 10, 2, 13, (davor, davor, davor))
    for zeichen in text:
        if zeichen == "/":
            for i in range(19):
                _block(bild, x + (18 - i) // 5, 8 + i, 2, 1, WEISS)
            x += 7
        elif zeichen == ".":
            _block(bild, x, 21, 2, 2, WEISS)
            x += 4
        else:
            g = _muster(zeichen, 13)
            _male(bild, g, x, 10)
            x += len(g[0]) + 2
    return bild


@pytest.mark.parametrize("text", ["11/12", "11/14", "4/5", "14/14", "4.956", "41"])
def test_the_supplies_are_read_too(qapp, text) -> None:
    """Peter, 2026-12-26: "gehe dann das Sulphite-Problem mit dem '?' an".
    "11/12" und "11/14" ließ Windows fünfmal aus."""
    assert dd.read_supply(_vorrat(text), 1) == text.replace(".", "")


def test_a_doubtful_supply_is_none(qapp) -> None:
    assert dd.read_supply(_vorrat(""), 1) is None
    assert dd.read_supply(_vorrat("11/12", x=-2), 1) is None        # angeschnitten: nicht 1/12
    # Ein weißer Fleck, der keine Ziffer ist, wird nicht übergangen.
    assert dd.read_supply(_vorrat("1/12", x=20, davor=254), 1) != "1/12"
    klecks = _vorrat("1/12", x=24)
    _block(klecks, 8, 8, 12, 14, WEISS)
    assert dd.read_supply(klecks, 1) is None
    weit = _vorrat("4", x=2)
    _male(weit, _muster("4", 13), 40, 10)
    assert dd.read_supply(weit, 1) is None
