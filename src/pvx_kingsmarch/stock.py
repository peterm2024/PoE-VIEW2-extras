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

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QImage

from poe_view.extras import api
from pvx_kingsmarch import league_file
from pvx_kingsmarch import recruits as r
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
# Anteil an der Helligkeit des Papiers in derselben Spalte: Nach rechts unten
# wird es halb so hell, feste Schwellen lasen dort nichts mehr.
_SCHWELLEN, _EINIG = (0.6, 0.65, 0.7), 2
_MINDESTENS = 12                    # so viele Zahlen, sonst ist es ein anderes Fenster


class Found(NamedTuple):
    stock: Stock
    complete: bool
    box: QRect                      # das Fenster des Spiels, in Bildpixeln
    note: QRect


def _zahl_bei(g: r._Grau, y: int, schwelle: float) -> int | None:
    x, breite, hoehe = _FELD
    oben = y - hoehe // 2
    feld = [[g(x + i, oben + j) for i in range(breite)] for j in range(hoehe)]
    hell = [max(spalte) for spalte in zip(*feld)]
    text = ""
    for fleck in sorted(api.blobs([[int(p < schwelle * h) for p, h in zip(zeile, hell)]
                                   for zeile in feld]), key=lambda f: min(p[0] for p in f)):
        xs, ys = [p[0] for p in fleck], [p[1] for p in fleck]
        w, h = max(xs) - min(xs) + 1, max(ys) - min(ys) + 1
        if h < 5:
            continue
        zeichen = [[0] * w for _ in range(h)]
        for px, py in fleck:
            zeichen[py - min(ys)][px - min(xs)] = 1
        # Niedriger ist nur ein Bruchstück, und am linken Rand fehlt vielleicht etwas.
        ziffer = api.digit(zeichen) if h >= 10 and min(xs) > 0 else None
        if ziffer is None or ziffer == "1" and h > r._EINS_HOECHSTENS:
            return None
        text += ziffer
    return int(text) if text else None


def _zahl(g: r._Grau, y: int) -> int | None:
    zahlen = [z for s in _SCHWELLEN if (z := _zahl_bei(g, y, s)) is not None]
    return zahlen[0] if len(zahlen) >= _EINIG and len(set(zahlen)) == 1 else None


def read_stock(bild: QImage, jetzt: datetime | None = None) -> Found | None:
    """``None``, wenn "Prepare Shipment" nicht offen ist."""
    faktor = bild.height() / r.HEIGHT
    if bild.height() != r.HEIGHT:
        bild = bild.scaledToHeight(r.HEIGHT, Qt.TransformationMode.SmoothTransformation)
    g = r._Grau(bild)
    zahlen = [_zahl(g, round(_ZEILE_0 + k * _ZEILE)) for k in range(_ANZAHL)]
    if sum(z is not None for z in zahlen) < _MINDESTENS:
        return None

    def platz(ort: tuple[int, int, int, int]) -> QRect:
        return QRect(*(round(v * faktor) for v in ort))
    return Found(Stock(jetzt or datetime.now(), tuple(zahlen[:-1]), zahlen[-1]),
                 None not in zahlen[:-1], platz(_FENSTER), platz(_HINWEIS))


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
