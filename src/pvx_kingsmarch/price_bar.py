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


def paint_bar(painter: QPainter, flaeche: QRectF, werte: tuple[float, float], hoehe: float,
              billig: str, teuer: str, schrift: QColor) -> None:
    """Der Balken, ``hoehe`` hoch, in der Mitte der ``flaeche``. Mit Strich und
    Dreieck braucht er knapp die dreifache Höhe."""
    preis, grenze = map(position, werte)
    balken = QRectF(flaeche.left(), flaeche.center().y() - hoehe / 2, flaeche.width(), hoehe)
    naht = balken.left() + balken.width() * grenze
    painter.save()
    painter.setPen(Qt.PenStyle.NoPen)
    for ton, links, rechts in ((billig, balken.left(), naht), (teuer, naht, balken.right())):
        farbe = QColor(ton)
        farbe.setAlphaF(_DECKUNG)
        painter.fillRect(QRectF(links, balken.top(), rechts - links, hoehe), farbe)
    x = balken.left() + (balken.width() - _STRICH) * preis
    oben = balken.center().y() - hoehe
    painter.fillRect(QRectF(x, oben, _STRICH, 2 * hoehe), schrift)
    # Über dem Strich, damit man beide sieht, wenn sie aufeinander liegen.
    x = balken.left() + (balken.width() - _STRICH) * position(1) + _STRICH / 2
    halb = max(hoehe * _DREIECK / _HOEHE, 3.5)      # kleiner ist es nicht mehr zu sehen
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setBrush(schrift)
    painter.drawPolygon(QPolygonF([QPointF(x - halb, oben - halb - 1), QPointF(x + halb, oben - halb - 1),
                                   QPointF(x, oben - 1)]))
    painter.restore()


class PriceBar(QStyledItemDelegate):
    def sizeHint(self, option, index) -> QSize:  # noqa: N802 — Qt-Name
        return QSize(_BREITE + 16, super().sizeHint(option, index).height())

    def paint(self, painter: QPainter, option, index) -> None:
        super().paint(painter, option, index)
        werte = index.data(BAR_ROLE)
        if not werte:
            return
        tabelle: QTableWidget = self.parent()
        flaeche = QRectF(option.rect).adjusted(8, 0, -8, 0)
        paint_bar(painter, flaeche, werte, _HOEHE, tone_color(tabelle, look.GOOD),
                  tone_color(tabelle, look.BAD), tabelle.palette().color(QPalette.ColorRole.Text))
