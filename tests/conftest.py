"""Der Schutz der PoE-VIEW2-Tests gilt auch hier, unverändert: kein Login,
kein Netz, kein Schreiben in den echten Datenordner. Er wird übernommen statt
kopiert, damit er nie veraltet."""

import atexit
import importlib.util
import os
import shutil
import sys
import tempfile
from pathlib import Path

import pytest

# Dazu ein eigener Datenordner, bevor PoE-VIEW2 geladen ist: Ein
# ``monkeypatch.undo()`` nahm den Schutz mitten in einem Test zurück, und am
# 2027-01-02 lag eine Bucket list von "TestAccount#1234" in Peters Ordner.
_DATEN = tempfile.mkdtemp(prefix="pvx-tests-")
atexit.register(shutil.rmtree, _DATEN, ignore_errors=True)
os.environ["LOCALAPPDATA"] = _DATEN

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
from _pfade import POE_VIEW2, ROOT  # noqa: E402

sys.path.insert(0, str(ROOT))

_spec = importlib.util.spec_from_file_location("pv_conftest", POE_VIEW2 / "tests" / "conftest.py")
_pv = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_pv)
assert hasattr(_pv, "_isolated_local_state"), "Der Schutz der PoE-VIEW2-Tests heißt anders als gedacht"
globals().update({name: wert for name, wert in vars(_pv).items() if not name.startswith("__")})


# --- Kein Delve-Zeitgeber feuert in einen späteren Test (PV FALLSTRICKE #122) - #
# Ein Delve-Fenster, das ein Test nur baut und nie zeigt, lebt nach dem Test
# weiter, und sein ``hideEvent`` (das im Programm alles anhält) kommt nie.
# Der 5-s-Zeitgeber "keine Antwort auf /kills" feuerte dann im nächsten
# Test, der die Ereignisschleife dreht, und blendete dort eine ``Notice``
# ein — offscreen wird sie trotz ``WA_ShowWithoutActivating`` das aktive
# Fenster. Ein Tooltip-Test fiel dadurch, aber nur im Einzelprozess mit
# genug Tests dazwischen. Deshalb nach JEDEM Test: alle Zeitgeber der
# Delve-Fenster anhalten und Ring und Hinweis ausblenden.

def _delve_fenster_anhalten() -> None:
    delve_window = sys.modules.get("pvx_delve.window")
    if delve_window is None:            # noch nie geladen: kein Fenster da
        return
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication

    from pvx_delve.reminder import RingReminder
    from pvx_delve.ring import CursorRing, Notice
    for fenster in QApplication.topLevelWidgets():
        if isinstance(fenster, (delve_window.DelveWindow, CursorRing, Notice, RingReminder)):
            for zeitgeber in fenster.findChildren(QTimer):
                zeitgeber.stop()
            fenster.hide()


@pytest.fixture(autouse=True)
def _kein_delve_zeitgeber_bleibt_laufen():
    yield
    _delve_fenster_anhalten()


# --- Ein Modul am echten Hauptfenster -------------------------------------- #

@pytest.fixture
def hauptfenster(qapp, monkeypatch, tmp_path):
    """``bauen(EXTRA, log="…")``: das Hauptfenster von PoE-VIEW2 mit genau
    diesen Modulen, als wären sie aus ihren Dateien geladen."""
    from poe_view.extras import api, loader
    from poe_view.ui import kills_reminder
    from poe_view.ui.main_window import MainWindow
    offen = []
    monkeypatch.setattr(kills_reminder, "play_gong", lambda: None)
    monkeypatch.setattr(api, "play_gong", lambda: None)

    def bauen(*module, log: str | None = "") -> MainWindow:
        monkeypatch.setattr(loader, "loaded", lambda: list(module))
        win = MainWindow()
        offen.append(win)
        win._account_name = "TestAccount#1234"
        if log is not None:
            win._client_log_path = tmp_path / "Client.txt"
            win._client_log_path.write_text(log, encoding="utf-8")
        return win
    yield bauen
    for win in offen:
        win.close()
