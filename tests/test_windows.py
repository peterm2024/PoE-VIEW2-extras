"""Die Fenster der Module merken sich Größe, Lage und Vollbild (PoE-VIEW2,
ARCHITEKTUR §4.91; Peter, 2026-12-27: "Atlas, Delve und Passiv-Tree merken
sich die Fensterwerte nicht")."""

import importlib
from types import SimpleNamespace

import pytest
from PySide6.QtWidgets import QSplitter

from poe_view import extras
from poe_view.extras import api, auto_open

MIT_FENSTER = ("atlas", "bucket_list", "client_log", "delve", "gold", "kingsmarch", "lab")


@pytest.fixture
def oeffnen(hauptfenster):
    module = {key: importlib.import_module(f"pvx_{key}") for key in MIT_FENSTER}
    win = hauptfenster(*(m.EXTRA for m in module.values()), log="")

    def auf(key: str):
        win._extra_actions[key].trigger()
        return module[key].current_window()
    auf.hauptfenster, auf.module = win, module
    yield auf
    for m in module.values():
        m.close_window()


def _hoehe(fenster) -> tuple[int, int]:
    return fenster.geometry().y(), fenster.geometry().height()


@pytest.mark.parametrize("key", MIT_FENSTER)
def test_a_window_comes_back_where_and_as_it_was(oeffnen, qapp, key) -> None:
    fenster = oeffnen(key)
    # Nur Oberkante und Höhe: Der Offscreen-Bildschirm ist 800 breit, und Qt
    # rückt ein breiteres Fenster beim Wiederherstellen zurecht. Lage und
    # Breite sind nativ gemessen (PoE-VIEW2, ARCHITEKTUR §4.91).
    fenster.setGeometry(0, 40, 700, 655)
    qapp.processEvents()
    soll = _hoehe(fenster)
    assert soll == (40, 655)
    fenster.close()
    neu = oeffnen(key)
    assert neu is not fenster and _hoehe(neu) == soll
    neu.showMaximized()
    qapp.processEvents()
    neu.close()
    assert oeffnen(key).isMaximized()


@pytest.mark.parametrize("key", MIT_FENSTER)
def test_quitting_with_the_window_open_remembers_it(oeffnen, key) -> None:
    oeffnen(key).showMaximized()
    assert api.settings().value(f"extras/{key}/geometry") is None
    oeffnen.hauptfenster.close()
    assert api.settings().value(f"extras/{key}/geometry")


def test_delve_keeps_the_splitter_between_graph_and_table(oeffnen) -> None:
    fenster = oeffnen("delve")
    teiler = fenster.findChild(QSplitter)
    a, b = teiler.sizes()
    teiler.setSizes([a + 40, b - 40])
    soll = teiler.sizes()
    assert soll != [a, b]
    fenster.close()
    assert oeffnen("delve").findChild(QSplitter).sizes() == soll


@pytest.mark.parametrize("key", MIT_FENSTER)
def test_opening_it_again_keeps_it_maximized(oeffnen, key) -> None:
    """Delve rief ``showNormal``, um ein minimiertes Fenster zu holen, und
    nahm damit auch das Vollbild."""
    fenster = oeffnen(key)
    fenster.showMaximized()
    assert oeffnen(key) is fenster and fenster.isMaximized()


def test_opening_delve_again_brings_it_back_from_minimized(oeffnen) -> None:
    fenster = oeffnen("delve")
    fenster.showMaximized()
    fenster.showMinimized()
    oeffnen("delve")
    assert not fenster.isMinimized() and fenster.isMaximized()


# --- Von selbst öffnen (PoE-VIEW2, ARCHITEKTUR §4.95) ----------------------- #

GEBIETE = {"kingsmarch": ("Kingsmarch", "KalguuranSettlersLeague", 70),
           "delve": ("Azurite Mine", "Delve_Main", 1),
           "lab": ("Aspirants' Plaza", "Labyrinth_Airlock", 33),
           "atlas": ("Port", "MapWorldsPort", 83)}
HIDEOUT = ("Backstreet Hideout", "HideoutBackstreet", 60)
AKT = ("The Coast", "1_1_2", 2)


def _betritt(win, name: str, area_id: str, level: int) -> None:
    win._zone_watcher = SimpleNamespace(last_area_id=area_id, last_area_level=level,
                                        last_area_seed=name, last_instance_id="1",
                                        stop=lambda: None, deleteLater=lambda: None)
    win._on_zone_changed(name)


@pytest.fixture
def ankommen(oeffnen, monkeypatch):
    """``ankommen(key, zone)`` betritt eine Zone und sagt, ob das Fenster des
    Moduls dann offen ist."""
    monkeypatch.setattr(auto_open, "game_window_rect", lambda: None)

    def geh(key: str, zone: tuple) -> bool:
        _betritt(oeffnen.hauptfenster, *zone)
        fenster = oeffnen.module[key].current_window()
        return fenster is not None and fenster.isVisible()
    geh.schliessen = lambda key: oeffnen.module[key].current_window().close()
    geh.schalter = lambda key: auto_open.switch_of(oeffnen.module[key].EXTRA)
    return geh


@pytest.mark.parametrize("key", GEBIETE)
def test_the_window_opens_on_arrival_once_it_is_switched_on(ankommen, key) -> None:
    assert not ankommen(key, GEBIETE[key])                  # ab Werk aus
    extras.set_switch(ankommen.schalter(key).key, True)
    assert not ankommen(key, HIDEOUT)
    assert ankommen(key, GEBIETE[key]) and ankommen(key, HIDEOUT)
    ankommen.schliessen(key)
    assert not ankommen(key, GEBIETE[key])                  # selbst geschlossen
    assert not ankommen(key, AKT)
    assert ankommen(key, GEBIETE[key])                      # dazwischen gespielt


@pytest.mark.parametrize("key", GEBIETE)
def test_a_window_already_open_over_the_game_stays_there(ankommen, oeffnen, monkeypatch, key) -> None:
    extras.set_switch(ankommen.schalter(key).key, True)
    fenster = oeffnen(key)
    monkeypatch.setattr(auto_open, "covers_game", lambda window: True)
    assert ankommen(key, GEBIETE[key]) and not fenster.isMinimized()


def test_the_chambers_belong_to_the_lab(ankommen) -> None:
    extras.set_switch(ankommen.schalter("lab").key, True)
    assert ankommen("lab", GEBIETE["lab"])
    ankommen.schliessen("lab")
    assert not ankommen("lab", ("Estate Walkways", "3_Labyrinth_OH_branch_door", 68))
    assert not ankommen("lab", GEBIETE["lab"])


def test_the_atlas_opens_at_the_first_map_and_not_at_every_one(ankommen, oeffnen) -> None:
    extras.set_switch(ankommen.schalter("atlas").key, True)
    assert ankommen("atlas", GEBIETE["atlas"])
    fenster = oeffnen.module["atlas"].current_window()
    # Geöffnet wird vor der Meldung ans Modul; der rote Ring kommt gleich nach.
    assert fenster._gleich.isActive() and fenster._current_map([]) == "Port"
    ankommen.schliessen("atlas")
    for zone in (("Cage", "MapWorldsCage", 72), ("Ancient Catacomb", "MapSideArea4_2", 72),
                 HIDEOUT, GEBIETE["atlas"]):
        assert not ankommen("atlas", zone), zone


def test_only_modules_with_an_area_offer_the_switch(oeffnen) -> None:
    texte = {key: s.text for key, m in oeffnen.module.items()
             if (s := auto_open.switch_of(m.EXTRA)) is not None}
    assert texte == {"atlas": "Open its window when I enter a map",
                     "kingsmarch": "Open its window when I enter Kingsmarch",
                     "delve": "Open its window when I enter the Azurite Mine",
                     "lab": "Open its window when I enter the Aspirants' Plaza"}
