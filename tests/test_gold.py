"""Gold (ARCHITEKTUR §4.103): lesen, aufheben, Zeitachse, Taste, Fenster.

Peters Bildschirmfotos liegen nicht im Repo. ``_bild`` zeichnet den Kasten aus
denselben Mustern, mit denen verglichen wird: Geprüft wird der Weg vom Bild zur
Zahl; ob die Muster dem Spiel gleichen, ist an den echten Bildern gemessen.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest
from PySide6.QtGui import QColor, QImage

import pvx_gold as gold
import pvx_kingsmarch as kingsmarch
from poe_view import extras
from poe_view.extras import api, loader
from poe_view.services.digit_patterns import PATTERNS
from poe_view.services.season_log import Season
from pvx_gold import gold_log as gl
from pvx_gold import graph, live, window
from pvx_gold.reading import FIELD, read_gold

SEASONS = [Season("Allflame", datetime(2026, 7, 24, 22)), Season("Coven", datetime(2026, 11, 13, 20))]
JETZT = datetime(2026, 12, 30, 2, 30)
SCHRIFT, GRUND = "#e0c264", "#080808"


def _bild(text: str, schrift: str = SCHRIFT, grund: str = GRUND, rechts: int = 104,
          breite: int = 2560) -> QImage:
    """Das Spielfenster mit "859.339" im Kasten, von rechts nach links gesetzt."""
    bild = QImage(breite, 1440, QImage.Format.Format_RGB32)
    bild.fill(QColor("#303030"))
    links, oben = breite + FIELD.x(), FIELD.y()
    for y in range(oben - 4, oben + FIELD.height() + 4):
        for x in range(links - 50, links + FIELD.width()):
            bild.setPixelColor(x, y, QColor(grund))
    x1, farbe = links + rechts, QColor(schrift)
    for zeichen in reversed(text):
        if zeichen == ".":
            for x in (x1 - 1, x1):
                bild.setPixelColor(x, oben + 20, farbe)
            x1 -= 4
            continue
        breit, zeilen = min(PATTERNS[zeichen], key=lambda m: abs(len(m[1]) - 14))
        for y, bits in enumerate(zeilen):
            for x in range(breit):
                if bits >> (breit - 1 - x) & 1:
                    bild.setPixelColor(x1 - breit + 1 + x, oben + 6 + y, farbe)
        x1 -= breit + 2
    return bild


# --- Lesen ----------------------------------------------------------------- #

@pytest.mark.parametrize("text, wert", [("859.339", 859339), ("1.204.876", 1204876), ("540", 540),
                                        ("12.045", 12045)])
def test_the_gold_in_the_inventory_is_read(qapp, text, wert) -> None:
    assert read_gold(_bild(text)) == wert


def test_the_box_hangs_at_the_right_edge(qapp) -> None:
    assert read_gold(_bild("859.339", breite=3440)) == 859339


@pytest.mark.parametrize("text, wie", [
    ("", {}),                                       # kein Inventar
    ("859.339", {"schrift": "#d0d0d0"}),            # nicht golden
    ("859.339", {"grund": "#484848"}),              # nicht der dunkle Kasten
    ("859.339", {"rechts": 88}),                    # endet woanders
    ("59.339", {"text2": "859339"}),                # Trennzeichen fehlt
    (".339", {}),                                   # vorn fehlt etwas
])
def test_anything_else_gives_nothing(qapp, text, wie) -> None:
    text = wie.pop("text2", text)
    assert read_gold(_bild(text, **wie)) is None


def test_a_tiny_picture_gives_nothing(qapp) -> None:
    assert read_gold(QImage()) is None


# --- Aufheben -------------------------------------------------------------- #

def _r(tag: int, wert: int, monat: int = 12, stunde: int = 20) -> gl.Reading:
    return gl.Reading(datetime(2026, monat, tag, stunde), wert)


def test_readings_are_kept_per_account_and_league() -> None:
    assert gl.add("A#1", "Covens", _r(2, 200)) and gl.add("A#1", "Covens", _r(1, 100))
    assert gl.add("A#1", "Standard", _r(3, 5)) and gl.add("B#2", "Covens", _r(3, 7))
    assert gl.load("A#1") == {"Covens": [_r(1, 100), _r(2, 200)], "Standard": [_r(3, 5)]}
    assert gl.load("B#2") == {"Covens": [_r(3, 7)]} and gl.load("C#3") == {}


def test_pressing_twice_is_one_reading() -> None:
    erste = _r(2, 200)
    for nach, wert in ((0, 200), (30, 200), (40, 230), (130, 230)):
        assert gl.add("A", "Covens", gl.Reading(erste.at + timedelta(seconds=nach), wert))
    assert [r.gold for r in gl.load("A")["Covens"]] == [200, 230, 230]


@pytest.mark.parametrize("inhalt", ["{kaputt", "[]", '{"Covens": 5}'])
def test_a_file_we_do_not_understand_is_left_alone(inhalt) -> None:
    gl.path("A").parent.mkdir(parents=True, exist_ok=True)
    gl.path("A").write_text(inhalt, encoding="utf-8")
    assert not gl.add("A", "Covens", _r(2, 200)) and gl.load("A") == {}
    assert gl.path("A").read_text(encoding="utf-8") == inhalt


def test_a_line_we_do_not_understand_stays_in_the_file() -> None:
    gl.add("A", "Covens", _r(1, 100))
    roh = json.loads(gl.path("A").read_text(encoding="utf-8"))
    roh["Covens"].append({"at": "gestern"})
    gl.path("A").write_text(json.dumps(roh), encoding="utf-8")
    gl.add("A", "Covens", _r(2, 200))
    assert [r.gold for r in gl.load("A")["Covens"]] == [100, 200]
    assert "gestern" in gl.path("A").read_text(encoding="utf-8")


# --- Zeitachse ------------------------------------------------------------- #

def test_the_axis_is_the_whole_season() -> None:
    vorbei = gl.span_at(datetime(2026, 9, 1), SEASONS, JETZT)
    assert vorbei == ("Allflame", SEASONS[0].start, SEASONS[1].start, False)
    laufend = gl.span_at(JETZT, SEASONS, JETZT)
    assert laufend[:2] == tuple(SEASONS[1]) and laufend.expected
    # So lang wie die davor, und nie zu Ende, solange sie läuft.
    assert laufend.end - laufend.start == SEASONS[1].start - SEASONS[0].start
    spaet = datetime(2027, 6, 1)
    assert gl.span_at(spaet, SEASONS, spaet).end == spaet


def test_without_a_season_before_it_sixteen_weeks_are_assumed() -> None:
    assert gl.span_at(JETZT, SEASONS[1:], JETZT).end == SEASONS[1].start + timedelta(weeks=16)
    ohne = gl.span_at(JETZT, [], JETZT)
    assert (ohne.season, ohne.start, ohne.expected) == ("", datetime(2026, 12, 30), True)
    assert gl.span_at(datetime(2026, 7, 1, 5), SEASONS, JETZT).end == SEASONS[0].start


def test_a_permanent_league_is_split_by_season() -> None:
    coven = gl.span_at(JETZT, SEASONS, JETZT)
    assert gl.title("HC Covens", coven) == "HC Covens"
    assert gl.title("Standard", coven) == "Standard, Coven"


def test_the_change_is_measured_over_at_least_that_long() -> None:
    alle = [_r(1, 100), _r(10, 500), _r(19, 900), _r(20, 700)]
    assert gl.change(alle, timedelta(0)) == (-200, timedelta(days=1))
    assert gl.change(alle, timedelta(days=7)) == (200, timedelta(days=10))
    assert gl.change(alle[1:3], timedelta(days=30)) == (400, timedelta(days=9))
    assert gl.change(alle[:1], timedelta(0)) is None


def test_the_tiles_say_what_changed() -> None:
    assert window.tiles([]) == [] and len(window.tiles([_r(1, 100)])) == 1
    kacheln = window.tiles([_r(1, 100), _r(10, 5000), _r(19, 900), _r(20, 700)])
    assert [k.value for k in kacheln] == ["700", "-200", "-4,300", "5,000"]
    assert [k.caption for k in kacheln] == [
        "gold on 20 Dec, 20:00", "since the last reading, 24 h before", "in 10 days",
        "your highest, 10 Dec"]
    # Dieselbe Zeit zweimal wäre dieselbe Kachel zweimal.
    assert len(window.tiles([_r(1, 100), _r(20, 700)])) == 2


@pytest.mark.parametrize("wert", [0, 7, 540, 98214, 859339, 1000000, 3539289, 99999999])
def test_the_axis_has_a_few_round_values(wert) -> None:
    skala = graph.ticks(wert)
    assert skala[0] == 0 and wert < skala[-1] and 2 <= len(skala) <= 6
    assert len({b - a for a, b in zip(skala, skala[1:])}) == 1
    assert len({graph.short(w) for w in skala}) == len(skala)


def test_short_never_rounds() -> None:
    assert [graph.short(w) for w in (0, 500, 25_000, 1_250_000)] == ["0", "500", "25K", "1.25M"]


# --- Graph ----------------------------------------------------------------- #

@pytest.fixture
def bild_graph(qapp):
    g = graph.GoldGraph()
    g.resize(900, 300)
    span = gl.span_at(JETZT, SEASONS, JETZT)
    g.show_readings([_r(14, 4000, 11), _r(1, 400_000), _r(20, 859_339)], span, JETZT, "Covens", "leer")
    return g


def test_the_graph_runs_from_the_first_to_the_last_day(bild_graph) -> None:
    flaeche, span = bild_graph.plot(), bild_graph._span
    assert bild_graph.x_of(span.start) == flaeche.left()
    assert bild_graph.x_of(span.end) == pytest.approx(flaeche.right())
    punkte = bild_graph.points()
    assert punkte[0].x() < punkte[1].x() < punkte[2].x() < bild_graph.x_of(JETZT)
    assert flaeche.top() < punkte[2].y() < punkte[1].y() < punkte[0].y() < flaeche.bottom()
    tage = bild_graph.days()
    assert tage[0] == span.start and len(tage) >= 4 and tage[-1] <= span.end


def test_the_mouse_finds_the_nearest_reading(bild_graph) -> None:
    x = bild_graph.points()[1].x()
    assert bild_graph.reading_at(x + 10) == 1 and bild_graph.reading_at(x + 60) is None
    assert bild_graph.tooltip(1) == "400,000 gold\n1 Dec, 20:00\n+396,000 in 17 days"
    assert bild_graph.tooltip(0) == "4,000 gold\n14 Nov, 20:00"


def test_the_line_is_painted_and_the_empty_graph_has_none(bild_graph) -> None:
    def gold_pixel() -> int:
        b = bild_graph.grab().toImage()
        farben = {QColor(f).rgb() for f in graph.LINE.values()}
        return sum(b.pixel(x, y) in farben for x in range(b.width()) for y in range(b.height()))
    assert gold_pixel() > 200
    bild_graph.show_readings([], bild_graph._span, JETZT, "Covens", "leer")
    assert gold_pixel() == 0


# --- Taste ----------------------------------------------------------------- #

class _Hotkey:
    vergeben: dict[str, object] = {}
    fremd = False

    def __init__(self, callback, hotkey_id=0) -> None:
        self.callback, self.id, self.name = callback, hotkey_id, None

    @property
    def active(self) -> bool:
        return self.name is not None

    def register(self, name) -> bool:
        if self.fremd or name in self.vergeben:
            return False
        self.name = name
        self.vergeben[name] = self
        return True

    def unregister(self) -> None:
        self.vergeben.pop(self.name, None)
        self.name = None


@pytest.fixture
def spiel(qapp, monkeypatch):
    """Das Spiel ist vorn; ``spiel.gebiet``, ``.liga``, ``.bild`` sind zu ändern."""
    stand = SimpleNamespace(gebiet="Hideout", liga="Covens", bild=_bild("859.339"), vorn=True)
    monkeypatch.setattr(_Hotkey, "vergeben", {})
    monkeypatch.setattr(_Hotkey, "fremd", False)
    monkeypatch.setattr(api, "GlobalHotkey", _Hotkey)
    monkeypatch.setattr(api, "game_is_foreground", lambda: stand.vorn)
    monkeypatch.setattr(api, "grab_game_window", lambda: stand.bild)
    stand.gemeldet = []
    stand.gold = live.GoldListener(lambda: stand.gemeldet.append(1))
    stand.kontext = SimpleNamespace(current_area=lambda: stand.gebiet, account_name=lambda: "A",
                                    current_league=lambda: stand.liga)
    stand.module = [extras.Extra("gold", "", "", "", None, None, wants_key=stand.gold.wants_key,
                                 listener=stand.gold)]
    monkeypatch.setattr(loader, "loaded", lambda: stand.module)
    yield stand
    stand.gold.stop()


def _an(spiel) -> bool:
    spiel.gold.check()
    return bool(spiel.gold._hotkey.active)


@pytest.mark.parametrize("ereignis", ["zone_changed", "items_updated", "log_lines", "switched"])
def test_the_key_works_without_the_window(spiel, ereignis) -> None:
    assert not spiel.gold.wants_key()                   # das Programm startet erst
    getattr(spiel.gold, ereignis)(*[spiel.kontext, None][:1 if ereignis == "switched" else 2])
    assert spiel.gold._timer.isActive() and _an(spiel)
    spiel.gold.stop()
    assert not spiel.gold._hotkey.active and not spiel.gold.wants_key()


def test_one_press_is_one_reading_and_nothing_in_the_game(spiel) -> None:
    spiel.gold.watch(spiel.kontext)
    assert _an(spiel)
    _Hotkey.vergeben["^"].callback()
    assert [r.gold for r in gl.load("A")["Covens"]] == [859339]
    assert spiel.gold.note.endswith("859,339 gold read") and spiel.gemeldet
    spiel.bild = _bild("")
    spiel.gold.pressed()
    spiel.bild = None
    spiel.gold.pressed()
    assert len(gl.load("A")["Covens"]) == 1 and "no gold found" in spiel.gold.note


def test_a_reading_that_could_not_be_saved_says_so(spiel, monkeypatch) -> None:
    spiel.gold.watch(spiel.kontext)
    monkeypatch.setattr(gl, "add", lambda *a: False)
    spiel.gold.pressed()
    assert "not saved" in spiel.gold.note


def test_the_key_is_only_ours_in_the_game_and_outside_the_mine(spiel) -> None:
    spiel.gold.watch(spiel.kontext)
    assert _an(spiel)
    spiel.vorn = False
    assert not _an(spiel)
    spiel.vorn = True
    assert _an(spiel)
    spiel.gebiet = "Delve_Main"
    assert not _an(spiel) and not extras.key_wanted()   # dann nimmt sie der Ring
    spiel.gebiet = "Hideout"
    assert extras.key_wanted() and _an(spiel)           # hier gibt er sie her


def test_the_others_come_first(spiel, monkeypatch) -> None:
    spiel.gold.watch(spiel.kontext)
    assert _an(spiel)
    monkeypatch.setattr(extras, "_reserved", True)      # die Taste für Karten
    assert not _an(spiel)
    monkeypatch.setattr(extras, "_reserved", False)
    assert _an(spiel)
    will = [True]
    spiel.module.append(extras.Extra("k", "", "", "", None, None, wants_key=lambda: will[0]))
    assert not _an(spiel)
    will[0] = False
    assert _an(spiel)


def test_another_program_with_that_key_is_named_only_after_a_while(spiel) -> None:
    spiel.gold.watch(spiel.kontext)
    _Hotkey.fremd = True
    for _ in range(live._GEDULD - 1):
        spiel.gold.check()
    assert spiel.gold.note == ""
    spiel.gold.check()
    assert "already used by another program" in spiel.gold.note


def test_a_new_key_counts_at_once_and_none_switches_it_off(spiel) -> None:
    spiel.gold.watch(spiel.kontext)
    assert _an(spiel)
    spiel.gold.set_key("key:0:117:F6")
    assert _an(spiel) and list(_Hotkey.vergeben) == ["key:0:117:F6"]
    spiel.gold.set_key("")
    assert not _an(spiel) and not _Hotkey.vergeben and live.key() == ""


def test_kingsmarch_passes_a_picture_of_the_inventory_on(spiel, monkeypatch) -> None:
    spiel.gold.watch(spiel.kontext)
    from pvx_kingsmarch.recruit_panel import RecruitPanel
    panel = RecruitPanel(lambda: "Covens", lambda: "", grab=lambda: spiel.bild)
    panel.read_now()
    assert gl.load("A")["Covens"][0].gold == 859339 and panel.status.text() == ""
    spiel.bild = _bild("")
    panel.read_now()
    assert "No list of workers found" in panel.status.text()
    assert len(gl.load("A")["Covens"]) == 1


# --- Fenster --------------------------------------------------------------- #

@pytest.fixture
def fenster(qapp, monkeypatch):
    monkeypatch.setattr(api, "load_seasons", lambda: SEASONS)
    stand = SimpleNamespace(liga="Covens")
    stand.listener = live.GoldListener()
    stand.auf = lambda: window.GoldWindow(stand.listener, lambda: "A", lambda: stand.liga)
    yield stand


def _eintraege(w) -> list[str]:
    return [w.league_combo.itemText(i) for i in range(w.league_combo.count())]


def test_the_league_being_played_is_shown_first(fenster) -> None:
    gl.add("A", "Allflame", _r(1, 40_000, 8))
    gl.add("A", "Covens", _r(1, 859_339, 12))
    w = fenster.auf()
    assert _eintraege(w) == ["Covens (playing now)", "Allflame"]
    assert [k.value for k in w.tiles.tiles] == ["859,339"]
    assert w.season_label.text() == "13 Nov – 5 Mar (end is a guess)"
    w.league_combo.setCurrentIndex(1)
    assert [k.value for k in w.tiles.tiles] == ["40,000"]
    assert w.season_label.text() == "24 Jul – 13 Nov"
    gl.add("A", "Covens", _r(2, 900_000, 12))
    w.refresh()                             # eine Ablesung wirft die Auswahl nicht um
    assert w.league_combo.currentIndex() == 1 and [k.value for k in w.tiles.tiles] == ["40,000"]
    gl.add("A", "HC Covens", _r(3, 70, 12))
    w.refresh()                             # auch nicht, wenn eine Liga dazukommt
    assert _eintraege(w) == ["Covens (playing now)", "HC Covens", "Allflame"]
    assert [k.value for k in w.tiles.tiles] == ["40,000"]


def test_the_window_follows_into_another_league(fenster) -> None:
    gl.add("A", "Covens", _r(1, 859_339, 12))
    w = fenster.auf()
    fenster.liga = "Standard"
    w.refresh()
    assert _eintraege(w) == ["Standard, Coven (playing now)", "Covens"]
    assert w.tiles.tiles == [] and "Every press adds a point" in w.graph._empty


def test_without_a_key_the_window_says_so(fenster) -> None:
    w = fenster.auf()
    w.key_combo.setCurrentIndex(0)
    assert live.key() == "" and "Choose a key" in w.graph._empty


def test_without_known_seasons_the_first_reading_starts_the_axis(fenster, monkeypatch) -> None:
    monkeypatch.setattr(api, "load_seasons", list)
    heute = datetime.now().replace(microsecond=0)
    gl.add("A", "Covens", gl.Reading(heute - timedelta(days=5), 100))
    gl.add("A", "Covens", gl.Reading(heute, 300))
    w = fenster.auf()
    assert _eintraege(w) == ["Covens (playing now)"]
    assert [r.gold for r in w.graph._readings] == [100, 300]


def test_a_reading_reaches_the_open_window(hauptfenster, monkeypatch) -> None:
    monkeypatch.setattr(api, "game_is_foreground", lambda: False)
    win = hauptfenster(gold.EXTRA)
    win._extra_actions["gold"].trigger()
    w = gold.current_window()
    monkeypatch.setattr(api, "grab_game_window", lambda: _bild("12.045"))
    gold.LISTENER.pressed()
    assert w.tiles.tiles[0].value == "12,045" and w.note.text().endswith("12,045 gold read")
    gold.close()
    assert gold.current_window() is None and not gold.LISTENER._timer.isActive()


def test_kingsmarch_needs_the_interface_that_passes_pictures_on() -> None:
    from pathlib import Path
    angaben = json.loads(Path(kingsmarch.__file__).with_name("extra.json").read_text(encoding="utf-8"))
    assert angaben["api"] == "1.1"
