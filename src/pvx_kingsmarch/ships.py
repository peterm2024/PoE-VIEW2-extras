"""Welche Schiffe unterwegs sind: Hafen, Ladung und Restzeit von den Karten
links im Harbour lesen (§4.99).

Peter, 2026-12-27: "Ja bitte, bau das so". Ein Tastendruck trägt die Fahrten
ein, "Sent" muss niemand mehr drücken. Hafen und Zustand liest die
Texterkennung von Windows, Mengen und Restzeit der eigene Ziffernleser, die
Waren verraten ihre Farben.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import NamedTuple

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QImage

from poe_view.extras import api
from pvx_kingsmarch import paper
from pvx_kingsmarch import recruits as r
from pvx_kingsmarch.goods_patterns import GOODS_PATTERNS
from pvx_kingsmarch.ports import _wort
from pvx_kingsmarch.shipping import PORTS, ROWS

log = logging.getLogger(__name__)

SHIPS = 3
# Bei 1440 Bildzeilen, gemessen an der ersten Karte; die nächste 333 tiefer.
_KARTEN = (90, 57, 535, 975)
_ABSTAND = 333
_ZUSTAND_AB, _ZUSTAND = 505, 73         # x hinter "Ship Status:" (rechtsbündig), Mitte der Zeile
_HAFEN = (105, 262, 342)                # x von, bis, Mitte der Zeile
_ZEIT = (290, 331, 80, 24)                  # der Rahmen beginnt bei 374
_LADUNG = ((379, 412, 74), (490, 524, 74))      # je Spalte: x des Symbols, der Zahl, deren Breite
_LADUNG_Y = (134, 314)
_SYMBOL_UEBER = 12                      # Oberkante des Symbols über der der Ziffern
_FENSTER = (90, 57, 575, 975)
_HINWEIS = (1236, 244, 470, 112)
AT_SEA, DOCKED, RETURNED = "At Sea", "Docked", "Returned"       # zuletzt: zurück und noch voll
# Farbfelder eines Symbols: 7 × 7 zu je 4 Pixeln. Die richtige Ware wich auf den
# Schiffen um höchstens 3,5 ab, die nächste um mindestens 5,6.
_N, _K, _RAND = 7, 4, 3
_HOECHSTENS, _VORSPRUNG = 4.8, 1.5


class Ship(NamedTuple):
    slot: int                                   # 0 = oberste Karte
    port: str
    due: datetime | None                        # None = Restzeit nicht zu lesen
    load: tuple[tuple[str, str, int | None], ...]       # Ware, Form (§shipping.Row), Stück

    @property
    def goods(self) -> tuple[str, ...]:
        return tuple(dict.fromkeys(gut for gut, _form, _zahl in self.load))


class Found(NamedTuple):
    ships: tuple[Ship, ...]                     # nur die unterwegs
    unclear: tuple[int, ...]                    # unterwegs, aber nicht ganz zu lesen
    box: QRect
    note: QRect
    free: int = 0                               # liegen im Hafen und könnten auslaufen

    @property
    def complete(self) -> bool:
        return not self.unclear and all(s.due and None not in [z for _g, _f, z in s.load] for s in self.ships)


class Colours:
    def __init__(self, bild: QImage) -> None:
        self.breite, self.hoehe = bild.width(), bild.height()
        farbig = bild.convertToFormat(QImage.Format.Format_RGB888)
        self._zeile, self._roh = farbig.bytesPerLine(), bytes(farbig.constBits())

    def vector(self, x: int, y: int) -> list[float]:
        """Je Feld Rot minus Grün und Grün minus Blau. Papier ist grau und zählt
        so nichts, egal wie hell es ist."""
        werte = []
        for j in range(_N):
            for i in range(_N):
                rot = gruen = blau = 0
                for b in range(_K):
                    ab = (y + _RAND + j * _K + b) * self._zeile + 3 * (x + _RAND + i * _K)
                    teil = self._roh[ab:ab + 3 * _K]
                    rot, gruen, blau = rot + sum(teil[::3]), gruen + sum(teil[1::3]), blau + sum(teil[2::3])
                werte += [(rot - gruen) / _K ** 2, (gruen - blau) / _K ** 2]
        return werte


_VORLAGEN = [[int(m[i:i + 2], 16) - 128 for i in range(0, len(m), 2)] for m in GOODS_PATTERNS]


def good_at(farben: Colours, x: int, y: int) -> int | None:
    """Nummer der Zeile in "Prepare Shipment", ``len(ROWS)`` = Dust."""
    nahe = [farben.vector(x + dx, y + dy) for dx in range(-2, 3) for dy in range(-2, 3)]
    rang = sorted((min(sum(abs(p - q) for p, q in zip(v, vorlage)) / len(vorlage) for v in nahe), k)
                  for k, vorlage in enumerate(_VORLAGEN))
    return rang[0][1] if rang[0][0] <= _HOECHSTENS and rang[1][0] - rang[0][0] >= _VORSPRUNG else None


def _zeilen(g: r._Grau, x: int, breite: int, von: int, bis: int) -> list[tuple[int, int]]:
    """Wo in der Spalte Zahlen stehen: (Oberkante, Höhe). Wie weit die Zeilen
    auseinander liegen, zeigte noch kein Bild, deshalb gesucht statt gerechnet."""
    aus, anfang = [], None
    for y in range(von, bis + 1):
        helle = [g(x + i, y) for i in range(breite)]
        tinte = y < bis and min(helle) < 0.55 * max(helle)
        if tinte and anfang is None:
            anfang = y
        elif not tinte and anfang is not None:
            if 10 <= y - anfang <= 18:
                aus.append((anfang, y - anfang))
            anfang = None
    return aus


def _ladung(g: r._Grau, farben: Colours, dy: int) -> list[tuple[str, str, int | None]] | None:
    """``None``, wenn eine Ware nicht zu erkennen ist."""
    gefunden = []
    for spalte, (sx, zx, breite) in enumerate(_LADUNG):
        for oben, hoch in _zeilen(g, zx, breite, _LADUNG_Y[0] + dy, _LADUNG_Y[1] + dy):
            nummer = good_at(farben, sx, oben - _SYMBOL_UEBER)
            if nummer is None:
                return None
            if nummer < len(ROWS):              # Dust sagt nichts über den Hafen
                text = paper.digits(g, QRect(zx, oben - 3, breite, hoch + 6))
                gefunden.append((oben // 10, spalte, ROWS[nummer], int(text) if text else None))
    return [(zeile.good, zeile.form, zahl) for _y, _s, zeile, zahl in sorted(gefunden, key=lambda f: f[:2])]


def note(gefunden: Found) -> str:
    zeilen = [f"⛵ <b>{s.port}</b>, " + (f"back at {s.due:%H:%M}" if s.due else "time not readable")
              for s in gefunden.ships]
    if gefunden.unclear:
        zeilen.append(f"{len(gefunden.unclear)} not readable")
    return "<br>".join(zeilen)


def read_ships(bild: QImage, erkennen: api.Recognizer | None = None,
               jetzt: datetime | None = None) -> Found | None:
    """``None``, wenn das Harbour nicht offen oder keine Texterkennung da ist."""
    if erkennen is None:
        if not api.can_read_text():
            return None
        erkennen = api.recognize
    jetzt = jetzt or datetime.now()
    quelle, faktor = bild, bild.height() / r.HEIGHT
    if bild.height() != r.HEIGHT:
        bild = bild.scaledToHeight(r.HEIGHT, Qt.TransformationMode.SmoothTransformation)
    try:
        woerter = [w._replace(x=w.x + _KARTEN[0], y=w.y + _KARTEN[1] + w.h / 2)
                   for w in erkennen(bild.copy(*_KARTEN))]
    except Exception:  # noqa: BLE001 — Windows' Texterkennung wirft vieles
        log.exception("Kingsmarch: Texterkennung")
        return None

    def wort(von: float, bis: float, mitte: float, moegliche: tuple[str, ...]) -> str:
        return _wort(" ".join(w.text for w in sorted(woerter, key=lambda w: w.x)
                              if von <= w.x <= bis and abs(w.y - mitte) <= 14), moegliche)

    def zustand_von(k: int) -> str:
        # Das Ende geht oft verloren: "Docke", "Doc", "At Se", "At".
        anfang = [w.text.casefold()[:2] for w in woerter
                  if w.x >= _ZUSTAND_AB and abs(w.y - _ZUSTAND - k * _ABSTAND) <= 14]
        return next((z for z in (AT_SEA, DOCKED, RETURNED) if z.casefold()[:2] in anfang), "")
    zustand = [zustand_von(k) for k in range(SHIPS)]
    if not any(zustand):
        return None
    g, farben = r._Grau(bild, quelle), Colours(bild)
    schiffe, unklar = [], []
    for k in range(SHIPS):
        if zustand[k] in (DOCKED, RETURNED):
            continue
        dy = k * _ABSTAND
        hafen = wort(_HAFEN[0], _HAFEN[1], _HAFEN[2] + dy, PORTS)
        x, y, breite, hoehe = _ZEIT
        zeit = paper.digits(g, QRect(x, y + dy, breite, hoehe))
        ladung = _ladung(g, farben, dy)
        if not zustand[k] or not hafen or not ladung:
            unklar.append(k)
            continue
        due = None
        if len(zeit) == 6 and zeit[2] < "6" and zeit[4] < "6":
            rest = timedelta(hours=int(zeit[:2]), minutes=int(zeit[2:4]), seconds=int(zeit[4:]))
            due = (jetzt + rest).replace(microsecond=0)
        schiffe.append(Ship(k, hafen, due, tuple(ladung)))

    def platz(ort: tuple[int, int, int, int]) -> QRect:
        return QRect(*(round(v * faktor) for v in ort))
    return Found(tuple(schiffe), tuple(unklar), platz(_FENSTER), platz(_HINWEIS),
                 sum(z in (DOCKED, RETURNED) for z in zustand))
