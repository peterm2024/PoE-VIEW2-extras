"""Bucket list: was man sich für die Liga vornimmt, als Baum zum Abhaken
(ARCHITEKTUR §4.105).

Peter, 2027-01-01: "Ich hatte vor kurzem die Idee einer Bucket-List: Eine
Liste mit Dingen die man sich vornimmt ... Ich glaube das lässt sich evtl mit
einem TreeView ganz gut verwirklichen."
"""

from __future__ import annotations

from shiboken6 import isValid

from poe_view.extras.api import Extra, ExtraContext, show_window
from pvx_bucket_list.help_text import HELP

_window = None


def open_window(context: ExtraContext) -> None:
    """Öffnen oder nach vorn holen."""
    global _window
    if _alive() and _window.isVisible():
        _window.refresh()
    else:
        from pvx_bucket_list.window import BucketWindow
        close_window()
        _window = BucketWindow(context.account_name, context.current_league, context.leagues,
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


def current_window():
    return _window if _alive() else None


EXTRA = Extra(
    key="bucket_list",
    title="🎯 Bucket list",
    tooltip="What you want to do in this league, as a list with sub-goals to tick off",
    description="🎯 Bucket list — what you want to do in this league, as a list with "
                "sub-goals to tick off, with colours and notes",
    open=open_window,
    close=close_window,
    help_html=HELP,
    window=current_window,
)
