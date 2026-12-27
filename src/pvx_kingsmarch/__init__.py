"""Kingsmarch (ARCHITEKTUR §4.82).

Peter, 2026-12-21: "für Kingsmarch benötige ich unbedingt ein Tool";
2026-12-26: "fang mit dem Dust-Wert an. Lass uns Kingsmarch gemeinsam
erforschen". Vier Reiter: Was bringen meine Uniques bei Rog an
Thaumaturgic Dust, und was kostet mich das? Welcher Arbeiter bei Raulf ist
seinen Lohn wert (§4.84), welche habe ich (§4.85)? Und welche Ware bringt in
welchem Hafen was (§4.94)?
"""

from __future__ import annotations

from shiboken6 import isValid

from poe_view.extras.api import Extra, ExtraArea, ExtraContext, show_window
from pvx_kingsmarch.help_text import HELP
from pvx_kingsmarch.live import KingsmarchListener
from pvx_kingsmarch.visit import AREA

_window = None


def _visit_changed() -> None:
    if _alive():
        _window.shipping.visit_changed()


def _ship_back() -> None:
    if _alive():
        _window.shipping.refresh()


listener = KingsmarchListener(_visit_changed, _ship_back)


def open_window(context: ExtraContext) -> None:
    """Öffnen oder nach vorn holen, beides mit dem Stand von jetzt."""
    global _window
    listener.clock.watch(context)
    if _alive() and _window.isVisible():
        _window.refresh()
        show_window(_window, context)
        return
    from pvx_kingsmarch.window import DustWindow
    close_window()
    _window = DustWindow(context.league_items, context.price_index, context.current_league,
                         context.leagues, context.is_legacy, context.parent, context.current_area,
                         context.account_name, listener.visit)
    if context.current_area() == AREA:
        context.request_items()         # der Stand, mit dem später verglichen wird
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
    """Ausgeschaltet oder Programmende: Auch die Uhr steht dann."""
    listener.clock.stop()
    close_window()


def current_window():
    return _window if _alive() else None


def wants_key() -> bool:
    """Ob die Lese-Taste gerade Raulfs Liste gehört, nicht dem Delve-Ring."""
    return _alive() and _window.recruits.wants_key()


EXTRA = Extra(
    key="kingsmarch",
    title="⚓ Kingsmarch",
    tooltip="How much Thaumaturgic Dust your uniques are worth at Rog in Kingsmarch, "
            "which of Raulf's workers are worth their wage, and orders for your ships",
    description="⚓ Kingsmarch — how much Thaumaturgic Dust each of your uniques gives "
                "when disenchanted, next to its price, which recruits are worth their wage, "
                "and orders for your ships to find out what each port gives",
    open=open_window,
    close=close,
    help_html=HELP,
    wants_key=wants_key,
    listener=listener,
    area=ExtraArea("Kingsmarch", AREA),
    window=current_window,
)
