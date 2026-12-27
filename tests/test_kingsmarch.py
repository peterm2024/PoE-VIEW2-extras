"""Kingsmarch (ARCHITEKTUR §4.82): das Fenster mit den Dust-Werten der
Uniques. Die Rechnung selbst gehört zu PoE-VIEW2 und wird dort geprüft."""

from __future__ import annotations

import pytest
from PySide6.QtCore import QItemSelectionModel, Qt
from PySide6.QtWidgets import QWidget

from poe_view import extras
from poe_view.api.models import Item
import pvx_kingsmarch as kingsmarch
from poe_view.extras import ItemPlace
from pvx_kingsmarch import window as w


def _u(name: str = "Tabula Rasa", basis: str = "Simple Robe", ilvl: int = 84, **mehr) -> Item:
    qualitaet = mehr.pop("quality", 0)
    felder = {"name": name, "typeLine": basis, "baseType": basis, "ilvl": ilvl, "frameType": 3,
              "identified": True, "w": 2, "h": 3, "x": 0, "y": 0, **mehr}
    if qualitaet:
        felder["properties"] = [{"name": "Quality", "values": [[f"+{qualitaet}%", 1]]}]
    return Item.model_validate(felder)


# --- Fenster ---------------------------------------------------------------- #

class _Preise:
    divine_rate = 200.0

    def __init__(self, preise: dict[str, float]) -> None:
        self._preise = preise

    def price_for(self, item: Item) -> float | None:
        return self._preise.get(item.name)


def _orte() -> list[ItemPlace]:
    return [ItemPlace(_u("Headhunter", "Leather Belt", w=2, h=1), "Belts", 3, "PremiumStash"),
            ItemPlace(_u("The Scourge", "Terror Claw", 81, w=2, h=2), "Dump", 4, "QuadStash"),
            ItemPlace(_u("The Scourge", "Terror Claw", 70, w=2, h=2), "Dump", 4, "QuadStash"),
            ItemPlace(_u("Tulborn", "Spiraled Wand", w=1, h=3), "PeterM: MainInventory", None, None)
            ._replace(item=_u("Tulborn", "Spiraled Wand", w=1, h=3, inventoryId="MainInventory")),
            ItemPlace(_u("Kaom's Heart", "Glorious Plate", inventoryId="BodyArmour"),
                      "PeterM: BodyArmour", None, None),
            ItemPlace(_u("Vortex Bane", frameType=2), "Dump", 4, "")]


@pytest.fixture
def fenster(qapp):
    orte = _orte()
    f = w.DustWindow(lambda liga: orte,
                     lambda liga: _Preise({"Headhunter": 20000.0, "The Scourge": 3.0}),
                     lambda: "Covens", is_legacy=lambda item: item.ilvl == 70)
    f.orte = orte
    yield f
    f.close()


def _spalte(f, col: int) -> list[str]:
    return [f.proxy.index(z, col).data() for z in range(f.proxy.rowCount())]


def test_the_cheapest_dust_comes_first_and_worn_gear_is_left_out(fenster) -> None:
    assert _spalte(fenster, w.NAME_COL) == ["The Scourge", "The Scourge (legacy)", "Headhunter",
                                           "Tulborn"]
    assert _spalte(fenster, w.COPIES_COL) == ["2", "2", "1", "1"]
    assert _spalte(fenster, w.VALUE_COL)[2] == "100div"
    assert _spalte(fenster, w.VALUE_COL)[-1] == "" == _spalte(fenster, w.PER_CHAOS_COL)[-1]
    assert _spalte(fenster, w.PLACE_COL)[0] == 'Stash tab #4 "Dump"'
    assert _spalte(fenster, w.PLACE_COL)[-1] == "Character inventory"
    assert _spalte(fenster, w.PER_SLOT_COL)[2] == "1,113,950"
    assert "Covens" in fenster.windowTitle()


def test_without_prices_the_most_dust_comes_first(qapp) -> None:
    f = w.DustWindow(lambda liga: _orte(), lambda liga: None, lambda: "SSF")
    assert _spalte(f, w.NAME_COL)[0] == "Headhunter"
    f.close()


def test_filters_compare_the_number_not_its_display(fenster) -> None:
    fenster.header.set_filter_text(w.DUST_COL, ">=100,000")
    assert "Headhunter" in _spalte(fenster, w.NAME_COL)
    assert "The Scourge (legacy)" not in _spalte(fenster, w.NAME_COL)
    assert "filtered" in fenster.summary.text()
    fenster.header.set_filter_text(w.DUST_COL, "")
    fenster.header.set_filter_text(w.VALUE_COL, "<=5")
    assert set(_spalte(fenster, w.NAME_COL)) == {"The Scourge", "The Scourge (legacy)"}


def test_the_selection_adds_up_dust_slots_and_worth(fenster) -> None:
    for zeile in (0, 1, 3):
        fenster.view.selectionModel().select(
            fenster.proxy.index(zeile, 0),
            QItemSelectionModel.SelectionFlag.Select | QItemSelectionModel.SelectionFlag.Rows)
    dust = sum(z.dust.total for z in fenster.selected_rows())
    assert fenster.selection.text() == (
        f"Selected: 3 uniques, {dust:,} dust, 11 of 120 slots, 1 legacy!, worth 6.0c "
        "(1 without a price)")


def test_one_row_is_one_unique(fenster) -> None:
    fenster.header.set_filter_text(w.NAME_COL, "Headhunter")
    fenster.view.selectRow(0)
    assert fenster.summary.text().startswith("1 unique, 2,227,900 dust")
    assert fenster.selection.text().startswith("Selected: 1 unique, ")


def test_refresh_shows_what_was_loaded_since(fenster) -> None:
    fenster.orte[:] = []
    fenster.refresh()
    assert fenster.model.rowCount() == 0 and "load its stash tabs" in fenster.summary.text()


def test_the_window_follows_the_league_and_late_prices(qapp) -> None:
    stand = {"liga": "Covens", "preise": None, "orte": _orte()}
    gelesen = []
    f = w.DustWindow(lambda liga: gelesen.append(liga) or stand["orte"],
                     lambda liga: stand["preise"], lambda: stand["liga"])
    assert _spalte(f, w.NAME_COL)[0] == "Headhunter"
    f.follow()
    assert len(gelesen) == 1                        # nichts Neues, nichts gelesen
    stand["preise"] = _Preise({"Headhunter": 20000.0, "The Scourge": 3.0})
    f.follow()
    assert "100div" in _spalte(f, w.VALUE_COL)
    assert _spalte(f, w.NAME_COL)[0] == "The Scourge"       # jetzt nach Dust je Chaos
    stand.update(liga="Standard", orte=[])
    f.follow()
    assert f.windowTitle().endswith("Standard") and f.model.rowCount() == 0
    f.follow()
    assert gelesen == ["Covens", "Covens", "Standard"]
    f.show()
    f.close()
    assert not f._timer.isActive()


def test_another_league_can_be_chosen_and_stays(qapp) -> None:
    """Peter, 2026-12-27: "Bei den anderen Extra-Fenstern haben wir jeweils
    einen Auswahl-Dropdown für die Liga mit der aktuellen voreingestellt"."""
    spielt = ["Covens"]
    gelesen = []
    f = w.DustWindow(lambda liga: gelesen.append(liga) or _orte(), lambda liga: None,
                     lambda: spielt[0], lambda: ["Covens", "Standard", "Allflame"])
    box = f.league_combo
    assert [box.itemText(i) for i in range(box.count())] == ["Covens", "Standard", "Allflame"]
    assert not box.isHidden() and f.shown_league() == "Covens"
    box.setCurrentIndex(1)
    assert gelesen[-1] == "Standard" and f.windowTitle().endswith("Standard")
    f.view.sortByColumn(w.NAME_COL, Qt.SortOrder.AscendingOrder)
    spielt[0] = "Allflame"
    f.follow()                                      # gewählt bleibt gewählt, samt Sortierung
    assert f.shown_league() == "Standard" and box.itemText(0) == "Allflame"
    assert f.header.sortIndicatorSection() == w.NAME_COL
    box.setCurrentIndex(0)
    spielt[0] = "Covens"
    f.follow()                                      # der oberste Eintrag geht mit
    assert f.shown_league() == "Covens" == gelesen[-1]
    f.close()


def test_a_single_league_needs_no_choice(fenster) -> None:
    assert fenster.league_combo.isHidden() and fenster.league_label.isHidden()


def test_the_tooltip_explains_the_number(fenster) -> None:
    text = fenster.proxy.index(0, w.DUST_COL).data(Qt.ItemDataRole.ToolTipRole)
    assert "item level 81: 17 of 20" in text and "Dump" in text


def test_the_module_opens_once_and_closes(qapp) -> None:
    eltern = QWidget()
    kontext = extras.ExtraContext(parent=eltern, client_log_path=lambda: None,
                                  league_items=lambda liga: _orte(),
                                  current_league=lambda: "Covens")
    try:
        kingsmarch.open_window(kontext)
        erstes = kingsmarch.current_window()
        kingsmarch.open_window(kontext)
        assert kingsmarch.current_window() is erstes and erstes.model.rowCount() == 4
    finally:
        kingsmarch.close_window()
    assert kingsmarch.current_window() is None
