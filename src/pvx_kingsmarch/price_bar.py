"""Der Balken neben dem Urteil: links billig, rechts teuer (§4.84).

Peter, 2026-12-29: "statt "-13%" eine Balkengrafik benutzen für einen groben
Überblick, so ungefähr: [_|______] mit links billig und rechts teuer". Das
Dreieck darüber ist der billigste eigene ("die Position des günstigsten im Balken
markieren").
"""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QPainter, QPalette, QPolygonF
from PySide6.QtWidgets import QStyledItemDelegate, QTableWidget

from poe_view.extras.api import tone_color
from pvx_kingsmarch import look

BAR_ROLE = Qt.ItemDataRole.UserRole + 1     # (Preis, Grenze), beide als Vielfaches des billigsten eigenen
_VON, _BIS = 0.5, 4.0       # halb so teuer wie der billigste eigene bis viermal so teuer
_BREITE, _HOEHE, _STRICH, _DREIECK = 120, 8, 4, 5
_DECKUNG = 0.65             # so bleibt der Strich auf beiden Farben zu sehen


def position(vielfaches: float) -> float:
    """0 = links, 1 = rechts. Logarithmisch: Halb und doppelt so teuer liegen
    gleich weit vom billigsten eigenen weg."""
    anteil = math.log(max(vielfaches, 1e-9) / _VON) / math.log(_BIS / _VON)
    return min(1.0, max(0.0, anteil))


class PriceBar(QStyledItemDelegate):
    def sizeHint(self, option, index) -> QSize:  # noqa: N802 — Qt-Name
        return QSize(_BREITE + 16, super().sizeHint(option, index).height())

    def paint(self, painter: QPainter, option, index) -> None:
        super().paint(painter, option, index)
        werte = index.data(BAR_ROLE)
        if not werte:
            return
        tabelle: QTableWidget = self.parent()
        preis, grenze = map(position, werte)
        flaeche = QRectF(option.rect).adjusted(8, 0, -8, 0)
        balken = QRectF(flaeche.left(), flaeche.center().y() - _HOEHE / 2, flaeche.width(), _HOEHE)
        naht = balken.left() + balken.width() * grenze
        painter.save()
        painter.setPen(Qt.PenStyle.NoPen)
        for ton, links, rechts in ((look.GOOD, balken.left(), naht), (look.BAD, naht, balken.right())):
            farbe = QColor(tone_color(tabelle, ton))
            farbe.setAlphaF(_DECKUNG)
            painter.fillRect(QRectF(links, balken.top(), rechts - links, _HOEHE), farbe)
        schrift = tabelle.palette().color(QPalette.ColorRole.Text)
        x = balken.left() + (balken.width() - _STRICH) * preis
        oben = balken.center().y() - _HOEHE
        painter.fillRect(QRectF(x, oben, _STRICH, 2 * _HOEHE), schrift)
        # Über dem Strich, damit man beide sieht, wenn sie aufeinander liegen.
        x = balken.left() + (balken.width() - _STRICH) * position(1) + _STRICH / 2
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setBrush(schrift)
        painter.drawPolygon(QPolygonF([QPointF(x - _DREIECK, oben - _DREIECK - 1),
                                       QPointF(x + _DREIECK, oben - _DREIECK - 1), QPointF(x, oben - 1)]))
        painter.restore()
