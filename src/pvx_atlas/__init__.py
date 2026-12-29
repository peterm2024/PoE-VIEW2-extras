"""Atlas als Bild: jede Karte des Atlas an ihrer Stelle, mit Linien, Stand
und Stufe, dazu die Sonderknoten — je Liga, auch für frühere Seasons
(ARCHITEKTUR §4.80).

Peter, 2026-12-23: "danach als neues Modul den Atlas in einem eigenen
Release"; 2026-12-25 zum Entwurf: "Entwurf passt", Sonderknoten "auch
mitnhemen", "Ja, Seasons aufheben". Die Atlas-Spalte der Zonen-Tabelle bleibt,
wo sie ist; beide lesen dieselben Punkte (§services.atlas.remembered_points).
"""

from __future__ import annotations

from PySide6.QtWidgets import QMessageBox
from shiboken6 import isValid

from poe_view.extras.api import (Extra, ExtraArea, ExtraContext, ExtraListener, ZoneChange,
                                 is_rest_area, show_window)
from pvx_atlas.help_text import HELP
from pvx_atlas.model import CurrentMap

_window = None
_running = CurrentMap()


class AtlasListener(ExtraListener):
    def zone_changed(self, context: ExtraContext, zone: ZoneChange) -> None:
        _running.entered(zone.name, zone.area_id, is_rest_area(zone.area_id, zone.level))
        if _alive() and _window.isVisible():
            _window.refresh_soon()


def _current_map(context: ExtraContext, zeilen: list) -> str:
    """Startet PoE-VIEW2 erst in der Karte, kam noch kein Zonenwechsel an:
    Dann nennt die Kennung des Gebiets die Zeile der Zonen-Tabelle."""
    gebiet = context.current_area().lower()
    if not _running.name and gebiet:
        for zeile in zeilen:
            if zeile.area_id.lower() == gebiet:
                _running.entered(zeile.name, zeile.area_id, is_rest_area(zeile.area_id))
                break
    return _running.name


def no_log_text(context: ExtraContext) -> str:
    return ("Your atlas is read from Path of Exile's Client.txt, where every atlas "
            f"point appears, {context.client_log_problem()}; the atlas then fills "
            "itself from your game log, including every point you got before.")


def _laden(context: ExtraContext) -> tuple[list, list | None]:
    """(Punkte, Zonen-Zeilen). Erst die Zeilen: Sie frischen dabei die
    gespeicherten Punkte auf."""
    zeilen = context.zone_records()
    return context.atlas_points(), zeilen


def open_window(context: ExtraContext) -> None:
    global _window
    if context.client_log_path() is None:
        if context.quiet:
            return
        QMessageBox.information(context.parent, "Atlas", no_log_text(context))
        return
    if _alive() and _window.isVisible():
        _window.refresh()
        show_window(_window, context)
        return
    from pvx_atlas.window import AtlasWindow
    close_window()
    _window = AtlasWindow(lambda: _laden(context),
                          current_league=context.current_league,
                          character_level=context.character_level,
                          current_map=lambda zeilen: _current_map(context, zeilen),
                          parent=context.parent)
    show_window(_window, context)


def _alive() -> bool:
    return _window is not None and isValid(_window)


def close_window() -> None:
    global _window
    if _alive():
        _window.close()
        _window.deleteLater()
    _window = None


def current_window():
    return _window if _alive() else None


EXTRA = Extra(
    key="atlas",
    title="🧭 Atlas",
    tooltip="Your atlas as a picture: which maps are done, which you entered without "
            "a point, which are still open",
    description="🧭 Atlas — every map at its place, done or open, per league",
    open=open_window,
    close=close_window,
    help_html=HELP,
    listener=AtlasListener(),
    # Bei der ersten Karte (Peter, 2026-12-29), nicht im Hideout: Dort ist man
    # auch zum Handeln. Nebengebiete einer Karte gehören dazu.
    area=ExtraArea("a map", lambda area_id: area_id.startswith("mapworlds"),
                   includes=lambda area_id: area_id.startswith("map")),
    window=current_window,
)
