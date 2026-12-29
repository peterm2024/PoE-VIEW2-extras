"""Die Hinweise wandern mit dem Mausrad mit (§4.84)."""

from __future__ import annotations

import struct

import pytest
from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtGui import QPainter
from tests.test_kingsmarch_recruits import LINKS, ZEILEN, _bild, _grau, panel, welt  # noqa: F401

from pvx_kingsmarch import follow
from pvx_kingsmarch import recruit_panel as rp
from pvx_kingsmarch import recruits as r
from pvx_kingsmarch.recruits import Recruit, Scroll, Skill

ALLE = [((("Farming", 1 + i % 4),), 100 + i) for i in range(17)]      # 17 eigene


def _seite(oben: int, zeilen: int = len(ALLE), angebote=(), leute=ALLE):
    """Raulfs Fenster, die rechte Liste ab der Zeile ``oben``, mit Scrollbalken."""
    bild = _bild(angebote, eigene=leute[oben:oben + 7])
    maler = QPainter(bild)
    lang = round(4401 / zeilen)
    y = 406 + round((635 - lang) * oben / (zeilen - 6))
    maler.fillRect(LINKS + 756 + 613, y, 6, lang, _grau(2))
    maler.end()
    return bild


@pytest.mark.parametrize("oben", [0, 1, 5, 10, 11])
@pytest.mark.parametrize("hoehe", [1440, 2160])
def test_the_scroll_bar_tells_where_the_list_is(qapp, oben: int, hoehe: int) -> None:
    """An vier Bildern von Peter ergab es 0 und 9 von 16, 5 und 22 von 28,
    auch auf 1080, 1200 und 1600 Zeilen umgerechnet."""
    bild = _seite(oben)
    if hoehe != 1440:
        bild = bild.scaledToHeight(hoehe, Qt.TransformationMode.SmoothTransformation)
    assert r.read_recruits(bild).scroll == Scroll(oben, 17)


def test_without_a_clear_scroll_bar_nothing_follows(qapp) -> None:
    assert r.read_recruits(_bild((), eigene=ALLE[:3])).scroll is None       # keiner da
    zwischen = _seite(5)
    maler = QPainter(zwischen)
    maler.fillRect(LINKS + 756 + 600, 405, 40, 20, _grau(2))                 # etwas liegt darüber
    maler.end()
    assert r.read_recruits(zwischen).scroll is None
    assert r.read_recruits(_seite(5, 60)).scroll is None                    # ein Pixel = eine Zeile
    # Steht die Zahl darüber da, geht es auch dann, und sie muss nicht genau stimmen.
    g = r._Grau(_seite(20, 60, leute=ALLE * 4))
    assert r._scroll(g, LINKS + 756, 60) == Scroll(20, 60)
    g = r._Grau(_seite(9, 16))
    assert r._scroll(g, LINKS + 756, 18) == Scroll(9, 16)                   # "Show Idle Only"


def _arbeiter(i: int, zeile: int = 0) -> Recruit:
    return Recruit(zeile, (Skill("Mining", 1),), None, i, own=True)


def _lies(liste: follow.OwnList, oben: int, zeilen: int = 17, ab: int = 100) -> None:
    liste.read(Scroll(oben, zeilen), [_arbeiter(ab + oben + z, z) for z in range(min(7, zeilen - oben))])


def test_the_order_grows_page_by_page_and_stops_at_both_ends() -> None:
    liste = follow.OwnList()
    assert not liste.turn(1) and liste.visible() == []
    _lies(liste, 0)
    assert not liste.turn(-1)                       # oben dreht man ins Leere
    assert liste.turn(3)
    assert [(w.row, w.wage) for w in liste.visible()] == [(0, 103), (1, 104), (2, 105), (3, 106)]
    _lies(liste, 7)
    assert liste.turn(-4) and [w.wage for w in liste.visible()] == list(range(103, 110))
    _lies(liste, 11)
    assert not liste.turn(5) and liste.at.top == 11 and len(liste.visible()) == 6
    assert liste.turn(-99) and liste.at.top == 0 and len(liste.known) == 17


@pytest.mark.parametrize("danach", [{"zeilen": 16}, {"ab": 200}])
def test_a_changed_list_forgets_the_old_order(danach: dict) -> None:
    """Jemand ist gegangen, oder die Seite passt nicht zu dem, was dort stand."""
    liste = follow.OwnList()
    _lies(liste, 0)
    _lies(liste, 5, **danach)
    assert sorted(liste.known) == list(range(5, 12))
    liste.read(None, [_arbeiter(1)])
    assert liste.at is None and not liste.known


def test_the_wheel_counts_whole_clicks(qapp) -> None:
    gedreht: list[int] = []
    rad = follow.Wheel(gedreht.append)
    for delta in (120, -120, -360, 0, 60, 60, 40, -80, -40):
        rad.turned(delta)
    assert gedreht == [-1, 1, 3, -1, 1]             # nach unten positiv, Bruchteile gesammelt


def test_only_the_wheel_is_heard() -> None:
    """RAWINPUT, wie es in winuser.h steht: Kopf, Flags, Knöpfe, Rad, Bewegung."""
    def meldung(knoepfe: int, daten: int, art: int = 0) -> bytes:
        return (struct.pack("@IIPP", art, 48, 0, 0)
                + struct.pack("<HHHhIiiI", 0, 0, knoepfe, daten, 0, 7, -3, 0))
    assert follow.wheel_delta(meldung(0x0400, -120)) == -120
    assert follow.wheel_delta(meldung(0x0400, 240)) == 240
    assert follow.wheel_delta(meldung(0, 0)) == follow.wheel_delta(meldung(0x0001, 0)) == 0
    assert follow.wheel_delta(meldung(0x0800, 120)) == 0                    # das Rad zur Seite
    assert follow.wheel_delta(meldung(0x0400, 120, art=1)) == 0             # eine Tastatur
    assert follow.wheel_delta(b"") == 0


def test_the_notes_move_with_the_list(panel, welt, monkeypatch) -> None:  # noqa: F811
    maus = {"wo": QPoint(LINKS + 756 + 200, 600)}
    monkeypatch.setattr(rp.QCursor, "pos", lambda: maus["wo"])
    laeuft: list[str] = []
    monkeypatch.setattr(panel.wheel, "start", lambda: laeuft.append("an"))
    panel.overlay.on_hide = lambda: laeuft.append("aus")

    def eigene() -> list[tuple[int, str]]:
        ecke = panel.overlay.geometry().topLeft()
        return [(round((label.geometry().translated(ecke).top() - 390) / 97.25), label.text().split("· ")[1][:5])
                for label in panel.overlay.labels if label.x() + ecke.x() > LINKS + 700]
    welt["bild"] = _seite(0, angebote=ZEILEN)
    panel.read_now()
    assert laeuft == ["an"] and "7 of 17 rows read" in panel.status.text()
    assert eigene() == [(z, f"{100 + z}/h") for z in range(7)]
    raulf = [label.text() for label in panel.overlay.labels[:3]]
    flaeche = panel.overlay.geometry()
    panel._gedreht(2)
    assert eigene() == [(z, f"{102 + z}/h") for z in range(5)]              # zwei noch nicht gelesen
    assert [label.text() for label in panel.overlay.labels[:3]] == raulf    # Raulfs bleiben stehen
    assert panel.overlay.geometry() == flaeche and laeuft == ["an"]
    panel._gedreht(9)
    assert eigene() == [] and not panel.overlay.isHidden()
    welt["bild"] = _seite(11, angebote=ZEILEN)
    panel.read_now()
    panel._gedreht(-2)
    assert "13 of 17 rows read" in panel.status.text()
    assert eigene() == [(z, f"{109 + z}/h") for z in range(2, 7)]
    maus["wo"] = QPoint(LINKS + 100, 600)                                    # über Raulfs Liste
    panel._gedreht(1)
    assert eigene()[0] == (2, "111/h")
    # Nach einem Klick kann die Liste anders sein.
    maus["wo"] = QPoint(LINKS + 756 + 200, 600)
    welt["maus"] = True
    panel.overlay._geklickt()
    assert panel.overlay.isHidden() and laeuft[-1] == "aus"
    panel._gedreht(1)
    assert panel.overlay.isHidden()
    panel.read_now()
    assert "6 of 17 rows read" in panel.status.text()


def test_a_list_without_a_scroll_bar_keeps_its_notes_in_place(panel, welt, monkeypatch) -> None:  # noqa: F811
    monkeypatch.setattr(rp.QCursor, "pos", lambda: QPoint(LINKS + 956, 600))
    monkeypatch.setattr(panel.wheel, "start", lambda: pytest.fail("nichts zu hören"))
    welt["bild"] = _bild(ZEILEN, eigene=ALLE[:3])
    panel.read_now()
    vorher = [QRect(label.geometry()) for label in panel.overlay.labels]
    panel._gedreht(1)
    assert [label.geometry() for label in panel.overlay.labels] == vorher and len(vorher) == 6
    assert "mouse wheel" not in panel.status.text()
