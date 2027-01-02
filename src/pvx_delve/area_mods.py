"""Die Modifikatoren des Gebiets unter der Maus, unten links auf der Karte.

Peter, 2027-01-02: "Da haben wir ja auch manchmal verschiedene Modifikatoren,
gute und schlechte, die könnten wir neben den Flares anzeigen". Sie stehen in
einem Kasten an der linken unteren Ecke der Karte, blau und linksbündig unter
dem Namen des Gebiets, die letzte Zeile immer auf derselben Höhe. Nur ein
Hinweis: Auf den Ring hat er keinen Einfluss.
"""

from __future__ import annotations

import re
from collections import Counter

from PySide6.QtCore import QRect
from PySide6.QtGui import QImage

from poe_view.extras.api import Recognizer, Word, scaled

# Gemessen bei 1440 Zeilen von der Mitte der Karte aus: Anfang der Zeilen,
# Mitte der letzten, Abstand. Links davon stehen Leben und Mana.
_HOEHE = 1440
_LINKS, _LETZTE, _ZEILE = -686, 1157, 23
# Neun Zeilen (der echte Höchststand ist unbekannt, gesehen: drei), so breit
# wie die längste ("… which increase Damage taken by 20%").
_KASTEN = (-692, 950, 780, 222)
# An allen 82 Zeilen, die es gibt (RePoE, 2027-01-02), in der Schrift des Spiels
# gesetzt: bei 1440 Zeilen fehlt einer die Zahl, bei 1080 drei bis vier, keine
# fehlt ganz. Mit 1, 1,5 und 2 waren es doppelt so viele.
_SKALEN = (1.5, 2, 3)
_MIN_BLAU = 0.04                 # Anteil der Schriftfarbe an der Fläche eines Worts


def read_area_mods(bild: QImage, mitte: float, erkennen: Recognizer) -> tuple[str, ...]:
    """Von oben nach unten, leer ohne Modifikatoren. ``mitte``: wo die Mitte
    der Karte im Bild liegt (§ocr.chart_middle)."""
    faktor = bild.height() / _HOEHE
    x, y, b, h = _KASTEN
    kasten = bild.copy(QRect(round(mitte + x * faktor), round(y * faktor),
                             round(b * faktor), round(h * faktor)))
    # Ohne blaue Schrift am Anfang der letzten Zeile gibt es keine: So kostet
    # es in den meisten Gebieten nichts.
    if not _blau(kasten, Word("", _LINKS - x, _LETZTE - y - 9, 90, 18), faktor):
        return ()
    lesungen: list[list[Word]] = []
    for skala in _SKALEN:
        woerter = [Word(w.text, *(wert / skala for wert in w[1:]))
                   for w in erkennen(scaled(kasten, skala / faktor))]
        lesungen.append([w for w in woerter if _blau(kasten, w, faktor)])
        # Die dritte, langsamste Größe nur, wenn die ersten zwei sich nicht
        # einig sind: meist 40 statt 75 ms.
        if len(lesungen) == 2 and _zeilen(lesungen[:1]) == _zeilen(lesungen[1:]):
            break
    return _zeilen(lesungen)


def _zeilen(lesungen: list[list[Word]]) -> tuple[str, ...]:
    """Von unten nach oben gesucht, bis eine Zeile fehlt: So kommt nichts
    dazu, was darüber auf der Karte liegt."""
    zeilen: list[str] = []
    hoehe = _LETZTE - _KASTEN[1]
    while text := _zeile(lesungen, hoehe):
        zeilen.append(text)
        hoehe -= _ZEILE
    return tuple(reversed(zeilen))


def _zeile(lesungen: list[list[Word]], hoehe: float) -> str:
    """Die Zeile auf dieser Höhe, wie die meisten Größen sie lesen. Eine mit
    Zahl geht vor: Die Erkennung verliert Zahlen, sie erfindet keine. Ging die
    am Anfang überall verloren, lieber der Rest als nichts."""
    links = _LINKS - _KASTEN[0]
    ganz, rest = [], []
    for woerter in lesungen:
        zeile = sorted((w for w in woerter if abs(w.y + w.h / 2 - hoehe) < _ZEILE * 0.45),
                       key=lambda w: w.x)
        if zeile and zeile[0].x - links < _ZEILE * 3:
            (ganz if zeile[0].x - links < _ZEILE / 2 else rest).append(
                _lesbar(" ".join(w.text for w in zeile)))
    stimmen = Counter(ganz or rest)
    return max(stimmen, key=lambda t: (any(z.isdigit() for z in t), stimmen[t], len(t)), default="")


def _lesbar(text: str) -> str:
    """Aus Kapitälchen ein Satz. Ein "%" kommt oft als "96" an, ein "+" als 4,
    am Ende hängt manchmal ein Fleck vom Rand des Kastens."""
    text = re.sub(r"(?<=\d)(96|0/0|o/o)(?= )", "%", text.lower())
    text = re.sub(r"^\*|\b4(?=\d\d% )", "+", text).rstrip(" .,'-|")
    return text[:1].upper() + text[1:]


def _blau(bild: QImage, w: Word, faktor: float) -> bool:
    """Ob das Wort in der Farbe der Modifikatoren geschrieben ist (#8888ff).
    Der Name des Gebiets ist golden, ein Tooltip darüber weiß oder grau."""
    x, y, b, h = (int(wert * faktor) for wert in w[1:])
    teil = bild.copy(QRect(x, y, b + 1, h + 1))
    teil = teil.convertToFormat(QImage.Format.Format_RGB32)     # im Speicher BGRX
    roh = bytes(teil.constBits())
    treffer = sum(b - r > 60 and abs(r - g) < 30 and r > 60
                  for b, g, r in zip(roh[::4], roh[1::4], roh[2::4]))
    return treffer >= _MIN_BLAU * len(roh) / 4


# Was Beute bringt, an den Wörtern erkannt statt an einer Liste: Die änderte
# sich mit jeder Season. Alles andere macht die Monster stärker.
_GUT = re.compile(r"rarity|quantity|pack size|(magic|rare) monsters|\bdrops? |\bcontains? "
                  r"|\bchests?\b|\brarer\b|extra packs|fractured walls|beyond"
                  r"|(reduced|less) sulphite")


def brings_loot(mod: str) -> bool:
    return _GUT.search(mod.lower()) is not None
