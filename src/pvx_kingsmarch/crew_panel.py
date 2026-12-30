"""Reiter "Your workers" des Kingsmarch-Fensters: alle eigenen Arbeiter in
einer Tabelle (§4.85). Bewertet wird wie auf den Schildern."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QBrush, QColor, QPixmap
from PySide6.QtWidgets import (QAbstractItemView, QLabel, QTableWidget, QTableWidgetItem,
                               QVBoxLayout, QWidget)

from poe_view.extras.api import Tile, TileRow, tone_color
from pvx_kingsmarch import advice, crew, look, output, recruit_log
from pvx_kingsmarch.price_bar import BAR_ROLE, PriceBar
from pvx_kingsmarch.recruits import JOBS, RANKS, work_price

COLUMNS = ("Name", "Jobs", "Wage/h", "Seen at", "Best for", "Makes/h",
           "Gold/1,000", "Value/gold", "Cheap … dear", "Use")
(NAME_COL, JOBS_COL, WAGE_COL, WORKS_COL, BEST_COL, MAKES_COL, THOUSAND_COL, VALUE_COL,
 BAR_COL, VERDICT_COL) = range(len(COLUMNS))
_NAME = QSize(147, 28)
MAX_WORKERS = 90                # so viele Plätze hat Kingsmarch ("19/90")
# Qts eigene Breite reicht am echten Windows nicht: "Disenchanti…" (2026-12-27).
_LUFT = 14


class _Zelle(QTableWidgetItem):
    """Sortiert nach dem Wert, nicht nach dem Text: "1,094" käme vor "366"."""

    def __init__(self, text: str, wert: float | str) -> None:
        super().__init__(text)
        self.wert = wert

    def __lt__(self, andere: QTableWidgetItem) -> bool:
        return self.wert < andere.wert


def tiles(stand: crew.Crew, zu_viele: int | None) -> list[Tile]:
    """Wie viele es sind, was sie kosten, wer gehen kann, und je Beruf, wie
    viele ihn können. ``zu_viele``: ``None`` = noch nicht zu sagen."""
    da = len(stand.workers)
    if not da:
        return []
    alle = max(stand.total or 0, da)
    lohn = sum(w.wage for w in stand.workers)
    kacheln = [
        Tile(f"👷 {da}", f"of {alle} read" if da < alle else f"workers, {MAX_WORKERS - da} places free",
             look.WARN if da < alle else look.PLAIN),
        Tile(f"💰 {lohn:,}/h", "if all of them work",
             tip="Workers without work cost nothing. They are paid from the treasury;\n"
                 "when it is empty, all work stops."),
        Tile("🚪 ?", "to release: read all first", look.WARN,
             "Releasing cannot be undone, so this waits until as many workers are\n"
             "read as Kingsmarch says you have.") if zu_viele is None else
        Tile(f"🚪 {zu_viele}", "too expensive, release" if zu_viele else "nobody to release",
             look.BAD if zu_viele else look.GOOD,
             "For every job of theirs, another worker of yours is clearly cheaper.")]
    for job in JOBS:
        loehne = [w.wage for w in stand.workers for s in w.skills if s.job == job]
        kacheln.append(Tile(look.with_symbol(job, str(len(loehne))),
                            f"{job}, from {min(loehne):,}/h" if loehne else f"nobody for {job}",
                            look.PLAIN if loehne else look.WARN))
    return kacheln


class CrewPanel(QWidget):
    def __init__(self, league: Callable[[], str],
                 account: Callable[[], str] = lambda: "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._league, self._account = league, account
        self.tiles = TileRow()
        self.hint = QLabel()
        self.hint.setWordWrap(True)
        self.table = QTableWidget(0, len(COLUMNS))
        self.table.setHorizontalHeaderLabels(COLUMNS)
        for col, text in (
                (THOUSAND_COL, "Wage for 1,000 bars, ore or crops, whatever this worker makes.\n"
                               "Miners and smelters: with Verisium. The lower the better."),
                (VALUE_COL, "Shipment value the work adds for each gold of wage."),
                (BAR_COL, "The line is this worker, ▼ your cheapest for the same work. Right end:\n"
                          "four times as dear or more. In the red part they are too costly for this job."),
                (VERDICT_COL, "Who does the same work for the least gold? How long it takes does\n"
                              "not count. Shipping and Mapping: the least gold per rank, for a\n"
                              "crew of six. Release: in every job they have, another takes a third less.\n"
                              "Hover over a cell for the numbers and the other jobs.")):
            self.table.horizontalHeaderItem(col).setToolTip(text)
        self.table.setItemDelegateForColumn(BAR_COL, PriceBar(self.table))
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(_NAME.height() + 4)
        self.table.setIconSize(_NAME)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setAlternatingRowColors(True)
        self.table.setWordWrap(False)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.sortByColumn(BEST_COL, Qt.SortOrder.AscendingOrder)
        self.table.setSortingEnabled(True)
        aufbau = QVBoxLayout(self)
        aufbau.addWidget(self.tiles)
        aufbau.addWidget(self.hint)
        aufbau.addWidget(self.table, 1)
        self.refresh()

    def refresh(self) -> None:
        liga = self._league()
        stand = crew.load(self._account(), liga)
        gelesen = [w for name, w in recruit_log.load() if name == liga]
        weg = {w for w in stand.workers if stand.complete
               and advice.dispensable(w.recruit, stand.workers)}
        self._texte(stand, len(weg) if stand.complete else None)
        self.table.setSortingEnabled(False)         # sonst wandern Zeilen beim Füllen
        self.table.setRowCount(len(stand.workers))
        for zeile, w in enumerate(stand.workers):
            self._zeile(zeile, w, gelesen, stand.workers, w in weg)
        self.table.setSortingEnabled(True)
        self.table.resizeColumnsToContents()
        for col in range(len(COLUMNS) - 1):
            self.table.setColumnWidth(col, self.table.columnWidth(col) + _LUFT)
        self.table.setColumnWidth(NAME_COL, _NAME.width() + 12)

    def _texte(self, stand: crew.Crew, zu_viele: int | None) -> None:
        da, soll = len(stand.workers), stand.total
        self.tiles.show_tiles(tiles(stand, zu_viele))
        lesen = ("In Kingsmarch, open Raulf's Recruitment window, untick \"Show Idle Only\" and press "
                 "the key from the Recruits tab, once per page of your list.")
        if not da or (soll and da < soll):
            self.hint.setText(("" if da else "No workers read in this league yet. ") + lesen + " A station's Workers window adds where they work.")
        elif soll and da > soll:
            self.hint.setText(f"Kingsmarch says you have {soll:,}. Read your whole list once, and "
                              "those who left disappear here. " + lesen)
        else:
            self.hint.setText("")
        self.hint.setVisible(bool(self.hint.text()))

    def _zeile(self, zeile: int, w: crew.Worker, gelesen: list,
               alle: tuple[crew.Worker, ...], weg: bool) -> None:
        urteil = recruit_log.judge(w.recruit, gelesen)
        assert urteil is not None               # gespeichert wird nur vollständig Gelesenes
        best = advice.needed_for(w.recruit, urteil.skill, alle)
        ertrag = output.output(best.job, best.rank)
        je_gold = round(ertrag.per_gold(w.wage)) if ertrag else None
        je_tausend = ertrag.per_thousand(w.wage) if ertrag else None
        platz = {s: advice.place(w.recruit, s, alle) for s in w.skills}
        toene = {s: advice.advise(s, p) for s, p in platz.items()}
        rat = {s: toene[s][0]
               + (f" (now {p.best.works})" if p.best and p.best.works not in ("", crew.IDLE, s.job)
                  else "") for s, p in platz.items()}
        # Der Abstand steht im Balken, die Zahl dazu im Tooltip.
        urteilstext, ton = toene[best]
        if ton != look.PLAIN:
            urteilstext = urteilstext.partition(", ")[0]
        if weg:
            ton, urteilstext = look.BAD, "too expensive, release"
        balken = advice.scale(work_price(w.wage, best), best, alle, own=True)
        assert balken is not None               # er selbst ist ja dabei
        werte: list[tuple[str, float | str]] = [
            ("", w.name),
            ("  ".join(look.with_symbol(s.job, RANKS[s.rank - 1]) for s in w.skills), w.skills[0].job),
            (f"{w.wage:,}", w.wage),
            (w.works, w.works),
            (look.with_symbol(best.job, f"{best.job} {RANKS[best.rank - 1]}"), f"{best.job} {platz[best].position:02}"),
            (f"{ertrag.per_hour:,.0f} {ertrag.what}" if ertrag else "",
             ertrag.per_hour if ertrag else -1),
            ("" if je_tausend is None else f"{je_tausend:,.0f}",
             float("inf") if je_tausend is None else je_tausend),
            (str(je_gold) if je_gold is not None else "", -1 if je_gold is None else je_gold),
            ("", balken[0]),
            (look.verdict(ton, urteilstext), 1 + platz[best].cheaper if weg else platz[best].cheaper),
        ]
        for col, (text, wert) in enumerate(werte):
            zelle = _Zelle(text, wert)
            if col in (WAGE_COL, MAKES_COL, THOUSAND_COL, VALUE_COL):
                zelle.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            if col == JOBS_COL:
                zelle.setToolTip("\n".join(f"{s.job} {RANKS[s.rank - 1]}" for s in w.skills))
            if col == VERDICT_COL and ton:
                zelle.setForeground(QBrush(QColor(tone_color(self.table, ton))))
            if col == BAR_COL:
                zelle.setData(BAR_ROLE, balken)
            if col in (BAR_COL, VERDICT_COL):
                zelle.setToolTip("\n".join(f"{s.job} {RANKS[s.rank - 1]}: {t}" for s, t in rat.items()))
            if col in (NAME_COL, WORKS_COL):
                zelle.setToolTip(f"Last read {w.seen:%Y-%m-%d %H:%M}")
            if col == NAME_COL:
                zelle.setData(Qt.ItemDataRole.DecorationRole, QPixmap.fromImage(w.name_image().scaled(
                    _NAME, Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation)))
            self.table.setItem(zeile, col, zelle)
