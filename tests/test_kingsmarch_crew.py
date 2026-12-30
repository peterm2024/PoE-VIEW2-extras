"""Die Tabelle der eigenen Arbeiter in Kingsmarch (§4.85). Die Bilder
zeichnet ``test_kingsmarch_recruits``."""

from __future__ import annotations

import json
from datetime import datetime, timedelta

import pytest

from poe_view.extras.api import tone_color
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QPainter
from tests.test_kingsmarch_recruits import (EIGENE, FREI, HIER, LINKS, TINTE, ZEILEN, _bild, _fenster,
                                      _grau, _muster)

from pvx_kingsmarch import crew
from pvx_kingsmarch import crew_panel as cp
from pvx_kingsmarch import recruits as r
from pvx_kingsmarch import workers as w
from pvx_kingsmarch.price_bar import BAR_ROLE, PriceBar
from pvx_kingsmarch.recruits import Recruit, Skill

JETZT = datetime(2026, 12, 27, 5, 0)
KONTO = "TestAccount#1234"


def _da(job: str, rang: int, lohn: int, works: str | None = None) -> crew.Seen:
    return crew.Seen(Recruit(0, (Skill(job, rang),), None, lohn, own=True), works,
                     QImage(160, 34, QImage.Format.Format_RGB32))


MINER, FARMER, SMELTER = _da("Mining", 1, 102), _da("Farming", 4, 319), _da("Smelting", 4, 835)


def _loehne(liga: str = "Covens") -> set[int]:
    return {a.wage for a in crew.load(KONTO, liga).workers}


def _tut(bild: QImage, breite: int, strich: int, zeile: int) -> None:
    """Graue Schrift dieser Breite, mittig in der Karte."""
    maler = QPainter(bild)
    x = strich + 1 - breite // 2
    for dx in range(0, breite, 3):
        maler.fillRect(x + dx, 349 + round(zeile * 136.75) + 53, 1, 14, _grau(100))
    maler.end()


def test_a_station_says_who_works_and_who_idles() -> None:
    bild = _fenster("Smelting", FREI[:2], HIER)
    _tut(bild, 49, 1470, 0)                             # "Idling"
    _tut(bild, 76, 1470, 1)                             # "Mapping": arbeitet woanders
    for hoehe in (1440, 2880):
        b = bild.scaledToHeight(hoehe, Qt.TransformationMode.FastTransformation)
        gesehen = crew.from_picture(b, w.read_workers(b))
        assert [s.works for s in gesehen] == [crew.IDLE, None, "Smelting", "Smelting"]
        assert gesehen[0].name.width() == 160 * hoehe // 1440


def test_only_your_own_are_taken_from_raulfs_window() -> None:
    bild = _bild(ZEILEN, eigene=EIGENE)
    gesehen = crew.from_picture(bild, r.read_recruits(bild))
    assert [(s.recruit.wage, s.works) for s in gesehen] == [(957, None), (117, None)]


def _gross(maler, text: str, x: int, y: int) -> None:
    """In der größeren Schrift über Raulfs rechter Liste."""
    bild = QImage(64, 21, QImage.Format.Format_RGB32)
    bild.fill(_grau(150))
    klein = QPainter(bild)
    dx = 14
    for z in text:
        breite, zeilen = _muster(z)
        for j, bits in enumerate(zeilen):
            for i in range(breite):
                if bits >> (breite - 1 - i) & 1:
                    klein.fillRect(dx + i, 3 + j, 1, 1, _grau(TINTE))
        dx += breite + 1
    klein.fillRect(dx + 1, 1, 2, 19, _grau(TINTE))
    klein.end()
    maler.drawImage(x, y, bild.scaled(80, 26, Qt.AspectRatioMode.IgnoreAspectRatio,
                                      Qt.TransformationMode.SmoothTransformation))


def test_the_number_of_workers_is_read_in_both_windows() -> None:
    bild = _bild(ZEILEN, eigene=EIGENE)
    assert r.read_recruits(bild).total is None
    maler = QPainter(bild)
    _gross(maler, "18", LINKS + 756 + 258, 343)
    maler.end()
    assert r.read_recruits(bild).total == 18
    bild = _fenster("Smelting", FREI, HIER)
    assert w.read_workers(bild).total is None
    maler = QPainter(bild)
    x = 1450
    for z in "19":
        breite, zeilen = _muster(z)
        for j, bits in enumerate(zeilen):
            for i in range(breite):
                if bits >> (breite - 1 - i) & 1:
                    maler.fillRect(x + i, 300 + j, 1, 1, _grau(TINTE))
        x += breite + 1
    maler.fillRect(x + 2, 297, 2, 20, _grau(TINTE))
    maler.end()
    assert w.read_workers(bild).total == 19


def _name(ziffern: str, dx: int = 0, breite: int = 160) -> QImage:
    """Ein Namenszug aus den Ziffern der Löhne, ``dx`` versetzt; links der dunkle Kartenrand."""
    bild = QImage(breite, 34, QImage.Format.Format_RGB32)
    bild.fill(_grau(150))
    maler = QPainter(bild)
    maler.fillRect(0, 0, 1, 34, _grau(20))
    x = 5 + dx
    for z in ziffern:
        b, zeilen = _muster(z)
        for j, bits in enumerate(zeilen):
            for i in range(b):
                if bits >> (b - 1 - i) & 1:
                    maler.fillRect(x + i, 10 + j, 1, 1, _grau(20))
        x += b + 1
    maler.end()
    return bild


GOBALT, DAVID = "388254388254", "617093425178"


def _person(name: str, lohn: int, *skills: Skill, dx: int = 0, works: str | None = None) -> crew.Seen:
    return crew.Seen(Recruit(0, skills, None, lohn, own=True), works, _name(name, dx))


def test_the_same_name_is_recognised_a_few_pixels_off() -> None:
    assert crew.same_name(_name(GOBALT), _name(GOBALT, 3, breite=178))
    assert not crew.same_name(_name(GOBALT), _name(DAVID))
    kurz = _name(GOBALT[:6])                                        # nur der Anfang
    assert not crew.same_name(_name(GOBALT), kurz) and not crew.same_name(kurz, _name(GOBALT))
    assert not crew.same_name(_name(""), _name("")) and not crew.same_name(QImage(), QImage())


def test_a_misread_rank_does_not_make_a_second_worker() -> None:
    """2026-12-28: Shipping IV einmal als V gelesen, und die Liste hatte 21 statt
    20 Leute; dann rät das Programm nicht mehr zum Entlassen."""
    vier, fuenf = Skill("Shipping", 4), Skill("Shipping", 5)
    crew.add(KONTO, "Covens", [_person(GOBALT, 388, fuenf, works="Shipping"), MINER], 2, JETZT)
    crew.add(KONTO, "Covens", [_person(GOBALT, 388, vier, dx=3)], None, JETZT + timedelta(days=1))
    stand = crew.load(KONTO, "Covens")
    assert stand.complete and [(a.wage, a.skills, a.works) for a in stand.workers if a.wage == 388] == [
        (388, (vier,), "Shipping")]
    crew.add(KONTO, "Covens", [_person(GOBALT, 383, vier)], None, JETZT + timedelta(days=2))
    assert _loehne() == {383, 102}                                  # auch ein verlesener Lohn


def test_an_old_double_goes_away_with_the_next_reading() -> None:
    vier, fuenf = Skill("Shipping", 4), Skill("Shipping", 5)
    crew.add(KONTO, "Covens", [_person(GOBALT, 388, fuenf), _person(GOBALT, 388, vier)], 1, JETZT)
    assert len(crew.load(KONTO, "Covens").workers) == 2             # auf EINEM Bild sind es zwei
    crew.add(KONTO, "Covens", [_person(GOBALT, 388, vier)], None, JETZT + timedelta(minutes=1))
    assert [a.skills for a in crew.load(KONTO, "Covens").workers] == [(vier,)]


def test_another_name_or_another_person_stays() -> None:
    vier, fuenf = Skill("Shipping", 4), Skill("Shipping", 5)
    crew.add(KONTO, "Covens", [_person(GOBALT, 388, vier)], None, JETZT)
    crew.add(KONTO, "Covens", [_person(DAVID, 388, fuenf)], None, JETZT + timedelta(minutes=1))
    crew.add(KONTO, "Covens", [_person(GOBALT, 91, Skill("Mining", 1))], None, JETZT + timedelta(minutes=2))
    assert len(crew.load(KONTO, "Covens").workers) == 3             # gleicher Name, sonst nichts gleich


def test_twins_are_told_apart_by_their_names() -> None:
    eins = Skill("Mining", 1)
    crew.add(KONTO, "Covens", [_person(GOBALT, 91, eins), _person(DAVID, 91, eins)], 2, JETZT)
    crew.add(KONTO, "Covens", [_person(DAVID, 91, eins, works="Mining")], None, JETZT + timedelta(minutes=1))
    orte = {crew.same_name(a.name_image(), _name(DAVID)): a.works for a in crew.load(KONTO, "Covens").workers}
    assert orte == {True: "Mining", False: ""}


def test_workers_are_kept_per_league_and_updated() -> None:
    assert crew.add(KONTO, "Covens", [MINER, FARMER], 3, JETZT)
    crew.add(KONTO, "Ruthless", [SMELTER], 1, JETZT)
    crew.add(KONTO, "Covens", [_da("Mining", 1, 102, "Mining")], None, JETZT + timedelta(minutes=1))
    stand = crew.load(KONTO, "Covens")
    assert stand.total == 3 and _loehne() == {102, 319} and _loehne("Ruthless") == {835}
    assert stand.workers[0].works == "Mining" and stand.workers[0].seen > JETZT
    crew.add(KONTO, "Covens", [MINER], None, JETZT + timedelta(minutes=2))     # bei Raulf: kein Wort dazu
    assert crew.load(KONTO, "Covens").workers[0].works == "Mining"
    assert crew.load(KONTO, "Covens").workers[0].name_image().height() == 34
    assert crew.leagues(KONTO) == ["Covens", "Ruthless"]


def test_two_alike_on_one_picture_are_two() -> None:
    crew.add(KONTO, "Covens", [MINER, MINER], 2, JETZT)
    crew.add(KONTO, "Covens", [MINER, MINER], 2, JETZT)
    assert len(crew.load(KONTO, "Covens").workers) == 2


def test_who_left_disappears_once_all_others_were_read() -> None:
    crew.add(KONTO, "Covens", [MINER, FARMER, SMELTER], 3, JETZT)
    spaeter = JETZT + timedelta(days=1)
    crew.add(KONTO, "Covens", [FARMER], 2, spaeter)
    assert _loehne() == {102, 319, 835}         # wer von den beiden ging, ist noch offen
    crew.add(KONTO, "Covens", [SMELTER], 2, spaeter + timedelta(minutes=1))
    assert _loehne() == {319, 835}
    crew.add(KONTO, "Covens", [_da("Mapping", 1, 868)], 3, spaeter + timedelta(minutes=2))
    assert _loehne() == {319, 835, 868}         # ein neuer holt den alten nicht zurück
    crew.add(KONTO, "Covens", [MINER], 4, spaeter + timedelta(minutes=3))
    assert 102 in _loehne()                     # er selbst schon


def test_who_was_read_just_before_leaving_is_the_one_who_left() -> None:
    """Peter, 2026-12-27: Er entließ einen Kartenläufer Sekunden nach dem Lesen,
    ausgetragen wurde der Schürfer, der am längsten nicht zu sehen war."""
    def lies(minute: float, soll: int, *wer: crew.Seen) -> None:
        crew.add(KONTO, "Covens", list(wer), soll, JETZT + timedelta(minutes=minute))
    lies(0, 3, MINER)
    lies(1, 3, FARMER)
    lies(2, 3, SMELTER)
    lies(2.2, 2, FARMER)                        # SMELTER ist jetzt weg
    assert _loehne() == {102, 319, 835} and not crew.load(KONTO, "Covens").complete
    lies(3, 2, MINER)
    assert _loehne() == {102, 319} and crew.load(KONTO, "Covens").complete


def test_one_left_and_one_hired_keep_the_number() -> None:
    neuer = _da("Mapping", 1, 868)
    crew.add(KONTO, "Covens", [MINER], 3, JETZT)
    crew.add(KONTO, "Covens", [FARMER, SMELTER], 3, JETZT + timedelta(minutes=1))
    crew.add(KONTO, "Covens", [neuer, FARMER], 3, JETZT + timedelta(minutes=2))
    assert _loehne() == {102, 319, 835, 868}    # wer für ihn ging, ist noch offen
    crew.add(KONTO, "Covens", [MINER], 3, JETZT + timedelta(minutes=3))
    assert _loehne() == {102, 319, 868}


def test_everyone_on_one_picture_is_there_whatever_the_number_says() -> None:
    crew.add(KONTO, "Covens", [MINER, FARMER, SMELTER], 1, JETZT)       # "18" als "1" gelesen
    assert _loehne() == {102, 319, 835}


def test_a_list_from_before_heals_with_one_scan() -> None:
    """Peters Datei: der Falsche ausgetragen, "since" fehlt noch."""
    crew.add(KONTO, "Covens", [MINER, FARMER, SMELTER], 3, JETZT)
    pfad = crew.crew_path(KONTO)
    roh = json.loads(pfad.read_text(encoding="utf-8"))
    del roh["Covens"]["since"]
    roh["Covens"]["total"] = 2
    for w in roh["Covens"]["workers"]:
        w["gone"] = w["wage"] == 102
    pfad.write_text(json.dumps(roh), encoding="utf-8")
    assert _loehne() == {319, 835}
    crew.add(KONTO, "Covens", [FARMER], 2, JETZT + timedelta(minutes=5))
    crew.add(KONTO, "Covens", [MINER], 2, JETZT + timedelta(minutes=6))
    assert _loehne() == {102, 319}


def test_a_slow_scan_throws_nobody_out() -> None:
    crew.add(KONTO, "Covens", [MINER, FARMER, SMELTER], 3, JETZT)
    crew.add(KONTO, "Covens", [FARMER], 2, JETZT + timedelta(days=1))
    crew.add(KONTO, "Covens", [SMELTER], 2, JETZT + timedelta(days=1, minutes=16))
    assert _loehne() == {102, 319, 835}


def test_a_damaged_file_is_not_overwritten() -> None:
    crew.crew_path(KONTO).parent.mkdir(parents=True, exist_ok=True)
    crew.crew_path(KONTO).write_text("{kaputt", encoding="utf-8")
    assert not crew.add(KONTO, "Covens", [MINER], 1, JETZT)
    assert crew.crew_path(KONTO).read_text(encoding="utf-8") == "{kaputt"
    assert crew.load(KONTO, "Covens") == crew.Crew(None, ())


@pytest.fixture
def liga():
    return {"name": "Covens"}


@pytest.fixture
def tabelle(liga):
    p = cp.CrewPanel(lambda: liga["name"], lambda: liga.get("konto", KONTO))
    p.show()
    yield p
    p.close()


def _spalte(p: cp.CrewPanel, col: int) -> list[str]:
    return [p.table.item(z, col).text() for z in range(p.table.rowCount())]


def test_the_table_shows_wage_output_and_verdict(tabelle) -> None:
    assert tabelle.tiles.isHidden() and "No workers read" in tabelle.hint.text() and "Show Idle Only" in tabelle.hint.text()
    crew.add(KONTO, "Covens", [_da("Farming", 3, 417), FARMER, _da("Smelting", 4, 1094, "Smelting"),
                        _da("Shipping", 3, 254)], 5, JETZT)
    tabelle.refresh()
    kacheln = [t[:3] for t in tabelle.tiles.tiles]
    assert kacheln[:3] == [("👷 4", "of 5 read", "warn"), ("💰 2,084/h", "if all of them work", ""),
                           ("🚪 ?", "to release: read all first", "warn")]
    assert ("🌾 2", "Farming, from 319/h", "") in kacheln and ("🔮 0", "nobody for Disenchanting", "warn") in kacheln
    assert not tabelle.hint.isHidden()
    assert _spalte(tabelle, cp.BEST_COL) == ["🌾 Farming IV", "🌾 Farming III", "⛵ Shipping III",
                                             "🔨 Smelting IV"]
    assert _spalte(tabelle, cp.VERDICT_COL) == ["✅ use first", "⚠\ufe0f too costly",
                                                "✅ use first", "✅ use first"]
    # Peter, 2026-12-27: "mache eine weitere Spalte mit Gold pro 1000 Barren".
    assert _spalte(tabelle, cp.THOUSAND_COL) == ["1,303", "2,260", "", "2,979"]
    assert _spalte(tabelle, cp.VALUE_COL) == ["18", "11", "", "23"]
    assert _spalte(tabelle, cp.MAKES_COL)[3] == "367 Verisium"
    assert _spalte(tabelle, cp.WORKS_COL)[3] == "Smelting"
    tabelle.table.sortByColumn(cp.WAGE_COL, Qt.SortOrder.AscendingOrder)
    assert _spalte(tabelle, cp.WAGE_COL) == ["254", "319", "417", "1,094"]
    crew.add(KONTO, "Covens", [], 4, JETZT)
    tabelle.refresh()
    assert tabelle.hint.isHidden() and tabelle.tiles.tiles[0].caption == "workers, 86 places free"
    # Jetzt ist die Liste vollständig, und der zweite Farmer ist entbehrlich.
    assert tabelle.tiles.tiles[2][:3] == ("🚪 1", "too expensive, release", "bad")
    [rot] = [z for z in range(4) if "release" in tabelle.table.item(z, cp.VERDICT_COL).text()]
    zelle = tabelle.table.item(rot, cp.VERDICT_COL)
    assert zelle.text() == "🚪 too expensive, release"
    assert zelle.toolTip() == "Farming III: too costly, 319/h is 42% cheaper"
    # Peter, 2026-12-29: "Den Balken könnten wir auch bei den eigenen Arbeitern".
    preis, grenze = tabelle.table.item(rot, cp.BAR_COL).data(BAR_ROLE)
    assert preis == pytest.approx((417 / 2.05) / (319 / 2.72)) and preis > grenze == pytest.approx(100 / 67)
    assert isinstance(tabelle.table.itemDelegateForColumn(cp.BAR_COL), PriceBar)
    tabelle.table.sortByColumn(cp.BAR_COL, Qt.SortOrder.DescendingOrder)
    assert _spalte(tabelle, cp.WAGE_COL)[0] == "417"        # der teuerste Vergleich zuerst
    [rot] = [z for z in range(4) if "release" in tabelle.table.item(z, cp.VERDICT_COL).text()]
    zelle = tabelle.table.item(rot, cp.VERDICT_COL)
    assert zelle.foreground().color().name() == tone_color(tabelle, "bad")
    assert tabelle.table.item(rot, cp.WAGE_COL).text() == "417"


def test_every_job_has_its_advice_and_says_where_the_cheaper_one_is(tabelle) -> None:
    beide = crew.Seen(Recruit(0, (Skill("Mining", 5), Skill("Farming", 1)), None, 366, own=True),
                      None, MINER.name)
    crew.add(KONTO, "Covens", [beide, _da("Farming", 1, 117, "Mapping")], 2, JETZT)
    tabelle.refresh()
    tipps = [tabelle.table.item(z, cp.VERDICT_COL).toolTip() for z in range(2)]
    assert ("Mining V: use first\nFarming I: too costly, 117/h is 68% cheaper (now Mapping)"
            in tipps)
    assert "Last read 2026-12-27 05:00" in tabelle.table.item(0, cp.NAME_COL).toolTip()


def test_when_too_many_are_known_it_says_what_to_do(tabelle) -> None:
    crew.add(KONTO, "Covens", [MINER], 2, JETZT)
    crew.add(KONTO, "Covens", [FARMER, SMELTER], 2, JETZT + timedelta(hours=1))
    crew.add(KONTO, "Covens", [MINER], 3, JETZT + timedelta(hours=2))
    crew.add(KONTO, "Covens", [], 2, JETZT + timedelta(hours=2))
    tabelle.refresh()
    assert "Kingsmarch says you have 2" in tabelle.hint.text()


def test_the_table_follows_the_league_of_the_window(tabelle, liga) -> None:
    crew.add(KONTO, "Covens", [MINER], 1, JETZT)
    crew.add(KONTO, "Ruthless", [SMELTER, FARMER], 2, JETZT)
    tabelle.refresh()
    assert tabelle.table.rowCount() == 1
    liga["name"] = "Ruthless"
    tabelle.refresh()
    assert tabelle.table.rowCount() == 2


def test_every_account_has_its_own_workers(liga, tabelle) -> None:
    crew.add(KONTO, "Covens", [MINER], 1, JETZT)
    crew.add("Jäger#1234", "Covens", [FARMER, SMELTER], 2, JETZT)
    crew.add("Jäger#1234", "Standard", [FARMER], 1, JETZT)
    assert crew.leagues(KONTO) == ["Covens"]
    tabelle.refresh()
    assert tabelle.table.rowCount() == 1
    liga["konto"] = "Jäger#1234"
    tabelle.refresh()
    assert tabelle.table.rowCount() == 2


def test_a_key_press_goes_to_the_account_playing(monkeypatch) -> None:
    from pvx_kingsmarch.window import DustWindow
    from poe_view.extras import api
    monkeypatch.setattr(api, "game_is_foreground", lambda: False)
    monkeypatch.setattr(api, "game_to_screen", lambda rechteck: rechteck)
    konto = [KONTO]
    fenster = DustWindow(lambda _l: [], lambda _l: None, lambda: "Covens",
                         account=lambda: konto[0])
    monkeypatch.setattr(fenster.recruits, "_grab", lambda: _fenster("Smelting", FREI, HIER))
    fenster.recruits.read_now()
    assert len(crew.load(KONTO, "Covens").workers) == len(FREI + HIER) == \
        len(fenster.recruits._eigene) == fenster.crew.table.rowCount()
    konto[0] = "Demo#1"
    fenster.follow()                                    # angemeldet, während es offen ist
    assert fenster.crew.table.rowCount() == 0 == len(fenster.recruits._eigene)
    assert crew.leagues("Demo#1") == []
    fenster.close()


def test_a_key_press_shows_the_league_being_played(monkeypatch) -> None:
    """Gelesen wird immer für die gespielte Liga, auch wenn eine andere dasteht;
    die Liste davon steht nur bei ihrer Liga."""
    from pvx_kingsmarch.window import DustWindow
    from poe_view.extras import api
    monkeypatch.setattr(api, "game_is_foreground", lambda: False)
    monkeypatch.setattr(api, "game_to_screen", lambda rechteck: rechteck)
    fenster = DustWindow(lambda _l: [], lambda _l: None, lambda: "Covens",
                         lambda: ["Covens", "Standard"], account=lambda: KONTO)
    monkeypatch.setattr(fenster.recruits, "_grab", lambda: _bild(ZEILEN, eigene=EIGENE))
    fenster.league_combo.setCurrentIndex(1)
    fenster.recruits.read_now()
    assert fenster.shown_league() == "Covens" and crew.leagues(KONTO) == ["Covens"]
    assert (fenster.recruits.table.rowCount(), fenster.crew.table.rowCount()) == (len(ZEILEN), len(EIGENE))
    assert "use first" in "".join(label.text() for label in fenster.recruits.overlay.labels)
    fenster.league_combo.setCurrentIndex(1)
    assert fenster.recruits.table.rowCount() == 0 == fenster.crew.table.rowCount()
    fenster.league_combo.setCurrentIndex(0)
    assert fenster.recruits.table.rowCount() == len(ZEILEN)
    fenster.close()


def test_a_key_press_fills_the_table(monkeypatch) -> None:
    from pvx_kingsmarch.window import DustWindow
    from poe_view.extras import api
    monkeypatch.setattr(api, "game_is_foreground", lambda: False)
    monkeypatch.setattr(api, "game_to_screen", lambda rechteck: rechteck)
    fenster = DustWindow(lambda _l: [], lambda _l: None, lambda: "Covens")
    monkeypatch.setattr(fenster.recruits, "_grab", lambda: _fenster("Smelting", FREI, HIER))
    fenster.recruits.read_now()
    assert fenster.tabs.tabText(2) == "👷 Your workers"
    assert fenster.crew.table.rowCount() == len(FREI + HIER)
    spalte = _spalte(fenster.crew, cp.VERDICT_COL)
    assert "✅ use 2nd" in spalte
    fenster.close()
