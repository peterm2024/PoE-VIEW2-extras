"""Das Modul Lab am echten Hauptfenster: Stoppuhr, Kammer-Zeiten und
Bestenliste (§pvx_lab/live)."""

from datetime import datetime
from types import SimpleNamespace

import pytest
from PySide6.QtWidgets import QLabel, QMessageBox

import pvx_lab as lab
from poe_view import extras
from pvx_lab import live, runs

PLAZA = ("Aspirants' Plaza", "Labyrinth_Airlock")


def _log(*zeilen: tuple[str, str]) -> str:
    return "".join(f"2026/12/18 {zeit} 1 c {rest}\n" for zeit, rest in zeilen)


def _gebiet(zeit: str, level: int, area: str, name: str, seed: int) -> tuple:
    return ((zeit, f'[DEBUG Client 1] Generating level {level} area "{area}" with seed {seed}'),
            (zeit, f"[INFO Client 1] : You have entered {name}."))


KAMMERN = _log(*_gebiet("14:58:32", 33, "Labyrinth_Airlock", "Aspirants' Plaza", 9),
               *_gebiet("14:59:16", 68, "3_Labyrinth_OH_straight_bottleneck", "Estate Path", 1),
               *_gebiet("15:00:08", 68, "3_Labyrinth_RT_branch_bottleneck_2", "Basilica Halls", 2))
GANZER_RUN = _log(*_gebiet("00:44:18", 33, "Labyrinth_Airlock", "Aspirants' Plaza", 9),
                  *_gebiet("00:44:42", 68, "3_Labyrinth_boss_2_end_#", "Aspirant's Trial", 2),
                  ("00:49:23", "[INFO Client 1] Izaro: I die for the Empire!"))
IZARO = datetime(2026, 12, 18, 0, 49, 23)


def _betritt(win, name: str, area_id: str) -> None:
    win._zone_watcher = SimpleNamespace(last_area_id=area_id, last_area_level=68, last_area_seed="1",
                                        last_instance_id="1", stop=lambda: None,
                                        deleteLater=lambda: None)
    win._on_zone_changed(name)


@pytest.fixture
def fenster(hauptfenster):
    yield lambda log="": hauptfenster(lab.EXTRA, log=log)
    lab.close_window()


def test_the_stopwatch_starts_on_leaving_the_plaza_and_goes_on_leaving_the_lab(fenster) -> None:
    win = fenster()
    extras.set_switch(live.STOPWATCH.key, True)
    _betritt(win, *PLAZA)
    assert lab.LISTENER.stopwatch is None
    _betritt(win, "Estate Walkways", "3_Labyrinth_OH_branch_door")
    uhr = lab.LISTENER.stopwatch
    assert uhr.running
    _betritt(win, "Aspirant's Trial", "3_Labyrinth_boss_2")
    assert uhr.running
    _betritt(win, "Karui Shores", "2_11_endgame_town")
    assert not uhr.running and not uhr.isVisible()
    # Ohne die Plaza davor kein neuer Start (Programmstart mitten im Lab).
    _betritt(win, "Estate Walkways", "3_Labyrinth_OH_branch_door")
    assert not uhr.running


def test_the_stopwatch_goes_when_it_or_the_module_is_switched_off(fenster) -> None:
    win = fenster()
    for aus in (lambda: (extras.set_switch(live.STOPWATCH.key, False),
                         extras.tell("switched", win._extra_context())),
                lambda: win._apply_extras_enabled({"lab": False})):
        extras.set_switch(live.STOPWATCH.key, True)
        _betritt(win, *PLAZA)
        _betritt(win, "Estate Walkways", "3_Labyrinth_OH_branch_door")
        uhr = lab.LISTENER.stopwatch
        assert uhr.isVisible()
        aus()
        assert not uhr.isVisible()
    # Abgeschaltet kommt nichts mehr.
    _betritt(win, *PLAZA)
    _betritt(win, "Estate Walkways", "3_Labyrinth_OH_branch_door")
    assert lab.LISTENER.stopwatch is None


def test_moving_from_chamber_to_chamber_shows_the_last_chambers_time(fenster) -> None:
    win = fenster(KAMMERN)
    _betritt(win, *PLAZA)
    _betritt(win, "Estate Path", "3_Labyrinth_OH_straight_bottleneck")
    assert lab.LISTENER.split is None                     # aus der Plaza: keine Kammer davor
    _betritt(win, "Basilica Halls", "3_Labyrinth_RT_branch_bottleneck_2")
    schild = lab.LISTENER.split
    assert schild.isVisible() and schild.zeit.text() == "0:52"
    assert schild._titel.text() == "Estate Path (bottleneck)"
    assert schild.vergleich.text() == "first time here"
    assert lab.LISTENER.stopwatch is None                 # aus, bis man sie einschaltet


def test_chamber_times_can_be_switched_off(fenster) -> None:
    win = fenster(KAMMERN)
    extras.set_switch(live.SPLITS.key, False)
    _betritt(win, *PLAZA)
    _betritt(win, "Estate Path", "3_Labyrinth_OH_straight_bottleneck")
    _betritt(win, "Basilica Halls", "3_Labyrinth_RT_branch_bottleneck_2")
    assert lab.LISTENER.split is None


def test_the_switches_keep_their_old_names_and_defaults() -> None:
    """Dieselben Schlüssel wie bis v0.35.0: Wer sie dort gestellt hat, findet
    sie so wieder."""
    assert [(s.key, extras.switch_on(s)) for s in lab.EXTRA.switches] == [
        ("lab/board", True), ("lab/splits", True), ("lab/stopwatch", False)]


def test_izaros_death_shows_the_board_with_that_run(fenster) -> None:
    win = fenster(GANZER_RUN)
    extras.set_switch(live.STOPWATCH.key, True)
    _betritt(win, *PLAZA)
    _betritt(win, "Aspirant's Trial", "3_Labyrinth_boss_2_end_#")
    schild = lab.LISTENER.split = live.board.ChamberSplit()
    schild.show_split("Mansion Atrium", 25.0, [25.0])
    # Steht der Run (noch) nicht in der Client.txt, lieber keine Liste als eine falsche.
    extras.tell("izaro_defeated", win._extra_context(), IZARO.replace(minute=59))
    assert lab.LISTENER.board is None
    extras.tell("izaro_defeated", win._extra_context(), IZARO)
    tafel = lab.LISTENER.board
    assert tafel.isVisible() and "4:41" in [l.text() for l in tafel.findChildren(QLabel)]
    # Alle stehen links — die Stoppuhr geht, die Liste zeigt die Zeit, und
    # eine noch stehende Kammer-Zeit läge darunter.
    assert not lab.LISTENER.stopwatch.isVisible() and not schild.isVisible()


@pytest.mark.parametrize("tafel", [True, False])
def test_izaros_death_updates_the_open_list(fenster, tafel) -> None:
    """Von selbst geöffnet steht sie den ganzen Run über da."""
    win = fenster("")
    extras.set_switch(live.BOARD.key, tafel)
    win._extra_actions["lab"].trigger()
    liste = lab.current_window()
    assert liste.difficulty_combo.currentText() == "Normal (0 runs)"
    win._client_log_path.write_text(GANZER_RUN, encoding="utf-8")
    extras.tell("izaro_defeated", win._extra_context(), IZARO)
    assert liste.difficulty_combo.currentText().endswith("(1 runs)")
    assert "4:41" in [l.text() for l in liste.findChildren(QLabel)]
    assert (lab.LISTENER.board is not None) == tafel


def test_the_board_can_be_switched_off_and_the_stopwatch_still_stops(fenster) -> None:
    win = fenster(GANZER_RUN)
    extras.set_switch(live.BOARD.key, False)
    extras.set_switch(live.STOPWATCH.key, True)
    _betritt(win, *PLAZA)
    _betritt(win, "Aspirant's Trial", "3_Labyrinth_boss_2_end_#")
    extras.tell("izaro_defeated", win._extra_context(), IZARO)
    assert not lab.LISTENER.stopwatch.running and lab.LISTENER.board is None


def test_the_menu_opens_the_list_with_the_newest_runs(fenster, monkeypatch) -> None:
    win = fenster(GANZER_RUN)
    win._extra_actions["lab"].trigger()
    erstes = lab.current_window()
    assert "4:41" in [l.text() for l in erstes.findChildren(QLabel)]
    # Schon offen: dasselbe Fenster, mit den Runs von jetzt.
    win._client_log_path.write_text("", encoding="utf-8")
    runs.runs_path("TestAccount#1234").unlink()
    win._extra_actions["lab"].trigger()
    assert lab.current_window() is erstes and erstes.isVisible()
    assert "4:41" not in [l.text() for l in erstes.findChildren(QLabel) if l.isVisibleTo(erstes)]
    # Ohne Client.txt sagt es, warum nichts kommt.
    gesagt = []
    monkeypatch.setattr(QMessageBox, "information", lambda _e, titel, text: gesagt.append(text))
    lab.close_window()
    win._client_log_path = None
    win._extra_actions["lab"].trigger()
    assert lab.current_window() is None and "Client.txt" in gesagt[0]
