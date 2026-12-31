"""Was das Erz an einer Station noch kostet (§4.102)."""

from __future__ import annotations

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QPainter

from pvx_kingsmarch import look, work_cost
from pvx_kingsmarch import workers as w
from pvx_kingsmarch.work_cost import Hand
from tests.test_kingsmarch_crew import _tut
from tests.test_kingsmarch_recruits import (VORRAT, _fenster, _grau, _strich, _ziffer, panel,  # noqa: F401
                                            welt)

SCHMELZE = (378, 1462, 1862, 490, 0)            # Peters Bild, 2026-12-27
MITTE = 1280


def test_the_time_matches_the_one_the_game_showed() -> None:
    """Dort stand "All work complete in: 04:08:07", ein Arbeiter mit Rang IV."""
    gold, stunden = work_cost.estimate(SCHMELZE, [Hand(4, 840)])
    assert stunden == pytest.approx(4 + 8 / 60 + 7 / 3600, rel=0.01)
    assert gold == pytest.approx(840 * stunden)


def test_more_hands_only_cost_the_difference_in_price() -> None:
    """Peter, 2026-12-30: "was würde mich das kosten?" 688 Crimson Iron und 313 Orichalcum."""
    mengen = (688, 313, 0, 0, 0)
    allein = work_cost.estimate(mengen, [Hand(1, 100)])
    zu_dritt = work_cost.estimate(mengen, [Hand(1, 100)] * 3)
    assert zu_dritt == (pytest.approx(allein[0]), pytest.approx(allein[1] / 3))
    text = work_cost.note(mengen, [Hand(2, 129), Hand(1, 91)], [Hand(1, 102), Hand(1, 104), Hand(5, 366)])
    assert text == ("<b>All the ore here</b><br>as it is: about 170 gold, 47 min<br>"
                    "with 3 more ✅: about 200 gold, 15 min")


@pytest.mark.parametrize(("mengen", "hier", "dazu", "text"), [
    ((0,) * 5, [Hand(1, 100)], [], ""),
    ((), [Hand(1, 100)], [], ""),                               # nicht zu lesen
    ((540, 0, 0, 0, 0), [], [], ""),
    ((540, 0, 0, 0, 0), [], [Hand(1, 95)], "with 1 ✅: about 95 gold, 1 h 00 min"),
    ((5400, 0, 0, 0, 0), [Hand(1, 1234)], [], "as it is: about 12,340 gold, 10 h 00 min"),
    ((1, 0, 0, 0, 0), [Hand(5, 366)], [], "as it is: about 0 gold, 1 min")])
def test_the_note_says_only_what_is_known(mengen, hier, dazu, text) -> None:
    soll = f"<b>All the ore here</b><br>{text}" if text else ""
    assert work_cost.note(mengen, hier, dazu) == soll


def _mine(hier, frei, plaetze: str, vorrat=(688, 313, 0, 0, 0), untaetig=()):
    """Die Mine, wer ``untaetig`` ist (Zeilen rechts), "2/12" unter dem Titel."""
    bild = _fenster("Mining", frei, hier, vorrat=vorrat, erz=4)
    maler = QPainter(bild)
    x = MITTE - 240
    for zeichen in plaetze:
        if zeichen == "/":
            _strich(maler, x + 1, 296, buchstabe=False)
            x += 10
        else:
            x = _ziffer(maler, zeichen, x, 300) + 1
    maler.end()
    for zeile in untaetig:
        _tut(bild, 49, 1470, zeile)
    return bild


TERJE, BILE = ((("Mining", 2), ("Farming", 1)), 129), ((("Mining", 1),), 91)
FREI = [((("Mining", 1),), 102), ((("Mining", 1),), 104), ((("Mining", 1),), 237), ((("Mining", 5),), 366),
        ((("Farming", 3),), 217)]


@pytest.mark.parametrize("plaetze", ["0/6", "2/12", "5/6", "8/12", "1/3"])
@pytest.mark.parametrize("hoehe", [1080, 1440, 2160])
def test_places_and_amounts_are_read(qapp, plaetze: str, hoehe: int) -> None:
    bild = _mine([TERJE], FREI, plaetze)
    if hoehe != 1440:
        bild = bild.scaledToHeight(hoehe, Qt.TransformationMode.SmoothTransformation)
    fenster = w.read_workers(bild)
    assert fenster.places == tuple(map(int, plaetze.split("/")))
    assert fenster.amounts == (688, 313, 0, 0, 0)
    ohne = w.read_workers(_fenster("Smelting", FREI, (), vorrat=VORRAT, namen=(0,)))
    assert ohne.amounts == () and ohne.places is None           # in der Stadt nur die erste Ziffer


def _kosten(panel) -> list[str]:  # noqa: F811
    return [label.text() for label in panel.overlay.labels if "All the ore here" in label.text()]


def test_the_note_stands_below_the_list(panel, welt) -> None:  # noqa: F811
    welt["bild"] = _mine([TERJE, BILE], FREI, "2/12", untaetig=(0, 1, 2, 3, 4))
    panel.read_now()
    # 237/h ist zu teuer, und für 217/h gibt es keinen Bergmann.
    assert _kosten(panel) == [work_cost.note((688, 313, 0, 0, 0), [Hand(2, 129), Hand(1, 91)],
                                             [Hand(1, 102), Hand(1, 104), Hand(5, 366)])]
    schild = panel.overlay.labels[-1]
    ecke = schild.geometry().translated(panel.overlay.geometry().topLeft())
    assert ecke.top() > 1180 and ecke.right() < 1480            # unter dem Fenster, neben "Show Idle Only"
    assert schild.bar is None and look.NOTE_BORDERS[look.PLAIN] in schild.styleSheet()


def test_only_idle_ones_and_only_as_many_as_fit(panel, welt) -> None:  # noqa: F811
    for untaetig, plaetze, dazu in (((0, 1, 3), "2/3", [Hand(1, 102)]),
                                    # Der erste arbeitet inzwischen woanders.
                                    ((1, 3), "2/12", [Hand(1, 104), Hand(5, 366)]), ((0, 1), "2/2", [])):
        panel.overlay.hide()
        welt["bild"] = _mine([TERJE, BILE], FREI, plaetze, untaetig=untaetig)
        panel.read_now()
        assert _kosten(panel) == [work_cost.note((688, 313, 0, 0, 0), [Hand(2, 129), Hand(1, 91)], dazu)]


def test_nothing_is_said_while_someone_there_is_unread(panel, welt) -> None:  # noqa: F811
    welt["bild"] = _mine([TERJE, BILE], FREI, "8/12", untaetig=(0,))
    panel.read_now()
    assert _kosten(panel) == [] and len(panel.overlay.labels) == 7
