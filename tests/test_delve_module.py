"""Das Modul Delve am echten Hauptfenster: öffnen, mitschreiben, die Taste
teilen (§pvx_delve, §pvx_delve/live)."""

from datetime import datetime
from types import SimpleNamespace

import pytest
from PySide6.QtWidgets import QMessageBox

import pvx_delve as delve
from poe_view import extras
from poe_view.extras import Extra, XpGain, api
from pvx_delve import ocr, trips


def _log(*eintritte: tuple[str, int, int]) -> str:
    return "".join(
        f'2026/09/30 {zeit} 1 abc [DEBUG Client 1] Generating level {level} area "Delve_Main" '
        f"with seed {seed}\n"
        f"2026/09/30 {zeit} 1 abc [INFO Client 1] : You have entered Azurite Mine.\n"
        for zeit, level, seed in eintritte)


ZWEI = (("20:00:00", 34, 1), ("20:00:30", 70, 2))


def _betritt(win, name: str, area_id: str, level: int = 70) -> None:
    win._zone_watcher = SimpleNamespace(last_area_id=area_id, last_area_level=level,
                                        last_area_seed=name, last_instance_id="1",
                                        stop=lambda: None, deleteLater=lambda: None)
    win._on_zone_changed(name)


@pytest.fixture
def fenster(hauptfenster, monkeypatch):
    monkeypatch.setattr(api, "can_read_text", lambda: True)

    def bauen(log: str = "", *mehr: Extra):
        win = hauptfenster(delve.EXTRA, *mehr, log=log)
        return win
    yield bauen
    delve.close_window()


def _oeffnen(win):
    win._extra_actions["delve"].trigger()
    return delve.current_window()


def test_the_window_follows_the_game(fenster) -> None:
    win = fenster(_log(*ZWEI))
    offen = _oeffnen(win)
    assert offen.isVisible() and len(offen._data.trips[0].delved) == 1

    win._client_log_path.write_text(_log(*ZWEI, ("20:03:00", 71, 3)), encoding="utf-8")
    _betritt(win, "Azurite Mine", "Delve_Main")
    assert len(offen._data.trips[0].delved) == 2

    offen.add_button.click()
    offen.sulphite_edit.setText("5000")
    offen.reading_dialog.ok_button.click()
    assert [r.sulphite for r in offen._data.readings] == [5000]
    assert _oeffnen(win) is offen                       # kein zweites Fenster
    assert trips.load(trips.data_path("TestAccount#1234")).readings


def test_xp_is_kept_even_with_the_window_closed(fenster) -> None:
    win = fenster()
    mine = ("Azurite Mine", "Delve_Main", 70, 150.0)
    port = ("Port", "MapWorldsPort", 70, 60.0)
    kurz = ("Port", "MapWorldsPort", 83, 5.0)

    def melden(zonen) -> None:
        extras.tell("xp_gained", win._extra_context(),
                    XpGain("WitchOfPeter", 90, 1_000_000, 150.0, zonen))
    for zonen in ((mine,), (mine, port), (), (mine, kurz), (port,)):
        melden(zonen)
    gespeichert = trips.load(trips.data_path("TestAccount#1234")).xp
    assert [(x.gain, x.level, x.character_level, x.character) for x in gespeichert] == [
        (1_000_000, 70, 90, "WitchOfPeter")] * 2     # allein, und mit fünf Sekunden Map
    offen = _oeffnen(win)
    melden((mine,))
    assert len(offen._data.xp) == 3
    # Abgeschaltet schreibt es nichts mehr mit.
    win._apply_extras_enabled({"delve": False})
    assert delve.current_window() is None
    melden((mine,))
    assert len(trips.load(trips.data_path("TestAccount#1234")).xp) == 3


def test_a_level_up_redraws_the_window(fenster, monkeypatch) -> None:
    win = fenster()
    offen, gezeichnet = _oeffnen(win), []
    monkeypatch.setattr(offen, "refresh", lambda: gezeichnet.append(1))
    extras.tell("level_up", win._extra_context())
    assert gezeichnet == [1]


def test_the_ring_reads_the_whole_window_the_button_only_the_corner(fenster, monkeypatch) -> None:
    monkeypatch.setattr(ocr, "read_image", lambda bild: ("ganz", bild))
    monkeypatch.setattr(ocr, "read_corner", lambda bild: ("ecke", bild))
    monkeypatch.setattr(api, "grab_game_window", lambda bereich=None: bereich)
    aufgehoben = []
    monkeypatch.setattr(api, "keep_image", lambda *was: aufgehoben.append(was))
    win = fenster()
    offen = _oeffnen(win)
    assert offen._grab(True) is None and offen._grab(False) is ocr.corner_rect
    assert offen._read("b", True) == ("ganz", "b") and offen._read("b", False) == ("ecke", "b")
    offen._keep("b", ["map"])
    assert aufgehoben == [("b", ["map"], "delve")]
    assert offen._read_supplies is ocr.read_supplies
    assert offen._character_level == win._active_character_level
    assert offen._league == win._active_league
    maus = [None]
    monkeypatch.setattr(api, "cursor_in_game", lambda: maus[0])
    monkeypatch.setattr(ocr, "leads_home", lambda *was: was)
    assert offen._leads_home("b") is False            # kein Spielfenster
    maus[0] = "da"
    assert offen._leads_home("b") == ("b", "da")


def test_without_text_recognition_there_is_no_ring(fenster, monkeypatch) -> None:
    win = fenster()
    monkeypatch.setattr(api, "can_read_text", lambda: False)
    assert _oeffnen(win)._grab is None


def test_key_and_kills_keep_their_old_settings(fenster, monkeypatch) -> None:
    """Dieselben Schlüssel wie bis v0.35.0."""
    geschickt = []
    monkeypatch.setattr(api, "send_kills", lambda: geschickt.append(1) or "")
    offen = _oeffnen(fenster())
    assert offen.hotkey_combo.currentData() == "^" and not offen.kills_check.isChecked()
    offen.kills_check.setChecked(True)
    assert extras.settings().value("delve/send_kills", False, type=bool) is True
    offen.hotkey_combo.setCurrentIndex(0)
    assert extras.settings().value("delve/hotkey") == ""
    offen._send_kills()
    assert geschickt == [1]


def test_an_answer_to_kills_reaches_the_window(fenster) -> None:
    win = fenster()
    offen = _oeffnen(win)
    offen._antwort_fehlt.start()
    win._on_kills_reported(81_507, datetime(2026, 12, 20, 2, 17, 52))
    assert not offen._antwort_fehlt.isActive()


@pytest.mark.parametrize(("aus", "erinnert"), [
    (None, False), ("kills_check", True), ("hotkey", True), ("fenster", True)])
def test_the_mine_stays_quiet_while_the_ring_counts(fenster, aus, erinnert) -> None:
    """Peter, 2026-12-20: "Benötigen wir unser Kills-Fenster eigentlich noch
    beim Betreten von der Mine?\""""
    win = fenster()
    win._save_kills_reminder_enabled(True)
    offen = _oeffnen(win)
    offen.kills_check.setChecked(aus != "kills_check")
    if aus == "hotkey":
        offen.hotkey_combo.setCurrentIndex(0)
    if aus == "fenster":
        offen.close()
    assert win._kills_reminder_wanted("Delve") is erinnert
    assert win._kills_reminder_wanted("Labyrinth") is True


def test_every_finished_trip_keeps_its_league(fenster, monkeypatch) -> None:
    gerufen = []
    echt = trips.refresh
    monkeypatch.setattr(trips, "refresh",
                        lambda pfad, konto, liga=None: gerufen.append((pfad, konto, liga))
                        or echt(pfad, konto, liga))
    win = fenster()
    offen = _oeffnen(win)
    assert gerufen[-1][:2] == (win._client_log_path, "TestAccount#1234") and callable(gerufen[-1][2])
    win._client_log_path = None
    offen.refresh()
    assert gerufen[-1] == (None, "TestAccount#1234", None)      # ohne Client.txt kein Lookup


def test_the_ring_leaves_the_key_to_a_module_that_wants_it(fenster) -> None:
    """Beide Fenster offen, beide mit "^" (Kingsmarch): Das andere Modul
    entscheidet, nach dem Gebiet, das es vom Hauptfenster erfährt."""
    win = None
    anderes = Extra(key="x", title="", tooltip="", description="", open=lambda c: None,
                    close=lambda: None,
                    wants_key=lambda: win._extra_context().current_area() == "Stadt")
    win = fenster("", anderes)
    offen = _oeffnen(win)
    assert offen._key_free()                            # noch kein Gebiet bekannt
    for wo, frei in (("Stadt", False), ("Delve_Main", True)):
        _betritt(win, wo, wo)
        assert offen._key_free() is frei


def test_without_a_client_txt_it_says_why(fenster, monkeypatch) -> None:
    gesagt = []
    monkeypatch.setattr(QMessageBox, "information", lambda _e, titel, text: gesagt.append(text))
    win = fenster()
    win._client_log_path = None
    assert _oeffnen(win) is None and "Client.txt" in gesagt[0]
