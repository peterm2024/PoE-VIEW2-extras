"""Die Hinweise wandern mit dem Mausrad mit (§4.84)."""

from __future__ import annotations

import struct

import pytest
from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtGui import QPainter
from tests.test_kingsmarch_recruits import LINKS, ZEILEN, _bild, _fenster, _grau, panel, welt  # noqa: F401

from pvx_kingsmarch import follow
from pvx_kingsmarch import recruit_panel as rp
from pvx_kingsmarch import recruits as r
from pvx_kingsmarch import workers as w
from pvx_kingsmarch.recruits import Recruit, Scroll, Skill

ALLE = [((("Farming", 1 + i % 4),), 100 + i) for i in range(17)]      # 17 eigene


def _seite(oben: int, zeilen: int = len(ALLE), angebote=(), leute=ALLE):
    """Raulfs Fenster, die rechte Liste ab der Zeile ``oben``, mit Scrollbalken."""
    bild = _bild(angebote, eigene=leute[oben:oben + 7])
    maler = QPainter(bild)
    lang = round(4450 / zeilen) - 2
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
    assert r.read_scroll(g, LINKS + 756 + r._BAHN_X, r._BAHN, 60) == Scroll(20, 60)
    g = r._Grau(_seite(9, 16))
    assert r.read_scroll(g, LINKS + 756 + r._BAHN_X, r._BAHN, 18) == Scroll(9, 16)                 # "Show Idle Only"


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


def _balken(bild, bahn: r.Track, x: int, oben: int, zeilen: int):
    """Der Griff eines Scrollbalkens, ``x`` von der linken Kante des Bildes."""
    maler = QPainter(bild)
    maler.fillRect(x - 4, bahn.top - 8, 16, bahn.bottom - bahn.top + 16, _grau(150))
    lang = round(bahn.size / zeilen) - 2
    platz = bahn.bottom - bahn.top + 1 - lang
    maler.fillRect(x, bahn.top + round(platz * oben / (zeilen - bahn.at_end)), 6, lang, _grau(2))
    maler.end()
    return bild


MITTE = 1280


def _station(frei: int, hier: int):
    """11 frei, 6 auf dem Feld, beide Listen ab der genannten Zeile."""
    bild = _fenster("Farming", ALLE[frei:frei + 6], ALLE[11 + hier:][:6])
    _balken(bild, w._BAHN, MITTE + w._BAHN_X[False], frei, 11)
    return _balken(bild, w._BAHN, MITTE + w._BAHN_X[True], hier, 6)


@pytest.mark.parametrize("hoehe", [1440, 2160])
def test_both_lists_of_a_station_have_their_own_scroll_bar(qapp, hoehe: int) -> None:
    bild = _station(6, 1)
    if hoehe != 1440:
        bild = bild.scaledToHeight(hoehe, Qt.TransformationMode.SmoothTransformation)
    assert w.read_workers(bild).scrolls() == {False: Scroll(6, 11, 5, 6), True: Scroll(1, 6, 5, 6)}
    assert w.read_workers(_fenster("Mining", ALLE[:3])).scrolls() == {False: None, True: None}


def test_the_list_in_the_harbour_shows_four_cards(qapp) -> None:
    for oben in (0, 2, 4):
        bild = _balken(_fenster("", ALLE[oben:oben + 4], hafen=True), w._HAFEN_BAHN,
                       MITTE + w._HAFEN_MITTE + w._HAFEN_BAHN_X, oben, 8)
        assert w.read_workers(bild).scroll == Scroll(oben, 8, 4, 4)
    liste = follow.OwnList()
    liste.read(Scroll(0, 8, 4, 4), [_arbeiter(i, i) for i in range(4)])
    liste.read(Scroll(4, 8, 4, 4), [_arbeiter(4 + i, i) for i in range(4)])
    # Die fünfte ist angeschnitten, ihr Hinweis stünde unter dem Fenster.
    assert not liste.turn(1) and liste.turn(-2) and [a.wage for a in liste.visible()] == [2, 3, 4, 5]


def test_at_a_station_only_the_list_under_the_mouse_moves(panel, welt, monkeypatch) -> None:  # noqa: F811
    """Peter, 2026-12-30: "es ist überall eine Karte pro Rasten"."""
    monkeypatch.setattr(panel.wheel, "start", lambda: None)
    maus = {"wo": QPoint(MITTE + 250, 700)}
    monkeypatch.setattr(rp.QCursor, "pos", lambda: maus["wo"])

    def loehne(hier: bool) -> list[tuple[int, int]]:
        ecke, blatt = panel.overlay.geometry().topLeft(), panel._sheet
        return [(zeile, int(label.text().split("· ")[1].split("/")[0]))
                for label in panel.overlay.labels for zeile in range(6)
                if label.geometry().translated(ecke) == blatt.label_rect(_arbeiter(0, zeile)._replace(assigned=hier))]
    welt["bild"] = _station(0, 0)
    panel.read_now()
    links = loehne(True)
    assert "12 of 17 rows read" in panel.status.text() and len(links) == 6
    assert loehne(False) == [(z, 100 + z) for z in range(6)]
    panel._gedreht(2)
    assert loehne(False) == [(z, 102 + z) for z in range(4)] and loehne(True) == links
    maus["wo"] = QPoint(MITTE - 150, 700)
    panel._gedreht(1)
    assert loehne(True) == [(z - 1, lohn) for z, lohn in links[1:]] and len(loehne(False)) == 4
    # Eine andere Station: Die Listen von vorhin gelten nicht mehr.
    welt["bild"] = _fenster("Mining", ALLE[:3])
    panel.read_now()
    assert panel._lists[False].at is None and len(panel.overlay.labels) == 3


def test_the_ore_of_a_worker_moves_along(panel, welt, monkeypatch) -> None:  # noqa: F811
    monkeypatch.setattr(panel.wheel, "start", lambda: None)
    monkeypatch.setattr(rp.QCursor, "pos", lambda: QPoint(MITTE - 150, 700))
    leute = [((("Mining", 1),), 100 + i) for i in range(8)]
    for oben in (0, 3):
        bild = _fenster("Mining", (), leute[oben:oben + 6], vorrat=(0, 500, 0, 0, 0), erz=4)
        welt["bild"] = _balken(bild, w._BAHN, MITTE + w._BAHN_X[True], oben, 8)
        panel.read_now()
    erz = panel.overlay.labels[0].text().split("<br>")[1]
    assert "Orichalcum" in erz
    panel._gedreht(-3)
    assert [label.text().split("<br>")[1].split("/h")[0] for label in panel.overlay.labels] == [erz.split("/h")[0]] * 6
    welt["bild"] = _fenster("Farming", ALLE[:3])
    panel.read_now()
    assert panel._ores == {}                                # dort arbeitet keiner an Erz
