"""Gold (ARCHITEKTUR §4.103): lesen, aufheben, Zeitachse, Taste, Fenster.

Peters Bildschirmfotos liegen nicht im Repo. ``_bild`` zeichnet den Kasten aus
denselben Mustern, mit denen verglichen wird: Geprüft wird der Weg vom Bild zur
Zahl; ob die Muster dem Spiel gleichen, ist an den echten Bildern gemessen.
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QColor, QImage, QMouseEvent, QPainter, QWheelEvent
from PySide6.QtTest import QTest

import pvx_gold as gold
from poe_view.extras import api
from poe_view.services.digit_patterns import PATTERNS
from poe_view.services.season_log import Season
from pvx_gold import gold_log as gl
from pvx_gold import game_keys, graph, live, reading, window
from pvx_gold.reading import FIELD, TOWN, TOWN_CONFIRM, TOWN_REMOVE, TITLE, WAGE, LEFT, read_gold, read_left, read_town, read_wage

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
    assert {lesen(QImage()) for lesen in (read_gold, read_town, read_wage, read_left)} == {None}


# Was neben den Ziffern vorkommt, Zeile für Zeile, höchstens so breit wie angegeben.
_ZEICHEN = {".": (2, [0] * 10 + [3]), ",": (2, [0] * 10 + [3]),
            ":": (2, [0] * 3 + [3, 3] + [0] * 4 + [3, 3]),
            "/": (6, [1 << n // 3 for n in range(18)]), "-": (5, [0] * 6 + [31]),
            "h": (7, [96] * 6 + [126] * 2 + [99] * 6)}


def _zeile(bild: QImage, text: str, wo, muenzen: bool = True, daneben: int = 0, eng: str = "") -> None:
    """Dunkle Zeichen, dahinter vielleicht Münzen, zusammen mittig. Nach denen in
    ``eng`` kommt keine Lücke: Sie berühren das nächste."""
    zeichen = [_ZEICHEN.get(z) or min(PATTERNS[z], key=lambda m: abs(len(m[1]) - 11)) for z in text]
    abstand = [0 if z in eng else 2 for z in text]
    ganze = sum(b for b, _m in zeichen) + sum(abstand) + (28 if muenzen else 0)
    x = links = wo.x() + 120 - ganze // 2 + daneben
    for (breit, zeilen), luecke in zip(zeichen, abstand):
        for y, bits in enumerate(zeilen):
            for dx in range(breit):
                if bits >> (breit - 1 - dx) & 1:
                    bild.setPixelColor(x + dx, wo.y() + 9 + y, QColor("#101010"))
        x += breit + luecke
    if muenzen:
        for mx in range(links + ganze - 21, links + ganze + 1):
            for my in range(wo.y() + 8, wo.y() + 18):
                bild.setPixelColor(mx, my, QColor("#a07820"))


def _karte(text: str, papier: str = "#a8a69c", muenzen: bool = True, daneben: int = 0,
           breite: int = 2560, lohn: str = "", rest: str = "", titel: int = 215, wort: float = .11,
           eng: str = "", rest_daneben: int = 0) -> QImage:
    """Die Kingsmarch-Karte: Kasse, Lohn und Restzeit. Deren Überschrift ist ``titel`` breit,
    bei ``wort`` davon endet ihr erstes Wort."""
    bild = QImage(breite, 1440, QImage.Format.Format_RGB32)
    bild.fill(QColor(papier))
    _zeile(bild, text, TOWN, muenzen, daneben, eng)
    if lohn:
        _zeile(bild, lohn, WAGE, eng=eng)
    if rest:
        _zeile(bild, rest, LEFT, False, rest_daneben)
        for x in range(titel + 1):
            if not 0 < x - wort * titel < 10:
                for y in range(12, 16):
                    bild.setPixelColor(TITLE.x() + 120 - titel // 2 + x, TITLE.y() + y, QColor("#101010"))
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


@pytest.mark.parametrize("lohn, wert", [("5.610/h", 5610), ("102/h", 102), ("0/h", 0), ("12,345/h", 12345),
                                        ("5610/h", None), ("5.610", None), ("1020h", None), ("", None)])
def test_the_wages_are_read(qapp, lohn, wert) -> None:
    assert read_wage(_karte("99.999", lohn=lohn)) == wert


@pytest.mark.parametrize("rest, wert", [
    ("13:34:19", 13 * 3600 + 34 * 60 + 19), ("0:05:00", 300), ("123:00:59", 123 * 3600 + 59),
    ("-", None), ("34:19", None), ("13:61:19", None), ("13:34:1", None), (":34:19", None), ("", None)])
def test_the_time_left_is_read(qapp, rest, wert) -> None:
    assert read_left(_karte("99.999", rest=rest)) == (wert if wert is None else (wert, False))


@pytest.mark.parametrize("titel, wort, was", [
    (190, .46, (31050, True)), (214, .11, (31050, False)),
    (178, .46, (31050, True)), (190, .10, (31050, False)),       # so breit in 600 Zeilen
    (200, .28, None), (200, 2, None), (120, .46, None), (239, .11, None)])
def test_the_heading_says_what_happens_then(qapp, titel, wort, was) -> None:
    """"Treasury empty in:" oder "All work complete in:"."""
    assert read_left(_karte("10.007", rest="08:37:30", titel=titel, wort=wort)) == was


def _fein(zeilen: int, felder: dict, eng: str = "") -> QImage:
    """Ein Spielfenster mit ``zeilen`` Zeilen. Jedes Feld entsteht viermal so groß und
    wird dann verkleinert, so verlaufen die Kanten wie im Spiel: ``felder`` sind
    Text und Höhe der Ziffern je Stelle."""
    k = zeilen / 1440
    bild = QImage(round(zeilen * 16 / 9), zeilen, QImage.Format.Format_RGB32)
    bild.fill(QColor("#303030"))
    maler = QPainter(bild)
    for wo, (text, hoch) in felder.items():
        gold_ist_es, muenzen = wo == FIELD, wo in (TOWN, WAGE)
        feld = QImage(wo.size() * 4, QImage.Format.Format_RGB32)
        feld.fill(QColor(GRUND if gold_ist_es else "#a8a69c"))
        zeichen = []
        for n, z in enumerate(text, 1):
            breit, muster = _ZEICHEN.get(z) or max(PATTERNS[z], key=lambda m: len(m[1]))
            zeichen.append((breit, muster, 4 if z in _ZEICHEN else 4 * hoch / len(muster),
                            0 if z in eng and text[n:n + 1].isdigit() else 8))
        ganze = sum(b * f + luecke for b, _m, f, luecke in zeichen) + (112 if muenzen else 0)
        x = 426 - ganze if gold_ist_es else 482 - ganze / 2
        stift, dick = QPainter(feld), 2 if gold_ist_es else 1
        for breit, muster, f, luecke in zeichen:
            for y, bits in enumerate(muster):
                for i in range(breit):
                    if bits >> (breit - 1 - i) & 1:
                        x0, y0 = round(x + i * f), round(24 + y * f)
                        # Die Muster kennen nur ganze Pixel, ihre dünnen Striche sind zu dünn.
                        stift.fillRect(x0, y0, round(x + (i + 1) * f) - x0 + dick,
                                       round(24 + (y + 1) * f) - y0 + dick,
                                       QColor(SCHRIFT if gold_ist_es else "#101010"))
            x += breit * f + luecke
        if muenzen:
            stift.fillRect(round(x + 26), 24, 86, 44, QColor("#a07820"))
        stift.end()
        klein = feld.scaled(round(wo.width() * k), round(wo.height() * k), Qt.AspectRatioMode.IgnoreAspectRatio,
                            Qt.TransformationMode.SmoothTransformation)
        maler.drawImage(round(wo.x() * k) + (bild.width() if wo.x() < 0 else 0), round(wo.y() * k), klein)
    maler.end()
    return bild


@pytest.mark.parametrize("zeilen", [1080, 1200, 1440, 1600, 2160])
def test_every_common_resolution_is_read(qapp, zeilen) -> None:
    """Peter, 2026-12-31: "wie können wir das Problem mit der Auflösung beheben?" """
    for text, wert in (("859.339", 859339), ("1.204.876", 1204876), ("540", 540)):
        bild = _fein(zeilen, {FIELD: (text, 15)})
        assert read_gold(bild) == wert and read_town(bild) is None
    karte = _fein(zeilen, {TOWN: ("346.897", 12), WAGE: ("5.612/h", 12)})
    assert (read_town(karte), read_wage(karte), read_gold(karte)) == (346897, 5612, None)


@pytest.mark.parametrize("text, wert", [("100.000", 100000), ("566.897", 566897), ("88", 88)])
def test_digits_that_touch_are_told_apart(qapp, text, wert) -> None:
    """Bei "100.000" und "56" liefen sie in 1080 Zeilen ineinander."""
    assert read_town(_fein(1080, {TOWN: (text, 12)}, eng="0568")) == wert


@pytest.mark.parametrize("lohn, eng", [("12.518/h", "/"), ("1.251/h", "/"), ("12.518/h", "8")])
def test_a_wage_never_loses_its_last_digit(qapp, lohn, eng) -> None:
    """Klebt "/h" aneinander, galt sonst die Ziffer davor als Strich: 1.251 statt 12.518."""
    assert read_wage(_karte("99.999", lohn=lohn, eng=eng)) in (None, int(lohn[:-2].replace(".", "")))


def test_a_digit_stuck_to_the_stroke_is_not_dropped(qapp) -> None:
    """"8/" ist breiter als ein Strich. Ohne diese Prüfung blieben 1.251 übrig."""
    bild = _karte("99.999")
    _zeile(bild, "12.518/h", WAGE)
    zeichen = sorted(api.blobs([[int(reading._hell(p) < 100) for p in zeile]
                              for zeile in reading._pixel(reading._feld(bild, WAGE))]), key=min)
    assert reading._lohn(zeichen)[0] == 12518
    acht, strich = zeichen[-3:-1]
    ruecken = min(x for x, _y in strich) - max(x for x, _y in acht)
    zusammen = acht + [(x - ruecken, y) for x, y in strich]
    assert reading._lohn([*zeichen[:-3], zusammen, zeichen[-1]]) is None


def test_a_number_counts_when_two_thresholds_agree(qapp) -> None:
    feld = [[200] * 20 for _ in range(20)]
    for zeile in feld[5:12]:
        zeile[5:12] = [40] * 7

    def lies(*zahlen: int | None) -> int | None:
        rest = iter(zahlen)
        return reading._einig(feld, 200, (.5,) * len(zahlen), lambda _flecken: next(rest))
    assert [lies(5), lies(5, None, 7), lies(None, None), lies(5, None, 7, 7)] == [None, None, None, 7]
    feld = [[200 if h == 200 else 160 for h in zeile] for zeile in feld]        # nur ein Schatten
    assert lies(7, 7) is None



def test_a_time_that_is_not_centred_lost_a_digit(qapp) -> None:
    assert read_left(_karte("99.999", rest="3:34:19")) == (3 * 3600 + 34 * 60 + 19, False)
    assert read_left(_karte("99.999", rest="3:34:19", rest_daneben=6)) is None


def test_the_letter_of_the_wage_may_fall_apart(qapp) -> None:
    """Stamm und Bogen des "h" hängen in 1080 Zeilen nur an einem dünnen Strich."""
    h = _ZEICHEN["h"]
    _ZEICHEN["h"] = (9, [384] * 6 + [384 | 14] * 2 + [384 | 27] * 6)
    try:
        assert read_wage(_karte("99.999", lohn="5.610/h")) == 5610
    finally:
        _ZEICHEN["h"] = h


def test_the_inventory_is_not_the_treasury(qapp) -> None:
    assert read_town(_bild("859.339")) is None


# --- Aufheben -------------------------------------------------------------- #

def _r(tag: int, wert: int, monat: int = 12, stunde: int = 20) -> gl.Reading:
    return gl.Reading(datetime(2026, monat, tag, stunde), wert)


def test_readings_are_kept_per_account_and_league() -> None:
    assert gl.add("A#1", "Covens", _e(2, 200)) and gl.add("A#1", "Covens", _e(1, 100))
    assert gl.add("A#1", "Standard", _e(3, 5)) and gl.add("B#2", "Covens", _e(3, 7))
    def stand(konto):
        return {liga: [(r.at.hour, r.gold) for r in staende] for liga, staende in gl.load(konto).items()}

    assert stand("A#1") == {"Covens": [(1, 100), (2, 200)], "Standard": [(3, 5)]}
    assert stand("B#2") == {"Covens": [(3, 7)]} and stand("C#3") == {}


def _verlauf(*ablesungen: tuple[float, int]) -> list[tuple[float, int]]:
    """Minuten und Stand hinein, was davon in der Datei steht, heraus."""
    beginn = datetime(2026, 12, 2, 20)
    for minuten, wert in ablesungen:
        assert gl.add("A", "Covens", gl.Entry(beginn + timedelta(minutes=minuten), wert))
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
    assert not gl.add("A", "Covens", _e(2, 200)) and gl.load("A") == {}
    assert gl.path("A").read_text(encoding="utf-8") == inhalt


def test_a_line_we_do_not_understand_stays_in_the_file() -> None:
    gl.add("A", "Covens", _e(1, 100))
    gl.add("A", "Covens", gl.Entry(datetime(2026, 12, 1, 21), 100))
    roh = json.loads(gl.path("A").read_text(encoding="utf-8"))
    roh["Covens"].append({"at": "gestern"})
    gl.path("A").write_text(json.dumps(roh), encoding="utf-8")
    gl.add("A", "Covens", _e(2, 100))               # rückte sonst an die Stelle der letzten
    assert [r.gold for r in gl.load("A")["Covens"]] == [100, 100, 100]
    assert "gestern" in gl.path("A").read_text(encoding="utf-8")


def _e(stunde: int, gold: int | None = None, town: int | None = None) -> gl.Entry:
    return gl.Entry(datetime(2026, 12, 2, stunde), gold, town)


def test_every_reading_carries_the_last_state_of_the_other_place() -> None:
    for e in (_e(1, town=7), _e(2, 100), _e(3, town=5), _e(4, 90)):
        assert gl.add("A", "Covens", e)
    staende = gl.load("A")["Covens"]
    assert [(r.gold, r.town, r.total) for r in staende] == [(100, 6, 106), (100, 5, 105), (90, 5, 95)]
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
    assert gl.moved("A", "Covens", 0) == 1020
    assert gl.moved("A", "Covens", 320) is None     # voller: Das rechnet das Laden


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
    for sekunden, gold, town in ((0, 100, None), (10, None, 5), (20, 90, None), (30, None, 4), (40, None, 3)):
        gl.add("A", "Covens", gl.Entry(beginn + timedelta(seconds=sekunden), gold, town))
    assert [(r.gold, r.town) for r in gl.load("A")["Covens"]] == [(100, None), (100, 5), (90, 4), (90, 3)]


def test_thinning_keeps_the_treasury_from_before_adding() -> None:
    beginn = datetime(2026, 12, 2, 20)
    for sekunden, gold, town in ((0, 900, None), (10, None, 1), (20, None, 101), (30, None, 100), (40, None, 99)):
        gl.add("A", "Covens", gl.Entry(beginn + timedelta(seconds=sekunden), gold, town))
    assert [(r.gold, r.town) for r in gl.load("A")["Covens"]] == [(900, None), (900, 1), (800, 101), (800, 99)]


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
    abend = datetime(2026, 12, 20, 20)
    kacheln = window.tiles([gl.Reading(wann, 5000, 100, wann), gl.Reading(abend, 4000, 100, wann, abend)])
    assert [k.value for k in kacheln] == ["4,100", "4,000", "100", "-1,000", "5,100"]
    assert [k.caption for k in kacheln[:3]] == [
        "all your gold on 20 Dec, 20:00", "in your inventory, 20 Dec, 20:00", "in Kingsmarch, 19 Dec, 23:56"]


def _arbeit(town: int, wage: int | None, left: int | None, dry: bool = False) -> gl.Reading:
    return gl._staende([gl.Entry(datetime(2026, 12, 29, 20), 5000, town, wage, left, dry)])[0]


def test_the_wages_run_until_the_work_is_done() -> None:
    r, std = _arbeit(1000, 100, 3 * 3600), timedelta(hours=1)
    assert [gl.town_at(r, r.at + n * std) for n in (-1, 0, 1, 2.5, 3, 9)] == [1000, 1000, 917, 854, 850, 850]
    leer = _arbeit(10007, 5610, 31050, dry=True)    # Peters Bild: reicht 8:37:30, nicht 1:47
    stand = [gl.town_at(leer, leer.at + n * std) for n in (0, 0.01, 2, 4, 8.6, 8.625, 20)]
    assert stand[:2] == [10007, 9951] and stand[-2:] == [0, 0]
    assert stand == sorted(stand, reverse=True) and stand[2] - stand[3] > 1000 > stand[4]
    knapp = _arbeit(100, 100, 9 * 3600)             # mehr, als da ist, kostet es nicht
    assert [gl.town_at(knapp, r.at + n * std) for n in (1, 9)] == [35, 0]
    offen = _arbeit(150, 100, None)                 # Ende nicht lesbar: bis die Kasse leer ist
    assert [gl.town_at(offen, r.at + n * std) for n in (1, 9)] == [50, 0]
    assert gl.town_at(_arbeit(150, None, None), JETZT) == 150 == gl.town_at(_arbeit(150, 0, None), JETZT)


def _gefaltet(*zeilen) -> list[tuple[int, int, bool]]:
    beginn = datetime(2026, 12, 29, 20)
    for stunde, *werte in zeilen:
        gl.add("A", "Covens", gl.Entry(beginn + timedelta(hours=stunde), *werte))
    return [(r.gold, r.town, r.guess) for r in gl.load("A")["Covens"]]


def test_between_two_looks_the_treasury_runs_down_evenly() -> None:
    assert _gefaltet((0, 900, None), (0.5, None, 100), (5.5, 900, None), (10.5, None, 60)) == [
        (900, None, False), (900, 100, False), (900, 80, True), (900, 60, False)]


def test_with_known_wages_it_stops_when_the_work_is_done() -> None:
    # 10/h, immer weniger, zwei Stunden lang: 10 Gold. Beim nächsten Blick fehlen 16.
    zeilen = [(0, 900, 100, 10, 7200), (1, 800, None), (5, 700, None)]
    assert _gefaltet(*zeilen)[1:] == [(800, 92, True), (700, 90, True)]
    assert _gefaltet((6, None, 84, 0, None))[1:] == [(800, 87, True), (700, 84, True), (700, 84, False)]


def test_what_was_taken_out_or_put_in_is_no_wage() -> None:
    assert _gefaltet((0, 900, 100), (1, 900, None), (2, 950, 50))[1] == (900, 100, False)
    assert _gefaltet((5, 950, None), (6, None, 150))[-2:] == [(950, 50, False), (850, 150, False)]


def test_the_tiles_count_the_wages_since(qapp) -> None:
    def werte(r, jetzt=datetime(2026, 12, 29, 22)):
        return [(k.value, k.caption, k.tone) for k in window.tiles([r], jetzt)]
    assert werte(_arbeit(1000, 100, 9 * 3600)) == [
        ("≈5,822", "all your gold now", ""), ("5,000", "in your inventory, 20:00", ""),
        ("≈822", "in Kingsmarch now", ""), ("100/h", "wages, work complete 30 Dec, 05:00", "")]
    assert werte(_arbeit(1000, 100, 10 * 3600, dry=True))[3] == ("100/h", "wages, treasury empty 30 Dec, 06:00", "warn")
    assert werte(_arbeit(1000, 100, 3600))[2:] == [
        ("≈950", "in Kingsmarch now", ""), ("Done", "all work complete since 21:00", "")]
    assert werte(_arbeit(100, 100, 3600, dry=True))[2:] == [
        ("≈0", "in Kingsmarch now", ""), ("Empty", "treasury since 21:00", "warn")]
    # Zuletzt nur das Inventar gelesen: Die Kasse darunter ist schon gerechnet.
    _gefaltet((0, 5000, 1000, 100, 9 * 3600), (2, 6000, None))
    r = gl.load("A")["Covens"][-1]
    assert werte(r) == [("≈6,822", "all your gold now", ""), ("6,000", "in your inventory, 22:00", ""),
                        ("≈822", "in Kingsmarch now", ""), ("100/h", "wages, work complete 30 Dec, 05:00", "")]
    assert [k.caption for k in window.tiles([r])] == [
        "all your gold on 29 Dec, 22:00", "in your inventory, 29 Dec, 22:00", "in Kingsmarch"]
    assert werte(_arbeit(1000, 100, None))[3] == ("100/h", "wages", "")
    assert werte(_arbeit(1000, 0, None))[2:] == [("1,000", "in Kingsmarch, 20:00", "")]
    assert werte(_arbeit(1000, 100, 3600), None)[2:] == [("1,000", "in Kingsmarch, 29 Dec, 20:00", "")]


def test_every_part_knows_its_own_time() -> None:
    beginn = datetime(2026, 12, 2, 20)
    for stunde, gold, town in ((0, 900, None), (1, None, 50), (2, 800, None), (3, None, 40), (4, None, 240)):
        gl.add("A", "Covens", gl.Entry(beginn + timedelta(hours=stunde), gold, town))
    staende = gl.load("A")["Covens"]
    assert [r.gold_at.hour for r in staende] == [20, 20, 22, 22, 0]      # zuletzt eingezahlt
    assert [k.value for k in window.tiles(staende)][:3] == ["840", "600", "240"]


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


def test_the_wheel_zooms_and_what_is_under_the_mouse_stays(bild_graph) -> None:
    g, x = bild_graph, bild_graph.points()[2].x()
    skala, hoehe = g._skala(), g.points()[2].y()
    for _ in range(9):
        g.zoom_at(x, 1.4)
        assert g.points()[2].x() == pytest.approx(x, abs=0.01)
    von, bis = g.view()
    assert timedelta(days=2) < bis - von < timedelta(days=8) and len(g.days()) >= 3
    assert g.reading_at(x) == 2 and g.reading_at(g.points()[1].x()) is None     # der liegt außerhalb
    assert g._skala() == skala and g.points()[2].y() == hoehe      # nur die Zeit
    for _ in range(30):
        g.zoom_at(x, 1.4)
    von, bis = g.view()
    assert bis - von == timedelta(hours=1) and {t.minute for t in g.days()} <= {0, 10, 20, 30, 40, 50}
    for _ in range(40):
        g.zoom_at(x, 0.7)
    assert g.view() == (g._span.start, g._span.end) and g._skala() == skala


def test_the_view_stays_in_the_season_and_with_the_league(bild_graph) -> None:
    g, tag = bild_graph, timedelta(days=1)
    g._schauen(g._span.start - 5 * tag, 7 * tag)
    assert g.view() == (g._span.start, g._span.start + 7 * tag)
    g._schauen(g._span.end, 7 * tag)
    assert g.view() == (g._span.end - 7 * tag, g._span.end)
    g.show_readings([*g._readings, _r(29, 870_000)], g._span, JETZT, "Covens", "leer")
    assert g.view()[1] == g._span.end and g._blick          # eine neue Ablesung lässt den Blick stehen
    g.show_readings(g._readings, g._span, JETZT, "HC Covens", "leer")
    assert g._blick is None


def test_wheel_drag_and_double_click_work_with_the_mouse(bild_graph) -> None:
    g = bild_graph
    mitte = QPointF(g.x_of(JETZT), 100)
    def rad(schritte):
        g.wheelEvent(QWheelEvent(mitte, mitte, QPoint(), QPoint(0, 120 * schritte), Qt.MouseButton.NoButton,
                                 Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase, False))
    rad(5)
    von, bis = g.view()
    QTest.mousePress(g, Qt.MouseButton.LeftButton, pos=QPoint(300, 100))
    QTest.mouseMove(g, QPoint(400, 100))
    QTest.mouseRelease(g, Qt.MouseButton.LeftButton, pos=QPoint(400, 100))
    assert g.view()[0] == pytest.approx(von - (bis - von) * (100 / g.plot().width()), abs=timedelta(seconds=1))
    danach = g.view()
    # Losgelassen: nur noch schauen. Ohne Taste kommt QTest.mouseMove hier nicht an.
    g.mouseMoveEvent(QMouseEvent(QEvent.Type.MouseMove, QPointF(500, 100), QPointF(500, 100),
                                 Qt.MouseButton.NoButton, Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier))
    assert g.view() == danach and danach[1] - danach[0] == pytest.approx(bis - von, abs=timedelta(seconds=1))
    QTest.mouseDClick(g, Qt.MouseButton.LeftButton, pos=QPoint(300, 100))
    assert g._blick is None
    rad(-3)
    assert g._blick is None


def test_the_dotted_line_goes_on_until_the_work_is_done(bild_graph) -> None:
    def weiter(r, jetzt=datetime(2026, 12, 29, 22)):
        bild_graph.show_readings([_r(20, 6000), r], bild_graph._span, jetzt, "Covens", "leer")
        ende = bild_graph._ende()
        linie = [((t - r.at) / timedelta(hours=1), wert) for t, wert in bild_graph.forecast()]
        stufen = [a - b for (_t, a), (_u, b) in zip(linie, linie[1:])]
        assert all(x >= y - 1 >= -1 for x, y in zip(stufen, stufen[1:]))      # erst steil, dann flach
        assert not linie or linie[1][1] > linie[graph._BOGEN][1]
        return linie[:1] + linie[graph._BOGEN:], ende and ende[1]
    assert weiter(_arbeit(1000, 100, 9 * 3600)) == ([(0, 6000), (9, 5550)], "all work complete 30 Dec, 05:00")
    assert weiter(_arbeit(1000, 100, 10 * 3600, dry=True)) == ([(0, 6000), (10, 5000)], "treasury empty 30 Dec, 06:00")
    assert weiter(_arbeit(1000, 100, 3600))[0] == [(0, 6000), (1, 5950), (2, 5950)]     # fertig, bis jetzt gleich
    assert weiter(_arbeit(1000, 100, None)) == ([(0, 6000), (2, 5800)], None)
    for r in (_arbeit(1000, 0, None), _arbeit(0, 100, 0), _r(29, 7000)):
        assert weiter(r) == ([], None)
    vorbei = bild_graph._span.end + timedelta(days=9)
    assert weiter(_arbeit(1000, 100, 3600), vorbei)[0] == []      # frühere Season


def test_zoomed_in_the_areas_stay(bild_graph) -> None:
    def farben() -> set[str]:
        b = bild_graph.grab().toImage()
        return {b.pixelColor(x, y).name() for x in range(b.width()) for y in range(b.height())}
    wann = datetime(2026, 12, 20, 20)
    bild_graph.show_readings([gl.Reading(wann + timedelta(hours=n), 800_000 - n, 50_000, wann) for n in range(4)],
                             bild_graph._span, JETZT, "Covens", "leer")
    stadt = {QColor(f).name() for f in graph.TOWN.values()}
    assert stadt & farben()
    bild_graph._schauen(wann, timedelta(hours=4))
    assert stadt & farben()
    b, y = bild_graph.grab().toImage(), round(bild_graph.plot().bottom()) - 30      # unten das Inventar
    mitte, leer = (b.pixelColor(round(x), y) for x in (sum(p.x() for p in bild_graph.points()) / 4, b.width() - 8))
    assert mitte.red() - mitte.blue() > leer.red() - leer.blue() + 10
    geschaetzt = bild_graph._readings[1]._replace(guess=True)
    bild_graph.show_readings([geschaetzt], bild_graph._span, JETZT, "Covens", "leer")
    assert bild_graph.tooltip(0).startswith("≈849,999 gold") and "≈50,000 in Kingsmarch" in bild_graph.tooltip(0)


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


def test_a_file_read_half_written_is_read_again(ini, uhr) -> None:
    ganz, zeit = ini.read_text(encoding="utf-8"), ini.stat().st_mtime_ns
    ini.write_text("", encoding="utf-8")
    os.utime(ini, ns=(zeit, zeit))
    taste = game_keys.GameKey(game_keys.INVENTORY_LINE)
    assert taste.code() == 0
    ini.write_text(ganz, encoding="utf-8")
    os.utime(ini, ns=(zeit, zeit))                  # im selben Augenblick
    uhr.jetzt += 6
    assert taste.code() == 6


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


def test_the_log_tells_every_try(spiel, caplog) -> None:
    caplog.set_level("INFO", "pvx_gold.live")
    spiel.druecke()
    spiel.bild = _bild("")
    spiel.druecke()
    assert [r.getMessage() for r in caplog.records] == [
        "Gold: gelesen Inventar 859339, Kasse None", "Gold: gelesen Inventar None, Kasse None"]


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


def test_the_map_also_tells_the_wages_and_the_time(spiel) -> None:
    spiel.druecke()
    spiel.bild = _karte("99.999", lohn="5.610/h", rest="13:34:19")
    spiel.druecke(86)
    r = gl.load("A")["Covens"][-1]
    assert not r.dry and r.wage == 5610 and r.done_at - r.town_at == timedelta(hours=13, minutes=34, seconds=19)
    assert spiel.bilder == 2                        # dasselbe Bild
    spiel.druecke()                                 # das Inventar vergisst sie nicht
    assert gl.load("A")["Covens"][-1].wage == 5610
    spiel.bild = _karte("99.999", lohn="5.610/h", rest="13:34:19", titel=190, wort=.46)
    spiel.druecke(86)
    assert gl.load("A")["Covens"][-1].dry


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
    # Zwei Klicks: rechts öffnen, links bestätigen. Bis dahin sind es Löhne.
    spiel.bild, spiel.maus = _karte("99.990"), _REMOVE
    spiel.druecke(1)
    assert _staende()[-1] == (759340, 99990)
    spiel.bild, spiel.maus = _karte("0"), _ADD
    spiel.druecke(1)
    assert _staende()[-1] == (859330, 0) and spiel.bilder == 6


def test_wages_paid_before_adding_stay_wages(spiel) -> None:
    spiel.druecke()
    spiel.bild, spiel.maus = _karte("99.999"), _REMOVE
    spiel.druecke(86)
    spiel.druecke(1)
    spiel.druecke(86)                               # zu und wieder auf: wieder "ADD | REMOVE"
    spiel.bild, spiel.maus = _karte("99.000"), _ADD
    spiel.druecke(1)
    assert _staende()[-1] == (859339, 99000)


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
    assert spiel.gold._auf(TOWN_CONFIRM) and not spiel.gold._auf(TOWN_REMOVE)
    assert TOWN_CONFIRM.contains(_ADD) and TOWN_REMOVE.contains(_REMOVE)
    spiel.gold._offen = 1.0
    assert not spiel.gold._auf(TOWN_CONFIRM)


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
    gl.add("A", "Allflame", gl.Entry(datetime(2026, 8, 1, 20), 40_000))
    gl.add("A", "Covens", gl.Entry(datetime(2026, 12, 1, 20), 859_339))
    w = fenster.auf()
    assert _eintraege(w) == ["Covens (playing now)", "Allflame"]
    assert [k.value for k in w.tiles.tiles] == ["859,339"]
    assert w.season_label.text() == "13 Nov – 5 Mar (end is a guess)"
    w.league_combo.setCurrentIndex(1)
    assert [k.value for k in w.tiles.tiles] == ["40,000"]
    assert w.season_label.text() == "24 Jul – 13 Nov"
    gl.add("A", "Covens", gl.Entry(datetime(2026, 12, 2, 20), 900_000))
    w.refresh()                             # eine Ablesung wirft die Auswahl nicht um
    assert w.league_combo.currentIndex() == 1 and [k.value for k in w.tiles.tiles] == ["40,000"]
    gl.add("A", "HC Covens", gl.Entry(datetime(2026, 12, 3, 20), 70))
    w.refresh()                             # auch nicht, wenn eine Liga dazukommt
    assert _eintraege(w) == ["Covens (playing now)", "HC Covens", "Allflame"]
    assert [k.value for k in w.tiles.tiles] == ["40,000"]


def test_the_window_follows_into_another_league(fenster) -> None:
    gl.add("A", "Covens", gl.Entry(datetime(2026, 12, 1, 20), 859_339))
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
    gl.add("A", "Covens", gl.Entry(heute - timedelta(days=5), 100))
    gl.add("A", "Covens", gl.Entry(heute, 300))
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
