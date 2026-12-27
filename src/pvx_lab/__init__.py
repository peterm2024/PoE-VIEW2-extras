"""Lab: Bestenliste, Kammer-Zeiten und Stoppuhr für Labyrinth-Runs
(ARCHITEKTUR §4.71). Bis PoE-VIEW2 v0.35.0 war es dort eingebaut; Daten
und Einstellungen (``lab/…``) sind dieselben geblieben.
"""

from __future__ import annotations

from PySide6.QtWidgets import QMessageBox
from shiboken6 import isValid

from poe_view.extras.api import Extra, ExtraArea, ExtraContext, show_window
from pvx_lab import live, runs
from pvx_lab.help_text import HELP

_window = None


def open_window(context: ExtraContext) -> None:
    """Öffnen oder nach vorn holen, beides mit dem Stand von jetzt."""
    global _window
    pfad = context.client_log_path()
    if pfad is None:
        QMessageBox.information(
            context.parent, "Labyrinth Best Times",
            "The best times are read from Path of Exile's Client.txt, "
            f"{context.client_log_problem()}; the list then fills itself from your game log, "
            "including every run you played before.")
        return
    from pvx_lab.board import LabBoardDialog
    alle = runs.refresh(pfad, context.account_name())
    if _alive() and _window.isVisible():
        _window.show_runs(alle)
    else:
        _close_dialog()
        _window = LabBoardDialog(alle, context.parent)
    show_window(_window, context)


def _alive() -> bool:
    return _window is not None and isValid(_window)


def _close_dialog() -> None:
    global _window
    if _alive():
        _window.close()
        _window.deleteLater()
    _window = None


def close_window() -> None:
    _close_dialog()
    LISTENER.close()


def current_window():
    return _window if _alive() else None


LISTENER = live.LabListener(current_window)

EXTRA = Extra(
    key="lab",
    title="🏆 Lab",
    tooltip="Labyrinth best times: your last 10 runs and the fastest three, "
            "per difficulty, from the game log",
    description="🏆 Lab — your Labyrinth best times when Izaro falls, chamber times and an "
                "optional stopwatch",
    open=open_window,
    close=close_window,
    help_html=HELP,
    listener=LISTENER,
    switches=live.SWITCHES,
    # Die Kammern gehören dazu: Nach jedem Run neu käme das Fenster sonst.
    area=ExtraArea("the Aspirants' Plaza", live.PLAZA_ID,
                   includes=lambda area_id: runs.difficulty_of(area_id) is not None),
    window=current_window,
)
