"""Die Modifikatoren des Gebiets unter der Maus (``pvx_delve/area_mods``)."""

from datetime import datetime

import pytest
from PySide6.QtCore import QPoint, QRect
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter

from pvx_delve import area_mods as am
from pvx_delve import ocr
from pvx_delve import trips as dl
from pvx_delve import window as dw
from pvx_delve.ocr import ScreenReading, Supplies, Word
from pvx_delve.ring import RING_PX, CursorRing

BLAU, GOLD, WEISS = "#8888ff", "#e8b878", "#ffffff"
# Die Lage wie auf Peters Bild vom 2026-12-29, 02:26:39 (2560×1440): Text,
# x, y, Breite, Farbe. Kapitälchen kommen mal höher, mal tiefer an.
KASTEN = [("ABYSSAL", 738, 1085, 90, GOLD), ("DEPTHS", 840, 1085, 70, GOLD),
          ("MONSTERS", 594, 1103, 110, BLAU), ("ACCURACY", 860, 1100, 90, BLAU),
          ("HAVE", 710, 1102, 50, BLAU), ("33%", 770, 1100, 40, BLAU),
          ("5%", 594, 1148, 25, BLAU), ("INCREASED", 625, 1150, 90, BLAU),
          ("PACK", 720, 1147, 45, BLAU), ("SIZE", 770, 1149, 40, BLAU),
          ("16%", 594, 1125, 35, BLAU), ("RARITY", 640, 1126, 70, BLAU)]
MODS = ("Monsters have 33% accuracy", "16% rarity", "5% increased pack size")


def _bild(woerter, hoehe: int = 1440) -> QImage:
    bild = QImage(2560 * hoehe // 1440, hoehe, QImage.Format.Format_RGB32)
    bild.fill(0)
    maler = QPainter(bild)
    f = hoehe / 1440
    for _text, x, y, b, farbe in woerter:
        maler.fillRect(QRect(round(x * f), round(y * f), round(b * f), round(16 * f)),
                       QColor(farbe))
    maler.end()
    return bild


def _leser(woerter, aendern=lambda text, skala: text):
    """Eine Erkennung, die genau diese Wörter findet, in jeder Größe."""
    def erkennen(teil: QImage) -> list[Word]:
        s = teil.width() / am._KASTEN[2]
        x0, y0 = 1280 + am._KASTEN[0], am._KASTEN[1]
        return [Word(t, (x - x0) * s, (y - y0) * s, b * s, 16 * s) for text, x, y, b, _f in woerter
                if (t := aendern(text, round(s, 1)))]
    return erkennen


@pytest.mark.parametrize("hoehe", [1440, 1080, 2160])
def test_the_lines_are_read_from_top_to_bottom_without_the_area_name(qapp, hoehe) -> None:
    bild = _bild(KASTEN, hoehe)
    assert am.read_area_mods(bild, bild.width() / 2, _leser(KASTEN)) == MODS


def test_an_area_without_modifiers_has_none(qapp) -> None:
    """Dann steht nur der goldene Name da, tiefer als sonst."""
    name = [("ABYSSAL", 594, 1134, 90, GOLD), ("DEPTHS", 696, 1134, 70, GOLD)]
    # Auch nicht, was weiß an der Stelle der Zeilen steht: ein Tooltip.
    tooltip = [("DEPTH:", 594, 1148, 60, WEISS)]
    for woerter in (name, tooltip, []):
        assert am.read_area_mods(_bild(woerter), 1280, _leser(woerter)) == ()


def test_what_lies_above_a_gap_does_not_belong_to_it(qapp) -> None:
    woerter = [*KASTEN[6:10], ("II", 594, 1010, 20, BLAU), ("III", 900, 1125, 20, BLAU)]
    assert am.read_area_mods(_bild(woerter), 1280, _leser(woerter)) == MODS[2:]


def test_misread_signs_are_put_right(qapp) -> None:
    zeile = [("1096", 594, 1148, 40, BLAU), ("MORE", 640, 1148, 50, BLAU),
             ("LIFE'", 700, 1148, 50, BLAU),
             ("420%", 594, 1125, 40, BLAU), ("RESISTANCES", 640, 1125, 90, BLAU),
             ("*15%", 594, 1102, 40, BLAU), ("TO", 640, 1102, 20, BLAU)]
    assert am.read_area_mods(_bild(zeile), 1280, _leser(zeile)) == (
        "+15% to", "+20% resistances", "10% more life")


def test_the_sizes_vote_and_a_lost_number_comes_back(qapp) -> None:
    def verliert(text, skala):          # zwei von drei Größen lassen die Zahl aus
        return "" if text == "33%" and skala != 2 else "PACX" if text == "PACK" and skala == 2 else text
    assert am.read_area_mods(_bild(KASTEN), 1280, _leser(KASTEN, verliert)) == MODS

    def nie(text, _skala):              # am Zeilenanfang überall verloren
        return "" if text in ("5%", "16%") else text
    assert am.read_area_mods(_bild(KASTEN), 1280, _leser(KASTEN, nie)) == (
        MODS[0], "Rarity", "Increased pack size")


def test_it_reads_no_more_often_than_needed(qapp) -> None:
    """Es läuft beim Druck der Taste, im Fenster-Thread."""
    def groessen(woerter, aendern=lambda text, skala: text):
        gelesen = []
        am.read_area_mods(_bild(woerter), 1280, _leser(
            woerter, lambda text, skala: (gelesen.append(skala), aendern(text, skala))[1]))
        return sorted(set(gelesen))
    assert groessen(KASTEN[:2]) == []                   # kein Blau, keine Modifikatoren
    assert groessen(KASTEN) == [1.5, 2]
    assert groessen(KASTEN, lambda text, skala: "PACX" if (text, skala) == ("PACK", 2) else text
                    ) == [1.5, 2, 3]


@pytest.mark.parametrize(("mod", "gut"), [
    ("16% increased rarity of items found in this area", True), ("5% increased pack size", True),
    ("Monsters drop items 3 levels higher", True), ("Crawler consumes 30% reduced sulphite", True),
    ("Azurite veins contain 20% more azurite", True), ("40% increased number of rare monsters", True),
    ("+30% monster physical damage reduction", False), ("Monsters have onslaught", False),
    ("Monsters have 33% increased accuracy rating", False), ("20% more monster life", False),
    ("Area has patches of burning ground", False), ("Unique boss has 100% more maximum life", False)])
def test_what_brings_loot_is_green(mod, gut) -> None:
    assert am.brings_loot(mod) is gut
    zeile = dw.supply_badge_html(Supplies(1, (9, 9), (3, 3), (mod,)), None, False).split("<br>")[2]
    assert (dw._GRUEN in zeile, dw._ORANGE in zeile) == (gut, not gut)
    assert dw._ROT not in zeile


def test_the_badge_lists_them_below_the_supplies() -> None:
    mods = ("+30% monster <x>", "16% increased rarity of items found in this area")
    ohne = dw.supply_badge_html(Supplies(1, (9, 9), (1, 9)), 217, False, 60)
    mit = dw.supply_badge_html(Supplies(1, (9, 9), (1, 9), mods), 217, False, 60)
    assert mit.startswith(ohne + "<br>")                # sonst alles wie vorher
    text = mit.replace("&nbsp;", " ")
    assert ">+30% monster &lt;x&gt;<" in text and ">16% increased rarity<" in text


def test_they_come_with_the_supplies_and_never_cost_them(qapp, monkeypatch) -> None:
    def erkennen(bild: QImage) -> list[Word]:
        return [] if bild.width() == 2560 else [Word("9/9", 0, 0, 60, 20)]
    monkeypatch.setattr(ocr, "read_area_mods", lambda bild, mitte, leser: (str(mitte),))
    assert ocr.read_supplies(_bild([]), erkennen) == Supplies(None, (9, 9), (9, 9), ("1280.0",))

    def kaputt(*_a):
        raise ValueError
    monkeypatch.setattr(ocr, "read_area_mods", kaputt)
    assert ocr.read_supplies(_bild([]), erkennen) == Supplies(None, (9, 9), (9, 9))


def test_the_node_keeps_them(tmp_path) -> None:
    at = datetime(2027, 1, 2, 12, 0, 0)
    bild = ScreenReading(sulphite=5000, node_depth=62, node_level=74, node_cost=217,
                         node_name="Azurite Cavity, Mines")
    stand, knoten = dw.readings_from_screen(bild, at, Supplies(1, (9, 9), (3, 3), MODS))
    assert (stand.mods, knoten.mods) == ((), MODS)
    ende = at.replace(minute=5)
    data = dl.DelveData([dl.Trip(at.replace(hour=11), ende, [dl.Area(at, ende, 74)])], [],
                        [stand, knoten])
    dl.save(tmp_path / "d.json", data)
    gelesen = dl.load(tmp_path / "d.json")
    assert gelesen.readings == [stand, knoten]
    assert dl.nodes(gelesen)[0].mods == MODS
    assert dw._node_tip(dl.nodes(gelesen)[0]).endswith("\n".join(MODS))
    zeile = next(r for r in dw.node_rows(gelesen) if r.remove)
    assert zeile.tip.endswith("\n".join(MODS))
    gelesen.trips[0].ended = None                       # der laufende auch
    zeile = next(r for r in dw.node_rows(gelesen) if r.remove)
    assert zeile.texts[4] == "running" and zeile.tip.endswith("\n".join(MODS))


def test_a_wide_badge_stays_on_the_screen(qapp) -> None:
    ring = CursorRing(lambda: True, lambda: False)
    rand = QGuiApplication.primaryScreen().geometry()
    ring._badge.label.setText("<br>".join(["x" * 30] * 6))
    ring._badge.adjustSize()

    def bei(x: int, y: int) -> QRect:
        ring.move(x, y)
        ring._badge_an_den_ring()
        return QRect(ring._badge.pos(), ring._badge.size())
    mitte = rand.center().y()
    assert bei(rand.left() + 20, mitte).left() == rand.left() + 20 + RING_PX + 2
    rechts = rand.right() - RING_PX
    assert bei(rechts, mitte).right() < rechts
    assert rand.contains(bei(rand.left() + 20, rand.top()))
    assert rand.contains(bei(rand.left() + 20, rand.bottom() - RING_PX))
    assert not ring.isVisible() and ring.pos() != QPoint(0, 0)
