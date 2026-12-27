"""Was während eines Runs über dem Spiel erscheint: die Stoppuhr, je Kammer
die Zeit gegen die eigene Bestzeit und am Ende die Bestenliste (§board).

Läuft auch ohne offenes Fenster. Alle Zeiten kommen aus der Client.txt
(0,1 s), nicht aus der Stoppuhr: Die weiß nur, was seit dem Programmstart
lief.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime

from poe_view.extras import api
from poe_view.extras.api import ExtraContext, ExtraListener, ExtraSwitch, ZoneChange
from pvx_lab import board, runs

# Bestenliste und Kammer-Zeiten sind an, bis man sie abschaltet (Peters
# Wunsch), die Stoppuhr aus, bis man sie will ("evtl. optional").
BOARD = ExtraSwitch("lab/board", "Show the Labyrinth best times when Izaro falls", True)
SPLITS = ExtraSwitch("lab/splits", "Show each Labyrinth chamber's time against your best there "
                                   "when moving on", True)
STOPWATCH = ExtraSwitch("lab/stopwatch", "Show a stopwatch during Labyrinth runs", False)
SWITCHES = (BOARD, SPLITS, STOPWATCH)
PLAZA_ID = "labyrinth_airlock"


class LabListener(ExtraListener):
    def __init__(self, window: Callable[[], board.LabBoardDialog | None] = lambda: None) -> None:
        self._window = window
        self.board: board.LabBoard | None = None
        self.stopwatch: board.LabStopwatch | None = None
        self.split: board.ChamberSplit | None = None

    def zone_changed(self, context: ExtraContext, zone: ZoneChange) -> None:
        """Die Stoppuhr startet beim Schritt aus der Plaza in eine Kammer und
        geht, sobald man das Labyrinth verlässt."""
        stufe = runs.difficulty_of(zone.area_id)
        if stufe is None:
            if self.stopwatch is not None and self.stopwatch.running:
                self.stopwatch.cancel()
            return
        if runs.difficulty_of(zone.previous_area_id) == stufe:
            self._show_split(context)
        if zone.previous_area_id.strip().lower() == PLAZA_ID and api.switch_on(STOPWATCH):
            if self.stopwatch is None:
                self.stopwatch = board.LabStopwatch()
            self.stopwatch.start(datetime.now(), api.game_screen(context.parent.screen()))

    def _show_split(self, context: ExtraContext) -> None:
        """Von Kammer zu Kammer: Der Wechsel steht schon in der Client.txt."""
        pfad = context.client_log_path()
        if pfad is None or not api.switch_on(SPLITS):
            return
        alle = runs.refresh(pfad, context.account_name())
        jetzt = runs.current_split(alle)
        if jetzt is None:
            return
        run, teil = jetzt
        if self.split is None:
            self.split = board.ChamberSplit()
        self.split.show_split(runs.chamber_label(teil), teil.seconds,
                              runs.chamber_times(alle, teil.area_id, run.difficulty),
                              api.game_screen(context.parent.screen()))

    def izaro_defeated(self, context: ExtraContext, at: datetime) -> None:
        if self.stopwatch is not None and self.stopwatch.running:
            self.stopwatch.stop(at)
        pfad = context.client_log_path()
        fenster = self._window()
        if pfad is None or fenster is None and not api.switch_on(BOARD):
            return
        alle = runs.refresh(pfad, context.account_name())
        if fenster is not None:
            fenster.show_runs(alle)
        if not api.switch_on(BOARD):
            return
        run = next((r for r in reversed(alle) if r.ended == at), None)
        if run is None:
            return
        if self.board is None:
            self.board = board.LabBoard()
        self.board.show_run(alle, run, api.game_screen(context.parent.screen()))
        # Alle stehen links; die Endzeit steht groß in der Liste, die
        # angehaltene Stoppuhr darunter wäre doppelt, die letzte Kammer-Zeit
        # läge unter der Liste.
        if self.stopwatch is not None:
            self.stopwatch.cancel()
        if self.split is not None:
            self.split.hide()

    def switched(self, context: ExtraContext) -> None:
        if self.stopwatch is not None and not api.switch_on(STOPWATCH):
            self.stopwatch.cancel()

    def close(self) -> None:
        if self.stopwatch is not None:
            self.stopwatch.cancel()
        for fenster in (self.board, self.stopwatch, self.split):
            if fenster is not None:
                fenster.close()
        self.board = self.stopwatch = self.split = None
