"""Die Zahlen im Tooltip der Subterranean Chart und der Vorrat daneben, mit
der Ziffernerkennung von PoE-VIEW2 (``services/digits``) gelesen.

Die Windows-Texterkennung (``ocr``) las "Monster Level: 77" am 2026-12-20 als
97, 97, 77 und gar nicht, "Depth: 38" als 8 oder 37. Peters Einwand
(2026-12-21): "Wir haben einen festen Bereich, die Zahlen bestehen immer aus
dem selben Font, die Position der Zahlen zum Tooltip Ursprung ändert sich
nicht." Die Stellen stehen deshalb hier fest, von der "Depth:"-Zeile aus in
Vielfachen der Zeilenhöhe, damit es nicht an 2560x1440 hängt.

Die Beschriftungen sind grau, die Zahlen weiß, die Kostenzeile gold. Gelbe
Wege der Karte scheinen durch den halb durchsichtigen Tooltip; sie haben
kaum Blau.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QImage

from poe_view.extras.api import blobs, digit, mask, read_number
from pvx_delve.shared.number_reading import read_blob

if TYPE_CHECKING:
    from pvx_delve.ocr import Tooltip

# Der Vorrat auf der Karte, bei 1440 Bildzeilen: Ziffern sind 12 bis 14
# Pixel hoch, der Schrägstrich 19, zwischen zwei Zeichen liegen höchstens 7
# (in "4.956" steht dort der Punkt). Gemessen an Peters Bildern vom
# 2026-12-24 und 2026-12-26.
_VORRAT_ZEICHEN = 8          # niedriger: Punkt, Reste
_VORRAT_STRICH = 17          # höher: der Schrägstrich
_VORRAT_LUECKE = 11


def read_supply(bild: QImage, faktor: float) -> str | None:
    """"4956" oder "11/12" aus dem Ausschnitt EINER Vorratszeile. Dort steht
    sonst nichts Weißes; was nicht als Zeichen dieser Zahl durchgeht, macht
    sie deshalb ungültig, statt übergangen zu werden wie in ``glyphs``."""
    teile = []
    for fleck in blobs(mask(bild, bild.rect())):
        xs, ys = [p[0] for p in fleck], [p[1] for p in fleck]
        if max(ys) - min(ys) + 1 >= _VORRAT_ZEICHEN * faktor:
            teile.append((min(xs), max(xs), min(ys), max(ys), fleck))
    teile.sort(key=lambda t: t[0])
    if not teile or teile[0][0] == 0:
        return None                 # am Rand angeschnitten
    if any(b[0] - a[1] > _VORRAT_LUECKE * faktor for a, b in zip(teile, teile[1:])):
        return None
    text = ""
    for x0, x1, y0, y1, fleck in teile:
        if y1 - y0 + 1 > _VORRAT_STRICH * faktor:
            text += "/"
            continue
        g = [[0] * (x1 - x0 + 1) for _ in range(y1 - y0 + 1)]
        for x, y in fleck:
            g[y - y0][x - x0] = 1
        ziffer = digit(g)
        if ziffer is None:
            return None
        text += ziffer
    return text


# Die Zahl neben einer Sulphite-Säule, bei 1440 Bildzeilen; gelesen wird sie
# doppelt so fein. An 28 Bildern in drei Auflösungen (2026-12-31) waren 170 und
# mehr bei 1080 Zeilen zu streng, 130 las fast jede.
_SAEULE_SCHWELLEN = (130, 120, 140, 110, 150, 100)
_SAEULE_ZIFFER = (9, 17)     # Höhe von, bis
_SAEULE_LUECKE = 8           # zwischen zwei Ziffern
_SAEULE_PUNKT = 14           # wenn dazwischen der Tausenderpunkt steht


def read_gauge(teil: QImage, faktor: float) -> int | None:
    """Die eine weiße Zahl neben der Säule, wenn zwei Schwellen sie gleich lesen.
    "I", "II" und "III" sind Knoten der Karte, keine Zahlen; eine Zahl nur aus
    Einsen gilt deshalb auch nicht."""
    gross = teil.scaled(round(teil.width() * 2 / faktor), round(teil.height() * 2 / faktor),
                        Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation
                        ).convertToFormat(QImage.Format.Format_RGB32)
    roh, zeile = bytes(gross.constBits()), gross.bytesPerLine()     # im Speicher BGRX
    hell = [[min(roh[i:i + 3]) for i in range(y * zeile, y * zeile + 4 * gross.width(), 4)]
            for y in range(gross.height())]
    gelesen: set[int] = set()
    leer = 0
    for schwelle in _SAEULE_SCHWELLEN:
        zahlen = _reihen(blobs([[h > schwelle for h in z] for z in hell]))
        leer += not zahlen
        if leer == 2:               # da steht keine, meist ist die Mine gar nicht offen
            return None
        if len(zahlen) == 1 and zahlen[0] is not None:
            if zahlen[0] in gelesen:
                return zahlen[0]
            gelesen.add(zahlen[0])
    return None


def _reihen(flecken: list[list[tuple[int, int]]]) -> list[int | None]:
    """Jede Reihe von Ziffern auf einer Grundlinie, ``None``, wenn eine davon zweifelt.
    Höchstens zwei, dann steht dort keine einzelne Zahl: Ist die Mine nicht offen, sind es
    Hunderte Flecken, und alle zu lesen dauerte bis zu 14 s."""
    ziffern, punkte, reste = [], [], []
    for fleck in flecken:
        xs, ys = [p[0] for p in fleck], [p[1] for p in fleck]
        ort = (min(xs), max(xs), max(ys))
        hoch = max(ys) - min(ys) + 1
        if 2 * _SAEULE_ZIFFER[0] <= hoch <= 2 * _SAEULE_ZIFFER[1] and ort[1] - ort[0] <= 90:
            ziffern.append((*ort, fleck))
        elif hoch <= 8 and ort[1] - ort[0] <= 8:
            punkte.append(ort)
        else:
            reste.append((ort[0], ort[1], min(ys), ort[2]))
    reihen: list[list] = []
    for z in sorted(ziffern, key=lambda t: t[0]):
        for reihe in reihen:
            davor = reihe[-1]
            punkt = any(davor[1] < x0 and x1 < z[0] and abs(y - z[2]) <= 5 for x0, x1, y in punkte)
            if (abs(z[2] - davor[2]) <= 5
                    and 0 < z[0] - davor[1] <= 2 * (_SAEULE_PUNKT if punkt else _SAEULE_LUECKE)):
                reihe.append(z)
                break
        else:
            reihen.append([z])
    zahlen = []
    for reihe in reihen:
        if len(zahlen) == 2:
            break
        # Daneben ein Bruchstück einer Ziffer: Aus 7.303 blieb sonst die 0 übrig.
        von, bis = reihe[0][0] - 2 * _SAEULE_PUNKT, reihe[-1][1] + 2 * _SAEULE_PUNKT
        unten = reihe[0][2]
        if any(x1 >= von and x0 <= bis and y0 <= unten and y1 > unten - 2 * _SAEULE_ZIFFER[0]
               for x0, x1, y0, y1 in reste):
            zahlen.append(None)
            continue
        text = ""
        for z in reihe:
            if (ziffer := read_blob(z[3], 10)) is None:
                zahlen.append(None)
                break
            text += ziffer
        else:
            if set(text) != {"1"}:
                zahlen.append(int(text))
    return zahlen


# Zeilenhöhe der Tooltip-Schrift bei 1440 Bildzeilen. Die Oberfläche des
# Spiels skaliert mit der Bildhöhe.
ZEILE_BEI_1440 = 18


def line_height(bild: QImage) -> float:
    """Aus der Bildhöhe, NICHT aus dem Wortkasten: Den misst die
    Windows-Erkennung je nach Vergrößerung verschieden (2026-12-21: 20,7
    statt 18 px bei 1,5-fach), und die Felder rutschten mit."""
    return ZEILE_BEI_1440 * bild.height() / 1440


def read_tooltip(bild: QImage, tooltip: Tooltip) -> dict[str, int | None]:
    """``node_depth``, ``node_level`` und (nur unbesucht) ``node_cost``.

    Die Abstände zur "Depth:"-Zeile, gemessen bei 2560x1440 an acht
    Tooltips (Zeilenhöhe 18 px): Die Tiefe beginnt 82 px rechts vom Anfang
    der Zeile, das Level 181 px rechts und 39 px tiefer, die Kosten 67 px
    rechts vom Anfang der "Cost:"-Zeile. "Depth:" und "Monster Level:"
    sind grau und fallen durch die Maske — diese Felder beginnen deshalb
    großzügig davor. "Cost:" aber ist gold wie die Zahl, dort muss das
    Feld zwischen Doppelpunkt und Zahl anfangen."""
    d = tooltip.depth
    h = line_height(bild)

    def feld(x: float, y: float, breite: float) -> QRect:
        return QRect(round(x), round(y - 0.3 * h), round(breite * h), round(1.6 * h))

    gelesen: dict[str, int | None] = {
        "node_depth": read_number(bild, feld(d.x + 2 * h, d.y, 7), h),
        "node_level": read_number(bild, feld(d.x + 5 * h, d.y + 2.17 * h, 8.5), h),
    }
    if not tooltip.no_cost:
        c = tooltip.last
        gelesen["node_cost"] = read_number(bild, feld(c.x + 3.4 * h, c.y, 6.7), h, gold=True)
    return gelesen
