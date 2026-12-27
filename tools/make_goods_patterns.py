"""Erzeugt ``src/pvx_kingsmarch/goods_patterns.py``: die Farben der Waren aus
"Prepare Shipment" (§4.99). Dort sagt die Zeile, welche Ware es ist.

Aufruf: python tools/make_goods_patterns.py [ORDNER]

ORDNER (Vorgabe ``temp/kingsmarch`` in PoE-VIEW2, nicht im Repo) enthält das
Bildschirmfoto.
"""

from __future__ import annotations

import sys
from pathlib import Path

from _pfade import POE_VIEW2, SRC
from PySide6.QtGui import QGuiApplication, QImage

ZIEL = SRC / "pvx_kingsmarch" / "goods_patterns.py"
BILD = "2026-12-27-hafen-ladung.png"
KOPF = '''"""Die Farben der Waren für ``ships``, ERZEUGT von
``tools/make_goods_patterns.py``, nicht von Hand ändern.

In der Reihenfolge von "Prepare Shipment", zuletzt Dust. Je Feld Rot minus
Grün und Grün minus Blau, plus 128, zweistellig hexadezimal.
"""

GOODS_PATTERNS: tuple[str, ...] = (
'''


def main() -> None:
    from pvx_kingsmarch import ships, stock
    _app = QGuiApplication([])
    ordner = Path(sys.argv[1]) if len(sys.argv) > 1 else POE_VIEW2 / "temp" / "kingsmarch"
    farben = ships.Colours(QImage(str(ordner / BILD)))
    zeilen = []
    for k in range(stock._ANZAHL):
        werte = farben.vector(734, round(stock._ZEILE_0 + k * stock._ZEILE) - 17)
        zeilen.append('    "' + "".join(f"{max(0, min(255, round(w) + 128)):02x}" for w in werte) + '",\n')
    ZIEL.write_text(KOPF + "".join(zeilen) + ")\n", encoding="utf-8", newline="\n")
    print(f"{len(zeilen)} Waren -> {ZIEL}")


if __name__ == "__main__":
    main()
