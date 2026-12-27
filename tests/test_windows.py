"""Die Fenster der Module merken sich Größe, Lage und Vollbild (PoE-VIEW2,
ARCHITEKTUR §4.91; Peter, 2026-12-27: "Atlas, Delve und Passiv-Tree merken
sich die Fensterwerte nicht")."""

import importlib

import pytest
from PySide6.QtWidgets import QSplitter

from poe_view.extras import api

MIT_FENSTER = ("atlas", "client_log", "delve", "kingsmarch")


@pytest.fixture
def oeffnen(hauptfenster):
    module = {key: importlib.import_module(f"pvx_{key}") for key in MIT_FENSTER}
    win = hauptfenster(*(m.EXTRA for m in module.values()), log="")

    def auf(key: str):
        win._extra_actions[key].trigger()
        return module[key].current_window() if hasattr(module[key], "current_window") \
            else module[key]._window
    auf.hauptfenster = win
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
