"""Der Baum im Fenster (§4.105). Er zeigt die Ziele und meldet, was man mit
ihnen vorhat; geändert werden sie im Fenster."""

from __future__ import annotations

from PySide6.QtCore import QPoint, Qt, QTimer, Signal
from PySide6.QtGui import QBrush, QColor, QPalette
from PySide6.QtWidgets import (QAbstractItemDelegate, QAbstractItemView, QHeaderView, QLineEdit, QStyle,
                               QStyleOptionViewItem, QTreeWidget, QTreeWidgetItem)

from pvx_bucket_list import goals as g

GOAL_COL, COUNT_COL, NOTE_COL = range(3)
# Je (dunkles Windows?), auf beiden Zeilenfarben mindestens 4,5 : 1.
TONES = {True: {"green": "#7fd66b", "yellow": "#e6c84a", "orange": "#f0a050", "red": "#ff8a7a",
                "purple": "#d69bea", "blue": "#7db8f5", "grey": "#a3a9b0"},
         False: {"green": "#2f6b1f", "yellow": "#755800", "orange": "#9a4700", "red": "#b3261e",
                 "purple": "#7b3a94", "blue": "#1f5f99", "grey": "#5c636b"}}
_KAESTCHEN = {g.OPEN: Qt.CheckState.Unchecked, g.PART: Qt.CheckState.PartiallyChecked,
              g.DONE: Qt.CheckState.Checked}
_STELLE = {QAbstractItemView.DropIndicatorPosition.OnItem: g.ON,
           QAbstractItemView.DropIndicatorPosition.AboveItem: g.ABOVE,
           QAbstractItemView.DropIndicatorPosition.BelowItem: g.BELOW}


class GoalTree(QTreeWidget):
    ticked = Signal(object, bool)               # Ziel, abgehakt
    renamed = Signal(object, str)
    edit_ended = Signal()                       # auch nach Esc
    note_wanted = Signal()
    moved = Signal(object, object, str)         # Ziel, wohin (oder None), wo dort

    def __init__(self) -> None:
        super().__init__()
        self.setColumnCount(3)
        self.setHeaderLabels(("Goal", "Done", "📝"))
        kopf = self.header()
        kopf.setStretchLastSection(False)
        kopf.setSectionResizeMode(GOAL_COL, QHeaderView.ResizeMode.Stretch)
        for col in (COUNT_COL, NOTE_COL):
            kopf.setSectionResizeMode(col, QHeaderView.ResizeMode.ResizeToContents)
        kopf.setSectionsMovable(False)
        self.setAlternatingRowColors(True)
        self.setExpandsOnDoubleClick(False)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        dunkel = self.palette().color(QPalette.ColorRole.Base).lightnessF() < 0.5
        self.tones = TONES[dunkel]
        self._ziele: dict[int, tuple[g.Goal, QTreeWidgetItem]] = {}
        self.itemChanged.connect(self._geaendert)
        self.itemExpanded.connect(lambda z: self._geklappt(z, True))
        self.itemCollapsed.connect(lambda z: self._geklappt(z, False))
        self.itemDelegate().closeEditor.connect(lambda *_: self.edit_ended.emit())

    # --- Zeigen ------------------------------------------------------------- #

    def show_goals(self, ziele: list[g.Goal], current: g.Goal | None, hide_done: bool) -> None:
        self.blockSignals(True)
        self.clear()
        self._ziele = {}
        self._anhaengen(self.invisibleRootItem(), ziele)
        self.blockSignals(False)
        self.repaint_goals(hide_done)
        if current is not None and (fund := self._ziele.get(id(current))):
            self.setCurrentItem(fund[1])

    def _anhaengen(self, eltern: QTreeWidgetItem, ziele: list[g.Goal]) -> None:
        for ziel in ziele:
            zeile = QTreeWidgetItem(eltern)
            zeile.setData(GOAL_COL, Qt.ItemDataRole.UserRole, id(ziel))
            self._ziele[id(ziel)] = ziel, zeile
            self._anhaengen(zeile, ziel.children)
            zeile.setExpanded(ziel.expanded)

    def repaint_goals(self, hide_done: bool) -> None:
        """Häkchen, Zähler und Farben neu, ohne die Zeilen auszutauschen: Das
        ginge nicht, während eine davon gerade angeklickt wird."""
        self.blockSignals(True)
        for ziel, zeile in self._ziele.values():
            stand = g.state(ziel)
            flags = (Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEditable
                     | Qt.ItemFlag.ItemIsDragEnabled | Qt.ItemFlag.ItemIsDropEnabled)
            zeile.setFlags(flags | Qt.ItemFlag.ItemIsUserCheckable if ziel.box else flags)
            zeile.setData(GOAL_COL, Qt.ItemDataRole.CheckStateRole,
                          _KAESTCHEN[stand] if ziel.box else None)
            zeile.setText(GOAL_COL, ziel.text)
            schrift = self.font()
            schrift.setBold(bool(ziel.children))
            fertig = stand == g.DONE
            schrift.setStrikeOut(fertig and ziel.box)
            zeile.setFont(GOAL_COL, schrift)
            ton = self.tones["grey" if fertig else ziel.color] if fertig or ziel.color else None
            zeile.setData(GOAL_COL, Qt.ItemDataRole.ForegroundRole, QBrush(QColor(ton)) if ton else None)
            n, alle = g.count(ziel.children)
            zeile.setText(COUNT_COL, f"{n}/{alle}" if alle else "")
            zeile.setTextAlignment(COUNT_COL, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            zeile.setText(NOTE_COL, "📝" if ziel.note.strip() else "")
            zeile.setToolTip(NOTE_COL, ziel.note.strip())
            zeile.setHidden(hide_done and fertig)
        self.blockSignals(False)
        self.viewport().update()

    def current_goal(self) -> g.Goal | None:
        return self._ziel(self.currentItem())

    def _ziel(self, zeile: QTreeWidgetItem | None) -> g.Goal | None:
        fund = zeile and self._ziele.get(zeile.data(GOAL_COL, Qt.ItemDataRole.UserRole))
        return fund[0] if fund else None

    def item_of(self, ziel: g.Goal) -> QTreeWidgetItem:
        return self._ziele[id(ziel)][1]

    # --- Ändern ------------------------------------------------------------- #

    def start_editing(self, ziel: g.Goal) -> None:
        zeile = self.item_of(ziel)
        self.setCurrentItem(zeile)
        self.scrollToItem(zeile)
        self.editItem(zeile, GOAL_COL)

    def editor(self) -> QLineEdit | None:
        """Ein geschlossenes Feld ist versteckt und lebt noch einen Moment."""
        return next((f for f in self.viewport().findChildren(QLineEdit) if not f.isHidden()), None)

    def finish_editing(self) -> None:
        """Was gerade getippt wird, übernehmen, bevor sich der Baum ändert."""
        feld = self.editor()
        if feld is not None and self.state() == QAbstractItemView.State.EditingState:
            self.commitData(feld)
            self.closeEditor(feld, QAbstractItemDelegate.EndEditHint.NoHint)
            self.edit_ended.emit()

    def _geaendert(self, zeile: QTreeWidgetItem, col: int) -> None:
        ziel = self._ziel(zeile)
        if ziel is None or col != GOAL_COL:
            return
        if zeile.text(GOAL_COL) != ziel.text:
            self.renamed.emit(ziel, zeile.text(GOAL_COL))
        elif ziel.box and zeile.checkState(GOAL_COL) != _KAESTCHEN[g.state(ziel)]:
            self.ticked.emit(ziel, zeile.checkState(GOAL_COL) == Qt.CheckState.Checked)

    def _geklappt(self, zeile: QTreeWidgetItem, offen: bool) -> None:
        if (ziel := self._ziel(zeile)) is not None:
            ziel.expanded = offen

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802 — Qt-Name
        super().mouseDoubleClickEvent(event)
        stelle = event.position().toPoint()
        ziel = self._ziel(self.itemAt(stelle))
        if ziel is None or event.button() != Qt.MouseButton.LeftButton:
            return
        if self.columnAt(stelle.x()) == NOTE_COL:
            self.note_wanted.emit()
        elif not self._im_kaestchen(stelle):        # zweimal schnell abhaken ist kein Umbenennen
            self.start_editing(ziel)

    def _im_kaestchen(self, stelle: QPoint) -> bool:
        index = self.indexAt(stelle)
        option = QStyleOptionViewItem()
        self.initViewItemOption(option)
        option.rect = self.visualRect(index)
        option.features |= QStyleOptionViewItem.ViewItemFeature.HasCheckIndicator
        rand = self.style().subElementRect(QStyle.SubElement.SE_ItemViewItemCheckIndicator, option, self)
        ziel = self._ziel(self.itemAt(stelle))
        return ziel.box and index.column() == GOAL_COL and stelle.x() <= rand.right() + 2

    def dropEvent(self, event) -> None:  # noqa: N802 — Qt-Name
        """Nur melden. Verschöbe Qt die Zeilen selbst, stimmten sie nicht mehr
        mit den Zielen überein."""
        ziel = self.current_goal()
        zeile = self.itemAt(event.position().toPoint())
        wo = _STELLE.get(self.dropIndicatorPosition(), g.END)
        wohin = self._ziel(zeile) if wo != g.END else None
        if wo == g.BELOW and zeile.isExpanded() and wohin.children:
            # Der Strich steht dann über dem ersten Unterziel.
            wo, wohin = g.ABOVE, wohin.children[0]
        # Sonst entfernt Qt danach die gezogene Zeile. CopyAction nähme es hier nicht an.
        event.setDropAction(Qt.DropAction.IgnoreAction)
        event.accept()
        self.setState(QAbstractItemView.State.NoState)
        self.viewport().update()
        if ziel is not None:
            # Erst, wenn das Ziehen vorbei ist.
            QTimer.singleShot(0, self, lambda: self.moved.emit(ziel, wohin, wo))
