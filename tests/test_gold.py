"""Gold (ARCHITEKTUR §4.103): lesen, aufheben, Zeitachse, Taste, Fenster.

Peters Bildschirmfotos liegen nicht im Repo. ``_bild`` zeichnet den Kasten aus
denselben Mustern, mit denen verglichen wird: Geprüft wird der Weg vom Bild zur
Zahl; ob die Muster dem Spiel gleichen, ist an den echten Bildern gemessen.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest
from PySide6.QtCore import QPoint
from PySide6.QtGui import QColor, QImage

import pvx_gold as gold
from poe_view.extras import api
from poe_view.services.digit_patterns import PATTERNS
from poe_view.services.season_log import Season
from pvx_gold import gold_log as gl
from pvx_gold import game_keys, graph, live, window
from pvx_gold.reading import FIELD, TOWN, TOWN_BUTTONS, read_gold, read_town

SEASONS = [Season("Allflame", datetime(2026, 7, 24, 22)), Season("Coven", datetime(2026, 11, 13, 20))]
JETZT = datetime(2026, 12, 30, 2, 30)
SCHRIFT, GRUND = "#e0c264", "#080808"


@pytest.fixture(autouse=True)
def ini(tmp_path, monkeypatch) -> Path:
    """Die Einstellungen des Spiels, erfunden: Inventar auf Maus 5."""
    datei = tmp_path / "production_Config.ini"
    datei.write_text("[ACTION_KEYS]\nopen_options=79\nopen_inventory_panel=6\n"
                     "open_cosmetics_inventory=75\ngeneric_league_key=86\n", encoding="utf-8-sig")
    monkeypatch.setattr(game_keys, "config_path", lambda: datei)
    return datei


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
        if zeichen in ".,":             # welches, hängt an der Sprache von Windows
            for y in range(1 if zeichen == "." else 4):
                for x in (x1 - 1, x1):
                    bild.setPixelColor(x, oben + 20 + y, farbe)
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
                                        ("859,339", 859339),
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
    assert read_gold(QImage()) is None and read_town(QImage()) is None


def _karte(text: str, papier: str = "#a8a69c", muenzen: bool = True, daneben: int = 0,
           breite: int = 2560) -> QImage:
    """Die Kingsmarch-Karte: dunkle Ziffern und Münzen, zusammen mittig."""
    bild = QImage(breite, 1440, QImage.Format.Format_RGB32)
    bild.fill(QColor(papier))
    zeichen = [("", 2, ()) if z in ".," else (z, *min(PATTERNS[z], key=lambda m: abs(len(m[1]) - 11)))
               for z in text]
    ganze = sum(b + 2 for _z, b, _m in zeichen) + 6 + 22
    x = links = TOWN.x() + 120 - ganze // 2 + daneben
    for z, breit, zeilen in zeichen:
        if not z:
            for dx in (0, 1):
                bild.setPixelColor(x + dx, TOWN.y() + 19, QColor("#101010"))
        for y, bits in enumerate(zeilen):
            for dx in range(breit):
                if bits >> (breit - 1 - dx) & 1:
                    bild.setPixelColor(x + dx, TOWN.y() + 9 + y, QColor("#101010"))
        x += breit + 2
    if muenzen:
        for mx in range(links + ganze - 21, links + ganze + 1):
            for my in range(TOWN.y() + 8, TOWN.y() + 18):
                bild.setPixelColor(mx, my, QColor("#a07820"))
    return bild


@pytest.mark.parametrize("text, wert", [("1", 1), ("0", 0), ("99.999", 99999), ("100.000", 100000),
                                        ("1,234,567", 1234567)])
def test_the_gold_in_kingsmarch_is_read(qapp, text, wert) -> None:
    assert read_town(_karte(text)) == wert == read_town(_karte(text, breite=3440))
    assert read_gold(_karte(text)) is None


@pytest.mark.parametrize("text, wie", [
    ("", {}), ("99.999", {"muenzen": False}),
    ("99.999", {"papier": "#7e7e7e"}),              # nicht das Papier
    ("99.999", {"papier": "#e8e8e8"}),
    ("99.999", {"daneben": -9}),                    # nicht mittig: vorn fehlt eine Ziffer
    ("99999", {}),                                  # Trennzeichen fehlt
])
def test_anything_else_is_not_the_treasury(qapp, text, wie) -> None:
    assert read_town(_karte(text, **wie)) is None


def test_the_inventory_is_not_the_treasury(qapp) -> None:
    assert read_town(_bild("859.339")) is None


# --- Aufheben -------------------------------------------------------------- #

def _r(tag: int, wert: int, monat: int = 12, stunde: int = 20) -> gl.Reading:
    return gl.Reading(datetime(2026, monat, tag, stunde), wert)


def test_readings_are_kept_per_account_and_league() -> None:
    assert gl.add("A#1", "Covens", _r(2, 200)) and gl.add("A#1", "Covens", _r(1, 100))
    assert gl.add("A#1", "Standard", _r(3, 5)) and gl.add("B#2", "Covens", _r(3, 7))
    assert gl.load("A#1") == {"Covens": [_r(1, 100), _r(2, 200)], "Standard": [_r(3, 5)]}
    assert gl.load("B#2") == {"Covens": [_r(3, 7)]} and gl.load("C#3") == {}


def _verlauf(*ablesungen: tuple[float, int]) -> list[tuple[float, int]]:
    """Minuten und Stand hinein, was davon in der Datei steht, heraus."""
    beginn = datetime(2026, 12, 2, 20)
    for minuten, wert in ablesungen:
        assert gl.add("A", "Covens", gl.Reading(beginn + timedelta(minutes=minuten), wert))
    return [((r.at - beginn) / timedelta(minutes=1), r.gold) for r in gl.load("A")["Covens"]]


def test_a_flat_stretch_keeps_only_its_two_ends() -> None:
    assert _verlauf((0, 200), (60, 200), (120, 200), (500, 200)) == [(0, 200), (500, 200)]


def test_after_a_flat_stretch_the_change_starts_where_it_happened() -> None:
    assert _verlauf((0, 200), (60, 200), (120, 200), (130, 900)) == [(0, 200), (120, 200), (130, 900)]


def test_a_flat_stretch_also_keeps_where_it_began() -> None:
    assert _verlauf((0, 100), (60, 200), (120, 200)) == [(0, 100), (60, 200), (120, 200)]


def test_a_burst_is_thinned_out_but_the_newest_always_stands() -> None:
    alle = [(minute * 0.5, 100 + minute) for minute in range(121)]          # eine Stunde
    steht = _verlauf(*alle)
    assert steht[0] == alle[0] and steht[-1] == alle[-1] and len(steht) <= 26
    assert _verlauf((70, 900), (80, 950))[-2:] == [(70, 900), (80, 950)]    # seltener bleibt alles


@pytest.mark.parametrize("inhalt", ["{kaputt", "[]", '{"Covens": 5}'])
def test_a_file_we_do_not_understand_is_left_alone(inhalt) -> None:
    gl.path("A").parent.mkdir(parents=True, exist_ok=True)
    gl.path("A").write_text(inhalt, encoding="utf-8")
    assert not gl.add("A", "Covens", _r(2, 200)) and gl.load("A") == {}
    assert gl.path("A").read_text(encoding="utf-8") == inhalt


def test_a_line_we_do_not_understand_stays_in_the_file() -> None:
    gl.add("A", "Covens", _r(1, 100))
    gl.add("A", "Covens", _r(1, 100, stunde=21))
    roh = json.loads(gl.path("A").read_text(encoding="utf-8"))
    roh["Covens"].append({"at": "gestern"})
    gl.path("A").write_text(json.dumps(roh), encoding="utf-8")
    gl.add("A", "Covens", _r(2, 100))               # rückte sonst an die Stelle der letzten
    assert [r.gold for r in gl.load("A")["Covens"]] == [100, 100, 100]
    assert "gestern" in gl.path("A").read_text(encoding="utf-8")


def _e(stunde: int, gold: int | None = None, town: int | None = None) -> gl.Entry:
    return gl.Entry(datetime(2026, 12, 2, stunde), gold, town)


def test_every_reading_carries_the_last_state_of_the_other_place() -> None:
    for e in (_e(1, town=7), _e(2, 100), _e(3, town=5), _e(4, 90)):
        assert gl.add("A", "Covens", e)
    staende = gl.load("A")["Covens"]
    assert [(r.gold, r.town, r.total) for r in staende] == [(100, 7, 107), (100, 5, 105), (90, 5, 95)]
    assert [r.town_at.hour for r in staende] == [1, 3, 3]
    # In der Datei steht nur, was wirklich gelesen wurde.
    assert json.loads(gl.path("A").read_text(encoding="utf-8"))["Covens"][2] == {
        "at": "2026-12-02T03:00:00", "town": 5}


def test_only_the_treasury_is_no_state_yet() -> None:
    assert gl.add("A", "Covens", _e(1, town=7)) and gl.load("A") == {}


def test_moving_gold_does_not_change_the_total() -> None:
    assert gl.moved("A", "Covens", 50) is None
    gl.add("A", "Covens", _e(1, 1000))
    assert gl.moved("A", "Covens", 50) is None      # die Kasse kennt noch niemand
    gl.add("A", "Covens", _e(2, town=20))
    assert gl.moved("A", "Covens", 320) == 700 and gl.moved("A", "Covens", 0) == 1020
    assert gl.moved("A", "Covens", 9000) == 0       # inzwischen mehr verdient, nie unter 0


def test_a_fuller_treasury_was_filled_from_the_inventory() -> None:
    """Peter, 2026-12-31: Eingezahlt, aber kein Klick gesehen; bis zum nächsten Blick
    ins Inventar zählte es doppelt (1.200.051 statt 866.733)."""
    def staende(*eintraege: gl.Entry) -> list[tuple[int, int | None]]:
        return [(r.gold, r.town) for r in gl._staende(list(eintraege))]
    assert staende(_e(1, 632_167, 234_566), _e(2, town=567_884), _e(3, 298_795)) == [
        (632_167, 234_566), (298_849, 567_884), (298_795, 567_884)]
    # Dazwischen schon ins Inventar gesehen, nach dem Einzahlen oder davor.
    assert staende(_e(1, 900, 10), _e(2, 800), _e(3, town=110))[-1] == (800, 110)
    assert staende(_e(1, 900, 10), _e(2, 900), _e(3, town=110))[-1] == (800, 110)
    assert staende(_e(1, 900, 10), _e(2, 950), _e(3, town=110))[-1] == (850, 110)
    # Leerer sind die Löhne, und unter 0 geht es nie.
    assert staende(_e(1, 900, 10), _e(2, town=4))[-1] == (900, 4)
    assert staende(_e(1, 50, 10), _e(2, town=110))[-1] == (0, 110)
    assert staende(_e(1, town=10), _e(2, 900), _e(3, town=110))[-1] == (800, 110)


def test_thinning_never_drops_what_the_other_place_said() -> None:
    beginn = datetime(2026, 12, 2, 20)
    for sekunden, gold, town in ((0, 100, None), (10, None, 5), (20, 90, None), (30, None, 6), (40, None, 7)):
        gl.add("A", "Covens", gl.Entry(beginn + timedelta(seconds=sekunden), gold, town))
    assert [(r.gold, r.town) for r in gl.load("A")["Covens"]] == [(100, None), (100, 5), (90, 5), (90, 7)]


def test_the_first_look_into_the_treasury_is_not_earned() -> None:
    a, b, c = _r(1, 100), gl.Reading(datetime(2026, 12, 2), 130, 500), gl.Reading(datetime(2026, 12, 3), 130, 450)
    assert gl.difference(a, b) == 30 and gl.difference(b, c) == -50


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


def test_the_change_only_compares_what_knows_the_treasury() -> None:
    wann = datetime(2026, 12, 20, 21)
    mit = [gl.Reading(wann, 300, 550, wann), gl.Reading(wann + timedelta(hours=1), 290, 550, wann)]
    assert gl.change([_r(1, 860), *mit], timedelta(days=7)) == (-10, timedelta(hours=1))
    assert gl.change([_r(1, 860), mit[0]], timedelta(0)) is None


def test_the_tiles_say_what_changed() -> None:
    assert window.tiles([]) == [] and len(window.tiles([_r(1, 100)])) == 1
    kacheln = window.tiles([_r(1, 100), _r(10, 5000), _r(19, 900), _r(20, 700)])
    assert [k.value for k in kacheln] == ["700", "-200", "-4,300", "5,000"]
    assert [k.caption for k in kacheln] == [
        "gold on 20 Dec, 20:00", "since the last reading, 24 h before", "in 10 days",
        "your highest, 10 Dec"]
    # Dieselbe Zeit zweimal wäre dieselbe Kachel zweimal.
    assert len(window.tiles([_r(1, 100), _r(20, 700)])) == 2


def test_the_tiles_count_kingsmarch_in() -> None:
    wann = datetime(2026, 12, 19, 23, 56)
    kacheln = window.tiles([gl.Reading(wann, 5000, 100, wann), gl.Reading(datetime(2026, 12, 20, 20), 4000, 100, wann)])
    assert [k.value for k in kacheln] == ["4,100", "100", "-1,000", "5,100"]
    assert kacheln[1].caption == "of it in Kingsmarch, read 19 Dec, 23:56"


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


def test_the_part_in_kingsmarch_is_painted_and_named(bild_graph) -> None:
    def stadt_pixel() -> int:
        b, farben = bild_graph.grab().toImage(), {QColor(f).rgb() for f in graph.TOWN.values()}
        return sum(b.pixel(x, y) in farben for x in range(b.width()) for y in range(20))
    assert stadt_pixel() == 0                       # ohne Kingsmarch auch keine Legende
    wann = datetime(2026, 12, 1, 20)
    bild_graph.show_readings([_r(20, 4000, 11), gl.Reading(wann, 400_000, 200_000, wann),
                              gl.Reading(datetime(2026, 12, 20, 20), 500_000, 200_000, wann)],
                             bild_graph._span, JETZT, "Covens", "leer")
    assert stadt_pixel() > 50
    assert bild_graph._skala()[-1] > 700_000        # die Linie ist alles zusammen
    b, p = bild_graph.grab().toImage(), bild_graph.points()[1]
    unten = bild_graph.plot().bottom()
    hoehe = unten - p.y()
    oben, darunter = (b.pixelColor(round(p.x()) + 20, round(unten - hoehe * h)) for h in (0.85, 0.35))
    assert oben.blue() - oben.red() > darunter.blue() - darunter.red() + 20
    assert bild_graph.tooltip(2) == ("700,000 gold\n20 Dec, 20:00\n500,000 in your inventory\n"
                                     "200,000 in Kingsmarch, read 1 Dec, 20:00\n+100,000 in 19 days")
    assert "in Kingsmarch\n" in bild_graph.tooltip(1)       # eben gelesen, keine zweite Uhrzeit


# --- Die Inventartaste ------------------------------------------------------- #

@pytest.fixture
def uhr(monkeypatch):
    stand = SimpleNamespace(jetzt=100.0)
    monkeypatch.setattr(game_keys.time, "monotonic", lambda: stand.jetzt)
    return stand


def test_the_key_comes_from_the_settings_of_the_game(ini, uhr) -> None:
    taste = game_keys.GameKey(game_keys.INVENTORY_LINE)
    assert taste.code() == 6 and game_keys.name(6) == "Mouse 5"
    ini.write_text("[ACTION_KEYS]\nopen_inventory_panel=73 2\n", encoding="utf-8")
    assert taste.code() == 6                        # nicht bei jeder Frage nachsehen
    uhr.jetzt += 6
    assert taste.code() == 73 and game_keys.name(73) == "I"
    ini.unlink()                                    # das Spiel schreibt gerade
    uhr.jetzt += 6
    assert taste.code() == 73


@pytest.mark.parametrize("inhalt", ["", "open_inventory_panel=0", "open_inventory_panel=9999",
                                    "xopen_inventory_panel=6"])
def test_without_a_usable_key_there_is_none(ini, inhalt) -> None:
    ini.write_text(inhalt, encoding="utf-8")
    assert game_keys.GameKey(game_keys.INVENTORY_LINE).code() == 0


def test_an_unknown_key_has_no_wrong_name() -> None:
    assert [game_keys.name(c) for c in (112, 97, 48, 186, 200)] == ["F1", "Num 1", "0", "its key",
                                                                    "its key"]


@pytest.fixture
def tasten(monkeypatch):
    """Wie Windows: ``unten`` hält Tasten, ``getippt`` merkt sich Drucke bis zur
    nächsten Frage."""
    stand = SimpleNamespace(unten=set(), getippt=set())

    def zustand(code: int) -> tuple[bool, bool]:
        getippt = code in stand.getippt
        stand.getippt.discard(code)
        return code in stand.unten, getippt
    monkeypatch.setattr(game_keys, "key_state", zustand)

    def tippe(code: int) -> None:
        stand.unten.add(code)
        stand.getippt.add(code)
    stand.tippe, stand.los = tippe, lambda: stand.unten.clear()
    return stand


def test_a_held_key_is_one_press_and_a_short_tap_is_not_lost(tasten) -> None:
    druck = game_keys.Press()
    assert not druck.happened(6)
    tasten.tippe(6)
    assert [druck.happened(6) for _ in range(3)] == [True, False, False]
    tasten.los()
    assert not druck.happened(6)
    tasten.getippt.add(6)                           # zwischen zwei Fragen hinunter und hinauf
    assert [druck.happened(6) for _ in range(2)] == [True, False]


def test_what_was_pressed_outside_the_game_does_not_count(tasten) -> None:
    druck = game_keys.Press()
    druck.happened(6)
    druck.forget()
    tasten.getippt.add(6)                           # Maus 5 im Browser
    assert not druck.happened(6) and not druck.happened(6)
    tasten.tippe(6)
    assert druck.happened(6)


def test_a_key_with_ctrl_needs_ctrl(tasten) -> None:
    druck = game_keys.Press()
    druck.happened(71, 2)
    tasten.tippe(71)
    assert not druck.happened(71, 2)
    tasten.los()
    druck.happened(71, 2)
    tasten.unten.add(0x11)
    tasten.tippe(71)
    assert druck.happened(71, 2)


# --- Im Hintergrund ---------------------------------------------------------- #

@pytest.fixture
def spiel(qapp, monkeypatch, tasten):
    """Das Spiel ist vorn; ``druecke(code)`` drückt und lässt los, gelesen wird
    ``.bild``, und ``.bilder`` zählt die Aufnahmen."""
    stand = SimpleNamespace(liga="Covens", konto="A", bild=_bild("859.339"), vorn=True, bilder=0,
                            gemeldet=[], darueber=False, maus=None)

    def aufnehmen():
        stand.bilder += 1
        return stand.bild
    monkeypatch.setattr(api, "game_is_foreground", lambda: stand.vorn)
    monkeypatch.setattr(game_keys, "game_under_cursor", lambda: stand.darueber)
    monkeypatch.setattr(api, "grab_game_window", aufnehmen)
    monkeypatch.setattr(api, "cursor_in_game", lambda: stand.maus)
    stand.gold = live.GoldListener(lambda: stand.gemeldet.append(1))
    stand.kontext = SimpleNamespace(account_name=lambda: stand.konto,
                                    current_league=lambda: stand.liga)

    def druecke(code: int = 6) -> None:
        stand.gold.check()
        tasten.tippe(code)
        stand.gold.check()
        tasten.los()
        stand.gold.check()
        if stand.gold._gleich.isActive():           # die halbe Sekunde ist um
            stand.gold._gleich.stop()
            stand.gold.read_inventory()
        if stand.gold._karte.isActive():
            stand.gold._karte.stop()
            stand.gold.read_map()
    stand.druecke = druecke
    stand.gold.started(stand.kontext)
    yield stand
    stand.gold.stop()


def _gelesen() -> list[int]:
    return [r.gold for r in gl.load("A").get("Covens", [])]


def test_opening_the_inventory_is_one_picture_and_one_reading(spiel) -> None:
    assert spiel.gold._takt.isActive()
    spiel.druecke()
    assert spiel.bilder == 1 and _gelesen() == [859339]
    assert spiel.gold.note.endswith("859,339 gold read") and spiel.gemeldet
    spiel.druecke(73)                               # eine andere Taste
    assert spiel.bilder == 1


def test_the_picture_waits_until_the_inventory_stands(spiel, tasten) -> None:
    spiel.gold.check()
    tasten.tippe(6)
    spiel.gold.check()
    assert spiel.bilder == 0 and spiel.gold._gleich.isActive()
    assert spiel.gold._gleich.interval() >= 300 and spiel.gold._gleich.isSingleShot()


def test_closing_it_says_nothing(spiel) -> None:
    spiel.druecke()
    spiel.bild = _bild("")
    spiel.druecke()
    assert spiel.bilder == 2 and _gelesen() == [859339]
    assert spiel.gold.note.endswith("859,339 gold read")


def test_if_it_never_works_the_window_says_so(spiel) -> None:
    spiel.bild = None
    spiel.druecke()
    assert "no gold seen" in spiel.gold.note and _gelesen() == []


_ADD, _REMOVE = QPoint(135, 352), QPoint(307, 352)


def _staende() -> list[tuple[int, int | None]]:
    return [(r.gold, r.town) for r in gl.load("A").get("Covens", [])]


def test_opening_the_kingsmarch_map_reads_the_treasury(spiel) -> None:
    spiel.druecke()
    spiel.bild = _karte("99.999")
    spiel.druecke(86)
    assert spiel.bilder == 2 and _staende() == [(859339, None), (859339, 99999)]
    assert spiel.gold.note.endswith("99,999 gold in Kingsmarch read")
    spiel.bild = _bild("")
    spiel.druecke(86)                               # wieder zu
    assert spiel.bilder == 3 and len(_staende()) == 2
    assert spiel.gold.note.endswith("99,999 gold in Kingsmarch read")


def test_add_and_remove_only_move_the_gold(spiel) -> None:
    spiel.druecke()
    spiel.bild = _karte("1")
    spiel.druecke(86)
    spiel.bild, spiel.maus = _karte("100.000"), _ADD
    spiel.druecke(1)
    assert _staende()[-1] == (759340, 100000) and spiel.bilder == 3
    spiel.bild = _karte("99.999")
    spiel.druecke(86)                               # weniger ohne Klick sind die Löhne
    assert _staende()[-1] == (759340, 99999)
    spiel.bild, spiel.maus = _karte("0"), _REMOVE
    spiel.druecke(1)
    assert _staende()[-1] == (859339, 0) and spiel.bilder == 5


def test_other_clicks_take_no_picture(spiel) -> None:
    spiel.druecke()
    spiel.maus = _ADD
    spiel.druecke(1)                                # die Karte ist nicht offen
    assert spiel.bilder == 1
    spiel.bild = _karte("1")
    spiel.druecke(86)
    for spiel.maus in (QPoint(1300, 352), None):
        spiel.druecke(1)
    assert spiel.bilder == 2
    spiel.bild, spiel.maus = _bild(""), _ADD        # inzwischen mit ESC geschlossen
    spiel.druecke(1)
    spiel.druecke(1)
    assert spiel.bilder == 3                        # einmal nachgesehen, dann nicht mehr
    spiel.bild = _karte("1")
    spiel.druecke(86)
    spiel.gold.zone_changed(spiel.kontext, None)
    spiel.druecke(1)
    assert spiel.bilder == 4


def test_the_buttons_are_found_in_every_window_size(spiel) -> None:
    spiel.gold._offen, spiel.maus = 1.5, QPoint(202, 528)
    assert spiel.gold._auf_knopf() and TOWN_BUTTONS.contains(_ADD) and TOWN_BUTTONS.contains(_REMOVE)
    spiel.gold._offen = 1.0
    assert not spiel.gold._auf_knopf()


def test_the_map_gets_its_time_to_open_and_stops_with_the_rest(spiel, tasten) -> None:
    spiel.gold.check()
    tasten.tippe(86)
    spiel.gold.check()
    assert spiel.bilder == 0 and spiel.gold._karte.isActive() and spiel.gold._karte.interval() >= 500
    assert not spiel.gold._gleich.isActive()
    spiel.gold.stop()
    assert not spiel.gold._karte.isActive()


def test_only_the_game_in_front_counts(spiel, tasten) -> None:
    spiel.vorn = False
    spiel.druecke()
    assert spiel.bilder == 0
    spiel.vorn = True
    spiel.gold.check()
    tasten.tippe(6)
    spiel.gold.check()
    spiel.vorn = False                              # gleich danach weggewechselt
    spiel.gold.read_inventory()
    assert spiel.bilder == 0


def test_a_mouse_button_counts_as_soon_as_the_mouse_is_over_the_game(spiel, ini) -> None:
    """Das Spiel öffnet das Inventar dann auch, ohne aktiv zu sein."""
    spiel.vorn, spiel.darueber = False, True
    spiel.druecke()
    assert _gelesen() == [859339]
    ini.write_text("open_inventory_panel=73", encoding="utf-8")
    spiel.gold.inventory = game_keys.GameKey(game_keys.INVENTORY_LINE)
    spiel.druecke(73)                               # die Tastatur gehört dem aktiven Fenster
    assert spiel.bilder == 1


def test_the_extra_key_needs_the_game_too(spiel) -> None:
    api.settings().setValue(live.KEY, "key:0:117:F6")
    spiel.gold.settings_changed()
    spiel.vorn, spiel.darueber = False, True
    spiel.druecke(117)
    assert spiel.bilder == 0


def test_the_same_button_in_the_browser_is_not_read_later(spiel, tasten) -> None:
    spiel.gold.check()
    spiel.vorn = False
    spiel.gold.check()
    tasten.getippt.add(6)
    spiel.gold.check()
    spiel.vorn = True
    spiel.gold.check()
    assert not spiel.gold._gleich.isActive()


def test_switched_off_nothing_is_read(spiel) -> None:
    api.settings().setValue(live.INVENTORY.key, "false")
    spiel.gold.settings_changed()
    spiel.druecke()
    spiel.druecke(86)
    assert spiel.bilder == 0
    api.settings().setValue(live.INVENTORY.key, "true")
    spiel.gold.stop()
    assert not spiel.gold._takt.isActive()
    spiel.gold.switched(spiel.kontext)              # das Modul wieder eingeschaltet
    spiel.druecke()
    assert spiel.bilder == 1


def test_the_extra_key_reads_at_once_and_says_when_there_is_nothing(spiel) -> None:
    api.settings().setValue(live.KEY, "key:0:117:F6")
    spiel.gold.settings_changed()
    spiel.druecke(117)
    assert _gelesen() == [859339]
    spiel.bild = _bild("")
    spiel.druecke(117)
    assert spiel.bilder == 2 and "no gold found" in spiel.gold.note


@pytest.mark.parametrize("fehlt", ["liga", "konto"])
def test_without_account_or_league_nothing_is_saved(spiel, fehlt) -> None:
    setattr(spiel, fehlt, "")
    spiel.druecke()
    assert "not saved" in spiel.gold.note
    assert not list(gl.path("A").parent.glob("gold-*"))


def test_a_reading_that_could_not_be_saved_says_so(spiel, monkeypatch) -> None:
    monkeypatch.setattr(gl, "add", lambda *a: False)
    spiel.druecke()
    assert "see the log file" in spiel.gold.note


def test_the_game_keeps_its_key_and_the_other_modules_theirs() -> None:
    quelle = "".join(p.read_text(encoding="utf-8") for p in Path(gold.__file__).parent.glob("*.py"))
    assert "GlobalHotkey" not in quelle and "wants_key" not in quelle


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
    assert w.tiles.tiles == [] and "in the game with Mouse 5" in w.graph._empty


def test_the_empty_graph_says_how_to_begin(fenster, ini) -> None:
    w = fenster.auf()
    w.inventory_box.setChecked(False)
    assert not api.switch_on(live.INVENTORY) and not fenster.listener._an
    assert "switched off" in w.graph._empty
    w.key_combo.setCurrentIndex(1)
    assert live.extra_key() == "^" and "press ^" in w.graph._empty and fenster.listener._taste
    w.key_combo.setCurrentIndex(0)
    ini.unlink()
    fenster.listener = live.GoldListener()
    w = fenster.auf()
    assert not w.inventory_box.isChecked()          # gemerkt
    w.inventory_box.setChecked(True)
    assert "did not find your inventory key" in w.graph._empty


def test_without_known_seasons_the_first_reading_starts_the_axis(fenster, monkeypatch) -> None:
    monkeypatch.setattr(api, "load_seasons", list)
    heute = datetime.now().replace(microsecond=0)
    gl.add("A", "Covens", gl.Reading(heute - timedelta(days=5), 100))
    gl.add("A", "Covens", gl.Reading(heute, 300))
    w = fenster.auf()
    assert _eintraege(w) == ["Covens (playing now)"]
    assert [r.gold for r in w.graph._readings] == [100, 300]


def test_it_runs_with_the_program_and_reaches_an_open_window(hauptfenster, monkeypatch) -> None:
    monkeypatch.setattr(api, "game_is_foreground", lambda: False)
    win = hauptfenster(gold.EXTRA)
    win.ask_about_new_extras()                      # main.py ruft es nach dem Start
    assert gold.current_window() is None and gold.LISTENER._takt.isActive()
    monkeypatch.setattr(win, "_active_league", lambda: "Covens")
    monkeypatch.setattr(gold.LISTENER, "_kontext", win._extra_context())
    win._extra_actions["gold"].trigger()
    w = gold.current_window()
    monkeypatch.setattr(api, "grab_game_window", lambda: _bild("12.045"))
    gold.LISTENER.read_now()
    assert w.tiles.tiles[0].value == "12,045" and w.note.text().endswith("12,045 gold read")
    gold.close()
    assert gold.current_window() is None and not gold.LISTENER._takt.isActive()
