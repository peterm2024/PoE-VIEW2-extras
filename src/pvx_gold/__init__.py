"""Gold: der Goldstand über die Season (ARCHITEKTUR §4.103).

Peter, 2026-12-30: "Hotkey drücken und bei offenen Inventar wird der
Goldstand gelesen - ohn Erinnerung oder sonstwas. ... Je öfter man den Stand
holt, desto genauer wird der Graph."
"""

from __future__ import annotations

from shiboken6 import isValid

from poe_view.extras.api import Extra, ExtraContext, show_window
from pvx_gold.help_text import HELP
from pvx_gold.live import GoldListener

_window = None


def _changed() -> None:
    if _alive():
        _window.refresh()


LISTENER = GoldListener(_changed)


def open_window(context: ExtraContext) -> None:
    """Öffnen oder nach vorn holen, beides mit dem Stand von jetzt."""
    global _window
    LISTENER.watch(context)
    if _alive() and _window.isVisible():
        _window.refresh()
    else:
        from pvx_gold.window import GoldWindow
        close_window()
        _window = GoldWindow(LISTENER, context.account_name, context.current_league,
                             context.parent)
    show_window(_window, context)


def _alive() -> bool:
    return _window is not None and isValid(_window)


def close_window() -> None:
    global _window
    if _alive():
        _window.close()
        _window.deleteLater()
    _window = None


def close() -> None:
    """Ausgeschaltet oder Programmende: Auch die Taste ist dann frei."""
    LISTENER.stop()
    close_window()


def current_window():
    return _window if _alive() else None


EXTRA = Extra(
    key="gold",
    title="🪙 Gold",
    tooltip="Your gold over the season, read from your inventory whenever you press the hotkey",
    description="🪙 Gold — your gold over the season as a graph, one point for every time you "
                "press the hotkey with your inventory open",
    open=open_window,
    close=close,
    help_html=HELP,
    listener=LISTENER,
    wants_key=LISTENER.wants_key,
    window=current_window,
)
