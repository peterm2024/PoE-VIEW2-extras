"""Atlas als Bild (ARCHITEKTUR §4.80): Lage, Stand je Liga und Season,
aufgehobene Punkte, Fenster. Peter, 2026-12-25: "Entwurf passt",
Sonderknoten "auch mitnhemen", "Ja, Seasons aufheben"."""

from __future__ import annotations

import json
from datetime import datetime

import pytest
from PySide6.QtCore import QCoreApplication, QEvent, QPointF
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QWidget

from poe_view import extras
import pvx_atlas as atlas_extra
from pvx_atlas import content_coven, model
from pvx_atlas.layouts import (CACHE, LAYOUTS, MAP, PANTHEON, SLOT, SULPHITE, TOME, UNIQUE, Content,
                               Layout, Node)
from pvx_atlas.window import INHALT_FARBE, AtlasView, AtlasWindow, tooltip
from poe_view.services import atlas
from poe_view.services.atlas import AtlasPoint
from poe_view.services.league_log import UNKNOWN
from poe_view.services.season_log import Season
from poe_view.services.zone_catalog import MAP as MAP_CATEGORY
from poe_view.services.zone_catalog import STORY, LeagueStats, LevelStats, ZoneRecord

SEASONS = [Season("Allflame", datetime(2026, 7, 24, 22)), Season("Coven", datetime(2026, 11, 13, 20))]
KLEIN = Layout("Coven", "3.30", (
    Node("Cage", 100, 100, MAP), Node("Grotto", 140, 100, MAP), Node("Shore", 180, 100, MAP),
    Node("Vaults of Atziri", 100, 140, UNIQUE), Node("Elder watchstone slot", 180, 140, SLOT)),
    (("Cage", "Grotto"), ("Grotto", "Shore"), ("Cage", "Vaults of Atziri")))


def _zeile(name: str, liga: str, zuletzt: str, kategorie: str = MAP_CATEGORY,
           besuche: int = 2) -> ZoneRecord:
    return ZoneRecord(area_id="x" + name, name=name, category=kategorie, leagues={liga: LeagueStats(
        by_level={75: LevelStats(visits=besuche, entries=besuche, deaths=1, seconds=600.0,
                                 timed_visits=besuche, last_seen=zuletzt)})})


def _p(zone: str, liga: str = "Covens", tag: int = 20, monat: int = 12) -> AtlasPoint:
    return AtlasPoint(datetime(2026, monat, tag, 21), zone, liga)


# --- Lage ------------------------------------------------------------------ #

def test_the_coven_layout_has_every_map_and_every_map_is_linked() -> None:
    lage = LAYOUTS["Coven"]
    karten = {n.name for n in lage.nodes if n.kind == MAP}
    assert karten == atlas.MAPS
    verbunden = {n for kante in lage.edges for n in kante}
    assert karten <= verbunden
    namen = {n.name for n in lage.nodes}
    assert all(a in namen and b in namen for a, b in lage.edges)
    # Die Sonderknoten sind dabei (Peter: "auch mitnhemen").
    arten = {n.kind for n in lage.nodes}
    assert arten == {"map", "unique", "special", "encounter", "league", "slot"}
    assert "Maelström of Chaos" in namen and "Elder watchstone slot" in namen


def test_the_layout_tool_reads_names_lines_and_kinds(tmp_path, monkeypatch) -> None:
    import tools.make_atlas_layout as werkzeug
    monkeypatch.setattr(werkzeug, "MAPS", frozenset({"Cage", "Grotto"}))
    seite = ("<svg viewBox='0 0 9 9'>"
             '<a><text x="100" y="50" class="tier1">Cage</text></a>'
             '<text x="140" y="50" class="tier3">Grotto</text>'
             '<text x="100" y="90" class="unique">Maelstr&#246;m of Chaos</text>'
             '<text x="180" y="90" class="tier1">ElderWatchstoneSlotNode</text>'
             '<text x="500" y="500">Enlarge</text>'
             "<line x1='100.2' y1='50.1' x2='140' y2='50'/>"
             "<line x1='100.2' y1='50.1' x2='140' y2='50' class='green'/>"
             "<line x1='100' y1='50' x2='100' y2='90'/>"
             "<line x1='140' y1='50' x2='180' y2='90'/></svg>")
    knoten, kanten = werkzeug.read(seite)
    assert knoten == [("Cage", 100, 50, "map"), ("Grotto", 140, 50, "map"),
                      ("Maelström of Chaos", 100, 90, "unique"),
                      ("Elder watchstone slot", 180, 90, "slot")]
    assert kanten == [("Cage", "Grotto"), ("Cage", "Maelström of Chaos"),
                      ("Elder watchstone slot", "Grotto")]
    werkzeug.check(knoten, kanten)
    with pytest.raises(SystemExit, match="ohne Verbindung"):
        werkzeug.check(knoten, [])
    monkeypatch.setattr(werkzeug, "MAPS", frozenset({"Cage", "Shore"}))
    with pytest.raises(SystemExit, match="fehlen"):
        werkzeug.check(knoten, kanten)
    ziel = tmp_path / "layout_test.py"
    werkzeug.write(ziel, "Test", "9.99", knoten, kanten)
    erzeugt = {}
    exec(ziel.read_text(encoding="utf-8"), erzeugt)
    assert erzeugt["SEASON"] == "Test" and erzeugt["NODES"][2][0] == "Maelström of Chaos"


# --- Stand ------------------------------------------------------------------ #

def test_maps_are_done_entered_or_open_special_nodes_entered_or_open() -> None:
    zeilen = [_zeile("Cage", "Covens", "2026-12-20T10:00:00"),
              _zeile("Grotto", "Covens", "2026-12-21T10:00:00"),
              _zeile("Vaults of Atziri", "Covens", "2026-12-22T10:00:00", STORY)]
    punkte = [_p("Cage"), _p("Cage", "Standard"), _p("Shore", tag=1, monat=8)]   # andere Liga/Season
    staende = {s.node.name: s for s in model.states(KLEIN, "Covens", punkte, zeilen, SEASONS)}
    assert staende["Cage"].status == model.DONE and staende["Cage"].point_at == _p("Cage").at
    assert staende["Grotto"].status == model.ENTERED and staende["Grotto"].stats.visits == 2
    assert staende["Shore"].status == model.OPEN and staende["Shore"].stats is None
    assert staende["Vaults of Atziri"].status == model.ENTERED
    assert staende["Elder watchstone slot"].status == model.NONE
    assert staende["Cage"].tier == 5 and staende["Vaults of Atziri"].tier is None
    assert model.progress(list(staende.values())) == (1, 1, 3)


def test_a_permanent_league_counts_only_visits_of_that_season() -> None:
    """Standard läuft über Seasons hinweg; eine Grotte der Vorsaison ist im
    neuen Atlas nicht betreten."""
    alt = [_zeile("Grotto", "Standard", "2026-09-01T10:00:00")]
    neu = [_zeile("Grotto", "Standard", "2026-12-01T10:00:00")]
    grotte = lambda zeilen: next(s for s in model.states(KLEIN, "Standard", [], zeilen, SEASONS)
                                 if s.node.name == "Grotto")
    assert grotte(alt).status == model.OPEN and grotte(neu).status == model.ENTERED


def test_placeholders_and_other_leagues_do_not_count_as_entered() -> None:
    platzhalter = _zeile("Grotto", "Covens", "2026-12-20T10:00:00")
    platzhalter.placeholder = True
    zeilen = [platzhalter, _zeile("Shore", "Standard", "2026-12-20T10:00:00")]
    staende = {s.node.name: s.status for s in model.states(KLEIN, "Covens", [], zeilen, SEASONS)}
    assert staende["Grotto"] == staende["Shore"] == model.OPEN


def test_the_league_choice_puts_the_current_league_first() -> None:
    punkte = [_p("Cage", "Standard", tag=10), _p("Grotto", "SSF Covens", tag=22),
              _p("Shore", "SSF Ruthless (earlier)", tag=1, monat=8),     # Allflame: keine Lage
              _p("Shore", UNKNOWN, tag=23)]
    jetzt = datetime(2026, 12, 25)
    wahl = model.choices(punkte, SEASONS, "Covens", jetzt)
    assert [(w.season, w.league) for w in wahl] == [
        ("Coven", "Covens"), ("Coven", "SSF Covens"), ("Coven", "Standard")]
    assert wahl[0].label == "Covens — 3.30"
    assert model.choices(punkte, SEASONS, "", jetzt)[0].league == "SSF Covens"


# --- Aufheben ---------------------------------------------------------------- #

def test_points_are_kept_with_the_league_they_had_when_first_seen() -> None:
    """Peter: "Ja, Seasons aufheben". Die Liga eines Punkts ist nur während
    seiner Season bestimmbar — danach hieße sie "(earlier)"."""
    zeit = datetime(2026, 12, 20, 21)
    erst = atlas.remembered_points([(zeit, "Cage")], "TestAccount#1234", lambda z: "Covens")
    assert erst == [AtlasPoint(zeit, "Cage", "Covens")]
    # Später (gekürzte Client.txt, neue Season): der Punkt bleibt mit seiner Liga.
    spaeter = atlas.remembered_points([], "TestAccount#1234", lambda z: "Standard (earlier)")
    assert spaeter == erst
    zweimal = atlas.remembered_points([(zeit, "Cage")], "TestAccount#1234",
                                      lambda z: "Standard (earlier)")
    assert zweimal == erst


def test_an_unknown_league_is_filled_in_later_and_nothing_is_written_without_news() -> None:
    zeit = datetime(2026, 12, 20, 21)
    pfad = atlas.store_path("TestAccount#1234")
    atlas.remembered_points([(zeit, "Cage")], "TestAccount#1234", lambda z: UNKNOWN)
    assert json.loads(pfad.read_text(encoding="utf-8"))["points"] == [
        ["2026-12-20T21:00:00", "Cage", UNKNOWN]]
    stand = pfad.stat().st_mtime_ns
    atlas.remembered_points([(zeit, "Cage")], "TestAccount#1234", lambda z: UNKNOWN)
    assert pfad.stat().st_mtime_ns == stand
    atlas.remembered_points([(zeit, "Cage")], "TestAccount#1234", lambda z: "Covens")
    assert atlas.load_points(pfad) == {("2026-12-20T21:00:00", "Cage"): "Covens"}


@pytest.mark.parametrize("inhalt", ["kaputt", "[]", '{"points": 3}',
                                    '{"points": [["nie", "Cage", "Covens"], [1, 2]]}'])
def test_a_broken_store_starts_over(inhalt) -> None:
    pfad = atlas.store_path("TestAccount#1234")
    pfad.parent.mkdir(parents=True, exist_ok=True)
    pfad.write_text(inhalt, encoding="utf-8")
    assert atlas.load_points(pfad) == {}


# --- Fenster ----------------------------------------------------------------- #

def _fenster(qapp, punkte, zeilen, liga="Covens") -> AtlasWindow:
    return AtlasWindow(lambda: (punkte, zeilen), current_league=lambda: liga,
                       seasons=lambda: SEASONS)


def test_the_window_shows_the_count_and_switches_leagues(qapp) -> None:
    punkte = [_p("Cage"), _p("Grotto", "Standard", tag=22)]
    zeilen = [_zeile("Shore", "Covens", "2026-12-21T10:00:00")]
    w = _fenster(qapp, punkte, zeilen)
    assert w.league_combo.count() == 2 and w.league_combo.currentText() == "Covens — 3.30"
    assert w.count_label.text() == "Atlas 1/100 · 1 entered without a point"
    assert w.view.image_parts == ("atlas", "Covens", "3.30")
    w.league_combo.setCurrentIndex(1)
    assert w.count_label.text() == "Atlas 1/100"
    w.refresh()                                              # die Wahl bleibt
    assert w.league_combo.currentIndex() == 1
    leer = _fenster(qapp, [], [], liga="")
    assert leer.count_label.text() == "No atlas points yet" and leer.view._states == []


def test_tooltips_say_what_a_node_is_and_how_it_went(qapp) -> None:
    zeilen = [_zeile("Grotto", "Covens", "2026-12-21T10:05:00")]
    staende = {s.node.name: s for s in model.states(KLEIN, "Covens", [_p("Cage")], zeilen,
                                                    SEASONS)}
    assert tooltip(staende["Cage"]) == "Cage — tier 5\n✓ Done: bonus objective and atlas point on 2026-12-20 21:00"
    assert tooltip(staende["Grotto"]) == (
        "Grotto — tier 6\nEntered, no atlas point yet\n2 visits · 1 death · avg 5:00\n"
        "Last visit 2026-12-21 10:05")
    assert tooltip(staende["Vaults of Atziri"]) == (
        "Vaults of Atziri — unique map\nNot entered this season")
    assert tooltip(staende["Elder watchstone slot"]) == "Elder watchstone slot — watchstone slot"


def test_zooming_keeps_the_point_under_the_mouse_and_finds_nodes(qapp) -> None:
    v = AtlasView()
    v.resize(800, 500)
    v.set_states(KLEIN, model.states(KLEIN, "Covens", [], [], SEASONS))
    cage = v.transform().map(QPointF(100 * 1.6, 100 * 1.6))
    assert v.state_at(cage).node.name == "Cage"
    maus = QPointF(300, 200)
    vorher = v.transform().inverted()[0].map(maus)
    v.zoom_at(maus, 2.0)
    nachher = v.transform().inverted()[0].map(maus)
    assert (nachher.x(), nachher.y()) == pytest.approx((vorher.x(), vorher.y()), abs=1e-6)
    assert v.state_at(v.transform().map(QPointF(100 * 1.6, 100 * 1.6))).node.name == "Cage"
    v.zoom_at(maus, 0.1)                                     # nie kleiner als eingepasst
    assert v._zoom == 1.0 and v._versatz == QPointF()
    v.zoom_at(maus, 100)
    assert v._zoom == 8.0
    v.reset_zoom()
    assert v.transform().map(QPointF(100 * 1.6, 100 * 1.6)) == cage
    assert v.state_at(QPointF(5, 5)) is None


# --- Suche, laufende Karte, Goldrand (Peter, 2026-12-29) ---------------------- #

def _klein(punkte=(), text: str = "", laufend: str = "") -> AtlasView:
    ansicht = AtlasView()
    ansicht.resize(900, 600)
    zeilen = [_zeile("Grotto", "Covens", "2026-12-21T10:05:00")]
    ansicht.set_states(KLEIN, model.states(KLEIN, "Covens", list(punkte), zeilen, SEASONS))
    ansicht.set_current(laufend)
    ansicht.treffer = ansicht.set_search(text)
    return ansicht


def _farbe(ansicht: AtlasView, name: str, abstand: float) -> str:
    """Die Farbe über der Mitte des Knotens, ``abstand`` in Lage-Maß."""
    zustand = next(s for s in ansicht._states if s.node.name == name)
    ort = ansicht.transform().map(ansicht._punkt(zustand) + QPointF(0, -abstand))
    return ansicht.grab().toImage().pixelColor(ort.toPoint()).name()


def test_several_names_can_be_searched_at_once() -> None:
    namen = {"Cage": 5, "Grotto": 6, "Shore": 16, "Vaults of Atziri": None}
    assert model.find("gro", namen) == {"Grotto"}
    assert model.find(" CAGE , sho|atz", namen) == {"Cage", "Shore", "Vaults of Atziri"}
    assert model.find("xyz", namen) == set()
    assert model.find(" , ", namen) is None is model.find("", namen)


def test_a_number_finds_the_maps_of_that_tier() -> None:
    """Peter, 2026-12-29: "Wenn ich im Atlas nach 12 suche … alle Tier 12 Maps"."""
    karten = {"Cage": 1, "Port": 12, "Factory": 12, "Shore": 16, "The Shaper's Realm": None}
    for text in ("12", "T12", "tier 12"):
        assert model.find(text, karten) == {"Port", "Factory"}, text
    assert model.find("1", karten) == {"Cage"}              # nicht auch 12 und 16
    assert model.find("16, cage", karten) == {"Shore", "Cage"}
    assert model.find("3", karten) == model.find("12x", karten) == set()


def test_the_search_fades_everything_else(qapp) -> None:
    vorher, nachher = _klein(), _klein(text="grotto")
    assert vorher.treffer is None and nachher.treffer == 1
    assert _farbe(nachher, "Grotto", 8) == _farbe(vorher, "Grotto", 8) == "#ffd166"
    assert _farbe(nachher, "Grotto", 15) == "#ffffff" != _farbe(vorher, "Grotto", 15)
    offen = QColor(_farbe(nachher, "Shore", 11)).lightness()
    assert offen < QColor(_farbe(vorher, "Shore", 11)).lightness()
    assert _klein(text="6").treffer == 2                # Grotto und Shore
    assert _klein(text="watchstone").treffer == 0       # Plätze sind keine Karten


def test_the_running_map_has_a_red_ring_even_when_the_search_means_another(qapp) -> None:
    for text in ("", "cage"):
        assert _farbe(_klein(laufend="Grotto", text=text), "Grotto", 18) == "#ff4d4d"
    assert _farbe(_klein(), "Grotto", 18) != "#ff4d4d"


def test_a_ring_never_covers_the_name(qapp) -> None:
    def frei(ansicht: AtlasView, name: str, ring: float) -> bool:
        schild = next(n for n in ansicht._namen if ansicht._states[n.marks[0]].node.name == name)
        dx, dy = ansicht._ausweichen(schild)
        links, oben, rechts, unten = schild.box
        m, r = ansicht._punkt(ansicht._states[schild.marks[0]]), 11 + ring
        return (links + dx >= m.x() + r or rechts + dx <= m.x() - r
                or oben + dy >= m.y() + r or unten + dy <= m.y() - r)
    for name in ("Cage", "Grotto", "Shore"):
        assert frei(_klein(laufend=name), name, 7) and frei(_klein(text=name), name, 4), name
        assert not frei(_klein(), name, 7)      # ohne Ring bleibt der Name dicht dran


def test_maps_with_the_bonus_have_a_golden_rim(qapp) -> None:
    ansicht = _klein([_p("Cage")])
    assert _farbe(ansicht, "Cage", 11) == "#f5b800" and _farbe(ansicht, "Cage", 8.5) == "#86d67a"
    assert _farbe(ansicht, "Grotto", 11) != "#f5b800"


# --- Was in der Karte ist (Peter, 2026-12-29: "analog zum Ingame Atlas") ------ #

def test_every_content_belongs_to_a_node_of_the_layout() -> None:
    lage = LAYOUTS["Coven"]
    arten = {n.name: n.kind for n in lage.nodes}
    assert all(arten[name] in (MAP, "special") for name in lage.contents)
    je_art = {art: sum(c.kind == art for c in lage.contents.values())
              for art in (SULPHITE, CACHE, TOME, PANTHEON)}
    assert je_art == {SULPHITE: 5, CACHE: 4, TOME: 7, PANTHEON: 20}
    c = content_coven
    namen = [*c.SULPHITE, *c.CACHES, *c.TOMES, *c.SOULS]
    assert len(namen) == len(set(namen)) == len(lage.contents)     # keine Karte in zwei Listen
    assert all(bool(c.soul) == (c.kind == PANTHEON) for c in lage.contents.values())


@pytest.mark.parametrize(("text", "gefunden"), [
    ("Sulphite", {"Crystal Ore", "Excavation", "Geode", "Grotto", "Sulphur Vents"}),
    ("heist", {"Cage", "Fortress", "Pen", "Silo", "Planned Heist"}),
    ("smugglers cache", {"Cage", "Fortress", "Pen", "Silo"}),
    ("solaris", {"Caldera", "Temple", "Volcano"}),
    ("solaris, sulphite, cage", {"Caldera", "Temple", "Volcano", "Crystal Ore", "Excavation", "Geode",
                                 "Grotto", "Sulphur Vents", "Cage"}),
])
def test_the_search_finds_what_is_in_the_map(text, gefunden) -> None:
    lage = LAYOUTS["Coven"]
    assert model.find(text, {n.name: None for n in lage.nodes}, lage.contents) == gefunden


def test_searching_a_name_finds_no_map_by_its_content() -> None:
    lage = LAYOUTS["Coven"]
    alle = {n.name: None for n in lage.nodes if n.kind != SLOT}
    for name in alle:
        assert model.find(name, alle, lage.contents) == model.find(name, alle), name


def test_the_content_is_drawn_named_and_searched_in_the_window(qapp) -> None:
    lage = KLEIN._replace(contents={"Grotto": Content(SULPHITE), "Shore": Content(PANTHEON, "the Brine King")})
    ansicht = AtlasView()
    ansicht.resize(900, 600)
    ansicht.set_states(lage, model.states(lage, "Covens", [], [], SEASONS))
    zustand = {s.node.name: s for s in ansicht._states}

    def farbe(name: str) -> str:
        ort = ansicht.transform().map(ansicht._zeichen(zustand[name]))
        return ansicht.grab().toImage().pixelColor(ort.toPoint()).name()
    assert farbe("Grotto") == INHALT_FARBE[SULPHITE].name()
    assert farbe("Shore") == INHALT_FARBE[PANTHEON].name() != farbe("Cage")
    assert ansicht.set_search("sulphite") == 1
    assert farbe("Grotto") == INHALT_FARBE[SULPHITE].name() and farbe("Shore") != INHALT_FARBE[PANTHEON].name()
    assert "\n⬢ Contains Sulphite veins\n" in tooltip(zustand["Grotto"])
    assert "for Soul of the Brine King\n" in tooltip(zustand["Shore"])


def test_no_name_lies_under_a_sign(qapp) -> None:
    lage = LAYOUTS["Coven"]
    ansicht = AtlasView()
    ansicht.set_states(lage, model.states(lage, "Covens", [], [], SEASONS))
    for s in ansicht._states:
        if s.content is None:
            continue
        c = ansicht._zeichen(s)
        for name in ansicht._namen:
            links, oben, rechts, unten = name.box
            assert not (links < c.x() + 6 and rechts > c.x() - 6 and oben < c.y() + 6 and unten > c.y() - 6), \
                (s.node.name, name.lines)


@pytest.mark.parametrize(("zonen", "karte"), [
    ([("Grotto", "MapWorldsGrotto", False)], "Grotto"),
    ([("Grotto", "MapWorldsGrotto", False), ("Backstreet Hideout", "HideoutSlum", True)], "Grotto"),
    ([("Grotto", "MapWorldsGrotto", False), ("Ancient Catacomb", "MapSideArea4_2", False)], "Grotto"),
    ([("Grotto", "MapWorldsGrotto", False), ("Azurite Mine", "Delve_Main", False)], ""),
    ([("Grotto", "MapWorldsGrotto", False), ("Cage", "MapWorldsCage", False)], "Cage"),
])
def test_the_running_map_survives_the_hideout_but_not_another_place(zonen, karte) -> None:
    laufend = model.CurrentMap()
    for zone in zonen:
        laufend.entered(*zone)
    assert laufend.name == karte


def _schliessen() -> None:
    """Gleich löschen: Verschwindet erst das Elternfenster des Tests, stürzt der
    nächste ab, der die Ereignisschleife dreht."""
    atlas_extra.close_window()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


def test_a_zone_change_moves_the_ring_and_reads_the_log_again(qapp, tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(atlas_extra, "_running", model.CurrentMap())
    geladen = []
    grotte = _zeile("Grotto", "Covens", "2026-12-21T10:05:00")
    gebiet = [grotte.area_id.upper()]
    kontext = extras.ExtraContext(
        parent=QWidget(), client_log_path=lambda: tmp_path / "Client.txt",
        current_league=lambda: "Covens", current_area=lambda: gebiet[0],
        zone_records=lambda: geladen.append(1) or [grotte],
        atlas_points=lambda: [_p("Cage", "Standard")])
    zuhoerer = atlas_extra.EXTRA.listener
    monkeypatch.setattr("pvx_atlas.model.season_at", lambda at, seasons: "Coven")
    try:
        zuhoerer.zone_changed(kontext, extras.ZoneChange("Backstreet Hideout", "HideoutSlum", ""))
        atlas_extra.open_window(kontext)        # PoE-VIEW2 startete mitten in der Karte
        fenster = atlas_extra.current_window()
        assert fenster.view._laufend == "Grotto"
        zuhoerer.zone_changed(kontext, extras.ZoneChange("Cage", "MapWorldsCage", grotte.area_id))
        assert len(geladen) == 1 and fenster._gleich.isActive()
        fenster._gleich.timeout.emit()
        assert len(geladen) == 2 and fenster.view._laufend == "Cage"
        fenster.search.setText("shore")
        assert fenster.found_label.text() == "1 found"
        fenster.refresh()
        assert fenster.view._gesucht == {"Shore"}       # überlebt das Neuladen
        fenster.league_combo.setCurrentIndex(1)         # eine andere Liga
        assert fenster.view._laufend == ""
    finally:
        _schliessen()


# --- Modul ------------------------------------------------------------------- #

def test_opened_by_itself_without_a_log_it_says_nothing(qapp, monkeypatch) -> None:
    gesagt = []
    monkeypatch.setattr("pvx_atlas.QMessageBox.information", lambda *a: gesagt.append(a))
    atlas_extra.open_window(extras.ExtraContext(None, lambda: None, quiet=True))
    assert gesagt == [] and atlas_extra.current_window() is None


def test_the_atlas_is_an_extra_and_explains_a_missing_client_log(qapp, monkeypatch) -> None:
    meldungen = []
    monkeypatch.setattr("pvx_atlas.QMessageBox.information",
                        lambda *a, **_k: meldungen.append(a[2]))
    eltern = QWidget()
    kontext = extras.ExtraContext(parent=eltern, client_log_path=lambda: None,
                                  client_log_problem=lambda: "but there is no Client.txt here")
    atlas_extra.open_window(kontext)
    assert atlas_extra.current_window() is None
    assert "Client.txt, where every atlas point appears, but there is no Client.txt here;" \
        in meldungen[0]


def test_opening_reads_the_zone_rows_before_the_points(qapp, tmp_path) -> None:
    reihenfolge = []
    kontext = extras.ExtraContext(
        parent=QWidget(), client_log_path=lambda: tmp_path / "Client.txt",
        current_league=lambda: "Covens",
        zone_records=lambda: reihenfolge.append("zeilen") or [],
        atlas_points=lambda: reihenfolge.append("punkte") or [])
    try:
        atlas_extra.open_window(kontext)
        assert reihenfolge == ["zeilen", "punkte"]
        erstes = atlas_extra.current_window()
        atlas_extra.open_window(kontext)                     # nach vorn, neu geladen
        assert atlas_extra.current_window() is erstes and reihenfolge[-2:] == ["zeilen", "punkte"]
    finally:
        _schliessen()
    assert atlas_extra.current_window() is None
