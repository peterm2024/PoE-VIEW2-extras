"""Delve: Ausflüge in die Azurite Mine beobachten, mit Ring und Mini-Karte
(ARCHITEKTUR §4.73). Bis PoE-VIEW2 v0.35.0 war es dort eingebaut; Daten
(``delve-…json``) und Einstellungen (``delve/…``) sind dieselben geblieben.
"""

from __future__ import annotations

from PySide6.QtGui import QImage
from PySide6.QtWidgets import QMessageBox
from shiboken6 import isValid

from poe_view.extras import api
from poe_view.extras.api import Extra, ExtraArea, ExtraContext
from pvx_delve.help_text import HELP
from pvx_delve.live import DelveListener
from pvx_delve.reminder import HOTKEY, SWITCH, Reminding
from pvx_delve.trips import AREA_ID

KILLS = "delve/send_kills"

_window = None


def open_window(context: ExtraContext) -> None:
    """Öffnen oder das offene nach vorn holen. Kein zweites: Die Lese-Taste
    kann nur einem gehören."""
    global _window
    if context.client_log_path() is None:
        QMessageBox.information(
            context.parent, "Delve",
            "Your Delve trips are read from Path of Exile's Client.txt, "
            f"{context.client_log_problem()}; the window then fills itself from your game log, "
            "including every trip you made before.")
        return
    if _alive() and _window.isVisible():
        api.show_window(_window, context)
        return
    close_window()
    _window = _build(context)
    api.show_window(_window, context)


def _build(context: ExtraContext):
    from pvx_delve import ocr, trips
    from pvx_delve.mine import MapStore
    from pvx_delve.window import DelveWindow

    konto, speicher = context.account_name, api.settings()

    def laden() -> trips.DelveData:
        # Mit Liga-Lookup: Jeder beendete Ausflug hält seine Liga fest
        # (§trips.refresh), damit frühere Ligen ansehbar bleiben.
        pfad = context.client_log_path()
        return trips.refresh(pfad, konto(), context.league_lookup() if pfad is not None else None)

    def lesen(bild: QImage, ganz: bool) -> ocr.ScreenReading:
        """Läuft im Hintergrund (§window)."""
        return (ocr.read_image if ganz else ocr.read_corner)(bild)

    return DelveWindow(
        laden,
        lambda ablesung: trips.add_reading(konto(), ablesung),
        lambda at, knoten: trips.remove_reading(konto(), at, knoten),
        context.parent,
        # Nur die Ecke oben rechts, außer der Knoten soll mit.
        grab=(lambda ganz: api.grab_game_window(None if ganz else ocr.corner_rect))
        if api.can_read_text() else None,
        read=lesen,
        hotkey=str(speicher.value(HOTKEY, api.LEFT_OF_ONE)),
        save_hotkey=lambda name: api.settings().setValue(HOTKEY, name),
        send_kills=lambda: api.send_kills(),
        kills_on=speicher.value(KILLS, False, type=bool),
        save_kills_on=lambda an: api.settings().setValue(KILLS, an),
        character_level=context.character_level,
        read_supplies=ocr.read_supplies, leads_home=_leads_home,
        keep=lambda bild, fehlt: api.keep_image(bild, fehlt, "delve"),
        league=context.current_league, league_lookup=context.league_lookup,
        level_lookup=context.level_lookup,
        maps=MapStore(konto, context.current_league),
        key_free=lambda: not api.key_wanted(),
        ring_used=REMINDING.ring_used)


def _leads_home(bild: QImage) -> bool:
    from pvx_delve import ocr
    maus = api.cursor_in_game()
    return maus is not None and ocr.leads_home(bild, maus)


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


REMINDING = Reminding(current_window, open_window)


def _close() -> None:
    REMINDING.end()
    close_window()


EXTRA = Extra(
    key="delve",
    title="⛏ Delve",
    tooltip="Your Delve trips from the game log: areas, monster levels, XP and "
            "the Sulphite you spent, with a graph",
    description="⛏ Delve — your trips into the Azurite Mine node by node, the best depth for "
                "your level, and a map of your mine",
    open=open_window,
    close=_close,
    help_html=HELP,
    listener=DelveListener(current_window, REMINDING),
    switches=(SWITCH,),
    area=ExtraArea("the Azurite Mine", AREA_ID),
    window=current_window,
)
