"""Karten im Mapping-Fenster: Kosten, Vergleich und Uhr (§4.100)."""

from __future__ import annotations

from datetime import datetime, timedelta
from types import SimpleNamespace

from PySide6.QtCore import QRect
from PySide6.QtGui import QColor, QImage, QPainter

from poe_view.extras import api
from poe_view.extras.api import Word
from pvx_kingsmarch import clock, look, maps
from pvx_kingsmarch import shipping_panel as sp
from pvx_kingsmarch.maps import Clock, Found, Quote, Team, Try, read_maps
from tests.test_kingsmarch_ports import _schreibe
from tests.test_kingsmarch_recruits import _grau, panel, welt  # noqa: F401

KONTO, LIGA = "TestAccount#1234", "Covens"
T0 = datetime(2026, 12, 28, 1, 42)
TITEL = (772, 233)
TOOLTIP = ("Expected Map Completion: 100%", "Expected Map Completion Time: 00:22:32",
           "1% chance for an Atlas Runner to be permanently killed in this", "Map")


def _mapping(tooltip=TOOLTIP, belegt: int = 1, zeit: str = "", laeufer: str = "4/6", titel: str = "MAPPING'"):
    """Bild und Texterkennung; die liefert wie Windows nur, was im Ausschnitt liegt."""
    bild = QImage(2560, 1440, QImage.Format.Format_RGB32)
    bild.fill(_grau(7))
    maler, woerter = QPainter(bild), []

    def satz(text: str, x: int, y: int) -> None:
        for teil in text.split():
            woerter.append(Word(teil, x, y, 10 * len(teil), 18))
            x += 10 * len(teil) + 9
    satz(titel, *TITEL)
    satz("SUSPEND MAPPING", 890, 984)
    if tooltip:
        satz("MAP (TIER 1)", 500, 387)
        for i, zeile in enumerate(tooltip):
            satz(zeile, 715, 417 + 29 * i)
    for k in range(belegt):
        maler.fillRect(394 + round(k * 73.7), 572, 72, 72, QColor(30, 60, 110))
    for i, ziffer in enumerate(zeit):
        _schreibe(maler, int(ziffer), 397 + 10 * i + 5 * (i // 2), 602, _grau(250))
    maler.end()

    def erkennen(ausschnitt: QImage) -> list[Word]:
        ort = erkennen.orte[(ausschnitt.width(), ausschnitt.height())]
        liste = [*woerter, *([Word(laeufer, 822, 301, 40, 22)] if ausschnitt.width() == 130 else [])]
        return [w._replace(x=w.x - ort[0], y=w.y - ort[1]) for w in liste
                if ort[0] <= w.x < ort[0] + ausschnitt.width() and ort[1] <= w.y < ort[1] + ausschnitt.height()]
    erkennen.orte = {(2560, 880): (0, 180), (130, 44): (760, 290), (740, 125): (707, 407)}
    return bild, erkennen


def _try(*loehne: int, sekunden: int = 1352, erfolg: int = 100, bis: int | None = None, risiko: int = 0,
         stufe: int = 1, read: datetime = T0) -> Try:
    return Try(stufe, loehne, erfolg, bis or erfolg, sekunden, risiko, read)


# --- Lesen -------------------------------------------------------------------- #

def test_the_tooltip_of_a_map_is_read() -> None:
    fund = read_maps(*_mapping())
    assert (fund.runners, fund.quote, fund.left, fund.waiting) == (4, Quote(1, 100, 100, 1352, 1), None, 0)
    assert fund.note == QRect(605, 688, 470, 112)


def test_what_two_readings_do_not_agree_on_is_left_open() -> None:
    bild, erkennen = _mapping()

    def wackelig(b: QImage) -> list[Word]:
        return [w._replace(text="70%") if w.text == "100%" and b.width() == 740 else w for w in erkennen(b)]
    assert read_maps(bild, wackelig).quote == Quote(1, None, None, 1352, 1)
    ohne_zahl = (*TOOLTIP[:2], "chance for an Atlas Runner")        # nicht lesbar ist nicht "kein Risiko"
    assert read_maps(*_mapping(ohne_zahl)).quote.risk is None
    assert read_maps(*_mapping(TOOLTIP[:2])).quote.risk == 0


def test_the_completion_is_often_a_range() -> None:
    """Peters Reihe vom 2026-12-28: "13-40%" mit einem Läufer bis "100%" mit sechs."""
    def quote(erfolg: str) -> Quote:
        return read_maps(*_mapping((f"Expected Map Completion: {erfolg}", *TOOLTIP[1:]))).quote
    assert quote("13-40%")[:3] == (1, 13, 40) and quote("94–100%")[1:3] == (94, 100)
    for verlesen in ("1340%", "40-13%", "13-140%", "13 40%"):
        assert quote(verlesen)[1:3] == (None, None)


def test_the_number_of_runners_comes_from_its_digits(monkeypatch) -> None:
    """Windows liest "1/6" als "116" oder gar nicht."""
    def laeufer(ziffern: str, wort: str = "", hoehe: int = 1440) -> int | None:
        bild, erkennen = _mapping((), laeufer=wort)
        maler = QPainter(bild)
        for i, ziffer in enumerate(ziffern):
            maler.save()
            maler.translate(772 + 28 * i, 301)          # doppelt so groß wie die auf der Karte
            maler.scale(2, 2)
            _schreibe(maler, int(ziffer), 0, 0, _grau(250))
            maler.restore()
        maler.end()
        if hoehe != 1440:
            bild = bild.scaledToHeight(hoehe)
        return read_maps(bild, erkennen).runners
    assert [laeufer(z) for z in ("116", "216", "616")] == [1, 2, 6]
    assert laeufer("216", wort="4/6") == 2 and laeufer("", wort="4/6") == 4
    assert laeufer("214") is laeufer("16") is laeufer("916") is None    # kein "x/6"
    # Verschwommen, in 1080 Zeilen, wurde aus der 3 eine 5: Dann zählt nur Windows.
    monkeypatch.setattr(maps, "_laeufer", lambda feld: 5)
    assert [laeufer("", "3/6", h) for h in (1080, 1440, 2160)] == [3, 5, 5]


def test_the_time_on_a_running_map_and_those_behind_it() -> None:
    fund = read_maps(*_mapping((), belegt=3, zeit="002211"))
    assert fund.left == timedelta(minutes=22, seconds=11) and fund.waiting == 2 and fund.quote is None
    assert read_maps(*_mapping((), zeit="007811")).left is None     # 78 Minuten: verlesen
    assert read_maps(*_mapping((), belegt=0)).waiting == 0


def test_other_windows_are_no_map_device() -> None:
    assert read_maps(*_mapping((), titel="HARBOUR")) is None        # "Suspend Mapping" allein zählt nicht


# --- Rechnen ------------------------------------------------------------------ #

def test_the_gold_is_wage_times_duration() -> None:
    v = _try(254, 288, 117, 111)
    assert round(v.gold) == 289 and v.per_full_map == v.gold
    assert _try(100, sekunden=3600, erfolg=50).per_full_map == 200
    assert _try(100, sekunden=3600, erfolg=20, bis=60).per_full_map == 250      # die Mitte zählt


def test_a_cheap_crew_that_dies_is_not_the_best() -> None:
    """Peters Reihe: zwei Leute 31–94 % und 11 % Risiko, drei 51–100 % und 1 %."""
    fund = Found(2, Quote(2, 31, 94, 1661, 11), None, 0, QRect(), QRect())
    zwei = _try(111, 117, sekunden=1661, erfolg=31, bis=94, risiko=11, stufe=2)
    drei = _try(111, 117, 254, sekunden=1514, erfolg=51, bis=100, risiko=1, stufe=2)
    assert zwei.gold / 0.625 < drei.gold / 0.755 and drei.per_full_map < zwei.per_full_map
    text, ton = maps.note(fund, zwei, (zwei, drei), None)
    assert "<b>105 gold</b>" in text and "31–94% in 0:27 h, 11% risk" in text and "608 per full map" in text
    assert "Better: 3 workers for 482/h, 302" in text and ton == look.WARN


def test_the_note_compares_crews_on_maps_of_the_same_tier() -> None:
    fund = Found(4, Quote(1, 100, 100, 1352, 1), None, 0, QRect(), QRect())
    ich, billig = _try(254, 288, 117, 111, risiko=1), _try(117, 111, sekunden=3600)
    text, ton = maps.note(fund, ich, (ich, _try(1, stufe=2)), None)
    assert "<b>289 gold</b> for this Tier 1 map" in text and "100% in 0:22 h, 1% risk" in text
    assert "press again to compare" in text and "314 per full map" in text and ton == look.PLAIN
    text, ton = maps.note(fund, ich, (ich, billig), None)
    assert "Better: 2 workers for 228/h, 228" in text and ton == look.WARN
    text, ton = maps.note(fund, billig, (ich, billig), None)
    assert "Best crew so far" in text and ton == look.GOOD
    # Halb geschafft ist nicht halb so teuer.
    halb = _try(200, sekunden=3600, erfolg=50)
    assert "400 per full map" in maps.note(fund, halb, (ich, halb), None)[0]
    assert maps.note(fund, halb, (ich, halb), None)[1] == look.WARN


def test_without_the_crew_the_note_says_how_to_get_the_gold() -> None:
    fund = Found(4, Quote(1, 100, 100, 1352, 1), None, 0, QRect(), QRect())
    assert "in the workers window of this device" in maps.note(fund, None, (), None)[0]
    assert "could not be read" in maps.note(fund._replace(quote=Quote(1, None, None, 1352, 1)), None, (), None)[0]
    team = Team((1, 2, 3, 4), T0)
    assert maps.usable(fund, team) and not maps.usable(fund._replace(runners=None), team)
    assert "How many workers?" in maps.note(fund._replace(runners=None), None, (), None)[0]
    assert not maps.usable(fund._replace(runners=3), team) and not maps.usable(fund, None)


def test_the_clock_adds_the_waiting_maps_if_their_time_is_known() -> None:
    fund = Found(2, None, timedelta(minutes=10), 2, QRect(), QRect())
    team, v = Team((111, 117), T0), _try(111, 117, sekunden=1200)
    assert maps.clock(fund, (v,), team, T0) == Clock(T0 + timedelta(minutes=50), 3)
    allein = Clock(T0 + timedelta(minutes=10), 1, 2)
    assert maps.clock(fund, (), team, T0) == allein
    assert maps.clock(fund, (_try(5),), team, T0) == allein                    # eine andere Mannschaft
    assert maps.clock(fund, (v,), team, T0 + timedelta(days=1)).maps == 1       # längst etwas anderes
    assert maps.clock(fund._replace(waiting=0), (), None, T0) == Clock(T0 + timedelta(minutes=10), 1)
    assert maps.clock(fund._replace(left=None), (v,), team, T0) is None


def test_the_file_keeps_crew_tries_and_clock() -> None:
    assert maps.load_team(KONTO, LIGA) is None and maps.load_tries(KONTO, LIGA) == ()
    maps.put_team(KONTO, LIGA, [288, 111], T0)
    maps.add_try(KONTO, LIGA, _try(111, 288))
    maps.add_try(KONTO, LIGA, _try(111, 288, sekunden=5, bis=100))             # dieselbe noch einmal
    maps.add_try(KONTO, LIGA, _try(111, 288, erfolg=31, bis=94, stufe=2))
    maps.put_clock(KONTO, LIGA, Clock(T0, 2, 1, True))
    assert maps.load_team(KONTO, LIGA) == Team((111, 288), T0)
    assert maps.load_tries(KONTO, LIGA) == (_try(111, 288, sekunden=5),
                                                _try(111, 288, erfolg=31, bis=94, stufe=2))
    assert maps.load_clock(KONTO, LIGA) == Clock(T0, 2, 1, True)
    maps.put_team(KONTO, LIGA, [288, None], T0)         # einer nicht zu lesen: die alte gilt nicht mehr
    assert maps.load_team(KONTO, LIGA) is None


# --- Die Taste ---------------------------------------------------------------- #

def test_the_key_at_the_map_device_stores_the_try_and_the_clock(panel, welt, monkeypatch) -> None:  # noqa: F811
    aufgehoben = []
    monkeypatch.setattr(api, "keep_image", lambda bild, fehlt, prefix="": aufgehoben.append(prefix))
    welt["bild"], _e = _mapping()
    maps.put_team("", LIGA, [254, 288, 117, 111])
    welt["karten"] = read_maps(*_mapping(zeit="002211"))
    panel.read_now()
    [versuch] = maps.load_tries("", LIGA)
    assert versuch.wages == (111, 117, 254, 288) and round(versuch.gold) == 289
    assert maps.load_clock("", LIGA).maps == 1
    [schild] = panel.overlay.labels
    assert "289 gold" in schild.text() and "done at" in schild.text()
    assert "289 gold for this Tier 1 map" in panel.status.text() and "<b>" not in panel.status.text()
    welt["karten"] = welt["karten"]._replace(runners=3, quote=Quote(1, None, None, 5, 1))
    panel.read_now()
    assert len(maps.load_tries("", LIGA)) == 1 and aufgehoben == ["map"]
    welt["karten"] = welt["karten"]._replace(quote=None, left=None)
    panel.read_now()
    assert "Point at a map" in panel.status.text() and panel.overlay.isHidden()


def test_the_workers_window_of_a_map_device_sets_the_crew(panel, welt) -> None:  # noqa: F811
    from tests.test_kingsmarch_recruits import FREI, HIER, _fenster
    welt["bild"] = _fenster("Mapping", FREI, HIER)
    panel.read_now()
    team = maps.load_team("", LIGA)
    assert team.wages == tuple(sorted(r.wage for r in panel.recruits if r.assigned)) and team.wages


# --- Bescheid sagen ----------------------------------------------------------- #

def test_the_clock_says_once_when_the_maps_are_done(qapp, monkeypatch) -> None:
    gong, status, schilder = [], [], []
    monkeypatch.setattr(api, "play_gong", lambda: gong.append(1))
    monkeypatch.setattr(api, "game_is_foreground", lambda: True)
    monkeypatch.setattr(clock.ShipClock, "_zeigen", lambda self, zeilen: schilder.extend(zeilen))
    uhr = clock.ShipClock()
    uhr._kontext = SimpleNamespace(account_name=lambda: KONTO, current_league=lambda: LIGA,
                                   show_status=status.append)
    maps.put_clock(KONTO, LIGA, Clock(T0, 1, 2))
    uhr.check(T0 - timedelta(seconds=1))
    assert gong == []
    uhr.check(T0)
    uhr.check(T0 + timedelta(seconds=20))
    assert gong == [1] and schilder == ["🗺 <b>1 map</b> done, 2 more waiting"] and len(status) == 1
    assert maps.load_clock(KONTO, LIGA).told
    maps.put_clock(KONTO, LIGA, Clock(T0 + timedelta(minutes=30), 2))
    uhr.check(T0 + timedelta(minutes=31))
    assert schilder[1:] == ["🗺 <b>2 maps</b> done"]


def test_the_tab_shows_when_the_maps_are_done(qapp) -> None:
    due = datetime.now() + timedelta(minutes=20)
    maps.put_clock(KONTO, LIGA, Clock(due, 3))
    p = sp.ShippingPanel(lambda: LIGA, lambda: KONTO)
    texte = " ".join(k.text() for k in p.tiles.findChildren(sp.QLabel))
    assert f"{due:%H:%M}" in texte and "3 maps done" in texte
    maps.put_clock(KONTO, LIGA, Clock(due - timedelta(days=1), 3))
    p.refresh()
    assert not any("maps done" in k.text() for k in p.tiles.findChildren(sp.QLabel) if k.isVisibleTo(p.tiles))
    p._uhr.stop()
