"""Was im Lager liegt, vom Fenster "Prepare Shipment" gelesen (§4.98).

Peter, 2026-12-27: "Ja bitte, bau das Lesen des Lagers ein". Das Fenster nennt
rechts je Ware, wie viel da ist, was schon an Bord liegt, eingeschlossen.
Die Reihenfolge ist fest: fünf Erze, fünf Barren, fünf Früchte, Dust, auch was
fehlt, steht mit 0 da. Ein
Tastendruck, ein Bild, wie bei den Arbeitern; ohne Windows' Texterkennung,
das Fenster steht immer an derselben Stelle.
"""

from __future__ import annotations

import logging
from datetime import datetime
from typing import NamedTuple

from PySide6.QtCore import QRect
from PySide6.QtGui import QImage

from pvx_kingsmarch import paper
from pvx_kingsmarch import recruits as r
from pvx_kingsmarch.shared import league_file
from pvx_kingsmarch.shipping import ROWS, Stock

log = logging.getLogger(__name__)

_DATEI = "kingsmarch-stock"
# Bei 1440 Bildzeilen, vom linken Rand aus: Das Fenster hängt an der Liste der
# Schiffe, und die steht links.
_ZEILE_0, _ZEILE = 327, 35.25       # Mitte der ersten Zeile, Abstand
_ANZAHL = len(ROWS) + 1             # und der Dust
_FELD = (1086, 104, 21)             # x, Breite, Höhe
_FENSTER = (690, 190, 540, 760)
_HINWEIS = (1236, 124, 470, 112)    # rechts daneben, dort ist nur Meer
_MINDESTENS = 12                    # so viele Zahlen, sonst ist es ein anderes Fenster


class Found(NamedTuple):
    stock: Stock
    complete: bool
    box: QRect                      # das Fenster des Spiels, in Bildpixeln
    note: QRect


def _feld(zeile: int) -> QRect:
    x, breite, hoehe = _FELD
    return QRect(x, round(_ZEILE_0 + zeile * _ZEILE) - hoehe // 2, breite, hoehe)


def read_stock(bild: QImage, jetzt: datetime | None = None) -> Found | None:
    """``None``, wenn "Prepare Shipment" nicht offen ist."""
    faktor = bild.height() / r.HEIGHT
    g = r.grey(bild)
    fehlt = 0
    for k in range(_ANZAHL):                # meist ist das Fenster gar nicht offen
        fehlt += not paper.may_be_number(g, _feld(k))
        if fehlt > _ANZAHL - _MINDESTENS:
            return None
    zahlen = [int(t) if (t := paper.digits(g, _feld(k))) else None for k in range(_ANZAHL)]
    if zahlen.count(None) > _ANZAHL - _MINDESTENS:
        return None

    def platz(ort: tuple[int, int, int, int]) -> QRect:
        return QRect(*(round(v * faktor) for v in ort))
    return Found(Stock(jetzt or datetime.now(), tuple(zahlen[:-1]), zahlen[-1]),
                 None not in zahlen[:-1], platz(_FENSTER), platz(_HINWEIS))


def note_place(bild: QImage) -> QRect:
    """Wo das Schild mit den Aufträgen steht, auch ohne offenes Lager."""
    f = bild.height() / r.HEIGHT
    return QRect(*(round(v * f) for v in _HINWEIS))


def load(konto: str, liga: str) -> Stock | None:
    """Der zuletzt gelesene Stand."""
    d = league_file.load(_DATEI, konto, liga)
    try:
        if not d:
            return None
        zahlen = tuple(None if z is None else int(z) for z in d["counts"])
        return Stock(datetime.fromisoformat(d["read"]), zahlen, d["dust"]) if len(zahlen) == len(ROWS) else None
    except (KeyError, TypeError, ValueError):
        log.exception("Kingsmarch: Lager von %s nicht gelesen", liga)
        return None


def put(konto: str, liga: str, stand: Stock) -> bool:
    return league_file.put(_DATEI, konto, liga, {
        "read": stand.read.isoformat(timespec="seconds"), "counts": list(stand.counts), "dust": stand.dust})
