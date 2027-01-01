"""Beute aus dem Map-Device: zuordnen, eintragen, auswerten (§4.101)."""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel

from poe_view.extras.api import Item, ItemsUpdate, ZoneChange
from pvx_kingsmarch import live, map_loot, maps, shipping_log
from pvx_kingsmarch import maps_panel as mp
from pvx_kingsmarch import visit as v
from pvx_kingsmarch import window as w
from pvx_kingsmarch.map_loot import Loot, guess
from pvx_kingsmarch.maps import Clock, Try
from pvx_kingsmarch.shared import league_file
from pvx_kingsmarch.shipping import PORTS, Voyage

KONTO, LIGA = "TestAccount#1234", "Covens"
JETZT = datetime.now().replace(microsecond=0)
FUND = {"Currency": {"Chaos Orb": 3, "Orb of Alchemy": 5}, "Rings": {"Gold Ring": 1}}
PREISE = {"Chaos Orb": 1.0, "Orb of Alchemy": 0.2}


def _try(*loehne: int, vor: int = 60, sekunden: int = 1500, stufe: int = 2) -> Try:
    """``vor``: vor so vielen Minuten abgelesen."""
    return Try(stufe, loehne, 51, 100, sekunden, 1, JETZT - timedelta(minutes=vor))


def _gang(vor: int = 0, fund=FUND) -> v.Trip:
    return v.Trip(LIGA, fund, JETZT - timedelta(minutes=vor), PREISE)


def _beute(vor: int = 0, zahl: int = 1, chaos: float | None = 4.0, loehne=(111, 117)) -> Loot:
    return Loot(JETZT - timedelta(minutes=vor), 2, loehne, zahl, 95.0 * zahl, FUND, chaos)


# --- Zuordnen ----------------------------------------------------------------- #

def test_only_a_map_that_can_be_done_is_a_candidate() -> None:
    fertig, zu_neu, uralt = _try(1, vor=60), _try(2, vor=5), _try(3, vor=5 * 24 * 60)
    assert guess(JETZT, (zu_neu, fertig, uralt), (), None) == (fertig, 1)
    assert guess(JETZT, (zu_neu, uralt), (), None) is None


def test_the_clock_knows_how_many_and_a_second_trip_brings_the_rest() -> None:
    t = _try(1, vor=300)
    uhr = Clock(JETZT - timedelta(minutes=10), 4)
    assert guess(JETZT, (t,), (), uhr) == (t, 4)
    assert guess(JETZT, (t,), (_beute(vor=2),), uhr) == (t, 0)             # eben eingetragen
    assert guess(JETZT, (t,), (_beute(vor=200),), uhr) == (t, 4)
    assert guess(JETZT, (t,), (_beute(vor=200),), uhr._replace(due=JETZT + timedelta(hours=1))) == (t, 1)


# --- Rechnen und Datei --------------------------------------------------------- #

def test_the_worth_counts_only_what_has_a_price() -> None:
    assert map_loot.worth(FUND, PREISE) == 4.0
    assert map_loot.worth(FUND, {}) is None                                 # unbekannt ist nicht 0


def test_rows_join_cost_and_yield_per_crew() -> None:
    zwei, drei = _try(111, 117), _try(111, 117, 254)
    zeilen = map_loot.rows((zwei, drei), (_beute(zahl=2), _beute(zahl=0, chaos=2.0), _beute(loehne=(9,))))
    a = next(z for z in zeilen if z.wages == (111, 117))
    assert (a.maps, a.gold, a.chaos, a.per_map) == (2, 190.0, 6.0, 3.0) and round(a.per_thousand, 1) == 31.6
    b = next(z for z in zeilen if z.wages == (111, 117, 254))
    assert (b.maps, b.chaos, b.per_map, b.per_thousand) == (0, None, None, None)
    assert zeilen[-1].quote is None and zeilen[-1].wages == (9,)            # nie abgelesen, aber eingetragen
    assert map_loot.things((_beute(), _beute()))[0] == ("Orb of Alchemy", 10)


def test_the_file_keeps_everything_even_what_it_cannot_read() -> None:
    maps.add_try(KONTO, LIGA, _try(1))
    assert map_loot.load(KONTO, LIGA) == ()
    assert map_loot.add(KONTO, LIGA, _beute()) and map_loot.add(KONTO, LIGA, _beute(chaos=None))
    assert map_loot.load(KONTO, LIGA) == (_beute(), _beute(chaos=None))
    assert len(maps.load_tries(KONTO, LIGA)) == 1
    pfad = league_file.path(maps.FILE, KONTO)
    roh = json.loads(pfad.read_text(encoding="utf-8"))
    roh[LIGA]["loot"][0] = {"von": "einer neueren Fassung"}
    pfad.write_text(json.dumps(roh), encoding="utf-8")
    assert map_loot.load(KONTO, LIGA) == ()
    map_loot.add(KONTO, LIGA, _beute())
    assert len(json.loads(pfad.read_text(encoding="utf-8"))[LIGA]["loot"]) == 3


def test_the_listener_knows_the_prices() -> None:
    kontext = SimpleNamespace(request_items=lambda: True, league_items=lambda liga: [],
                              price_index=lambda liga: SimpleNamespace(
                                  price_for=lambda item: {"Chaos Orb": 1.0}.get(item.typeLine)))
    def orb(name: str, zahl: int) -> Item:
        return Item.model_validate({"id": name, "typeLine": name, "baseType": name, "frameType": 5,
                                    "inventoryId": "MainInventory", "stackSize": zahl})
    ohr = live.KingsmarchListener(lambda: None)
    ohr.zone_changed(kontext, ZoneChange("Kingsmarch", v.AREA, ""))
    ohr.items_updated(kontext, ItemsUpdate("PeterM", LIGA, [], None))
    ohr.zone_changed(kontext, ZoneChange("My Hideout", "HideoutProbe", v.AREA))
    ohr.items_updated(kontext, ItemsUpdate("PeterM", LIGA, [orb("Chaos Orb", 2), orb("Blessed Orb", 1)], []))
    [gang] = ohr.visit.results
    assert gang.found == {"Currency": {"Chaos Orb": 2, "Blessed Orb": 1}} and gang.prices == {"Chaos Orb": 1.0}


# --- Der Reiter ---------------------------------------------------------------- #

@pytest.fixture
def panel(qapp):
    maps.add_try(KONTO, LIGA, _try(111, 117))
    p = mp.MapsPanel(lambda: LIGA, lambda: KONTO)
    p.wartet = []
    p.waiting.connect(p.wartet.append)
    yield p
    p.deleteLater()


def _texte(panel) -> str:
    return " ".join(k.text() for k in panel.findChildren(QLabel) if k.isVisibleTo(panel))


def test_one_click_writes_down_what_the_maps_brought(panel) -> None:
    panel.visit.results = [_gang()]
    panel.visit_changed()
    assert panel.wartet[-1] and "New from Kingsmarch" in _texte(panel)
    assert "Tier 2, 2 workers for 228/h: 95 gold per map" == panel.crew.currentText() and panel.count.value() == 1
    panel.chips["Rings"].click()                        # das war vom Schiff
    panel.save_button.click()
    [beute] = map_loot.load(KONTO, LIGA)
    assert (beute.tier, beute.wages, beute.maps, beute.gold) == (2, (111, 117), 1, 95.0)
    assert beute.found == {"Currency": FUND["Currency"]} and beute.chaos == 4.0
    [rest] = panel.visit.results                        # der Ring bleibt dem Schiff
    assert rest.found == {"Rings": {"Gold Ring": 1}} and rest.ship and not rest.maps
    assert not panel.wartet[-1] and panel.arrival.count() == 0
    zeile = [panel.table.item(0, s).text() for s in range(len(mp.COLUMNS))]
    assert zeile == ["2", "2", "228", "51–100%", "0:25 h", "1%", "95", "159", "1", "4.0c", "42.1c"]
    assert "5 × Orb of Alchemy, 3 × Chaos Orb" in panel.things.text()


def test_what_is_not_known_is_a_dash_and_names_stay_as_they_are(panel) -> None:
    assert [panel.table.item(0, s).text() for s in (8, 9, 10)] == ["0", "–", "–"]
    map_loot.add(KONTO, LIGA, _beute()._replace(found={"Currency": {"Jeweller's Orb": 2}}, chaos=None,
                                                wages=(9,)))
    panel.refresh()
    assert [panel.table.item(1, s).text() for s in range(3, 11)] == ["–"] * 5 + ["1", "–", "–"]
    assert "2 × Jeweller's Orb" in panel.things.text() and panel.things.textFormat() == Qt.TextFormat.PlainText


def test_a_second_trip_of_the_same_maps_costs_nothing_more(panel) -> None:
    panel.visit.results = [_gang(vor=3), _gang(fund={"Currency": {"Chaos Orb": 7}})]
    panel.visit_changed()
    panel.count.setValue(5)
    panel.save_button.click()
    assert panel.count.value() == 0 and "more of the last ones" in panel.count.text()
    panel.save_button.click()
    zeile, = map_loot.rows(panel.tries, map_loot.load(KONTO, LIGA))
    assert (zeile.maps, zeile.gold, zeile.chaos) == (5, 475.0, 11.0)


def test_what_the_player_changed_stays_while_nothing_new_comes(panel) -> None:
    panel.visit.results = [_gang()]
    panel.visit_changed()
    panel.count.setValue(3)
    panel.chips["Rings"].click()
    panel.visit_changed()
    panel.refresh()
    assert panel.count.value() == 3 and not panel.chips["Rings"].isChecked()


def test_waving_it_off_saves_nothing_and_leaves_it_to_the_ship(panel) -> None:
    panel.visit.results = [_gang()]
    panel.visit_changed()
    panel._keine_karte()
    assert map_loot.load(KONTO, LIGA) == () and panel.arrival.count() == 0
    assert panel.visit.results == [_gang()._replace(maps=False)]


def test_a_failed_save_keeps_the_rewards(panel, monkeypatch) -> None:
    monkeypatch.setattr(league_file, "write_json", lambda pfad, daten: (_ for _ in ()).throw(OSError()))
    panel.visit.results = [_gang()]
    panel.visit_changed()
    panel.save_button.click()
    assert panel.visit.results == [_gang()] and "could not be saved" in _texte(panel)


def test_without_a_reading_the_tab_explains_itself(qapp) -> None:
    p = mp.MapsPanel(lambda: LIGA, lambda: KONTO)
    p.visit.results = [_gang()]
    p.visit_changed()
    assert "worth its wages?" in _texte(p) and p.arrival.count() == 0
    p.deleteLater()


def test_ships_and_maps_share_the_same_find_in_the_window(qapp) -> None:
    """Nach "Not from a ship" bleibt es bei den Karten, und umgekehrt."""
    maps.add_try(KONTO, LIGA, _try(111, 117))
    shipping_log.put(KONTO, LIGA, Voyage(JETZT - timedelta(hours=3), LIGA, PORTS[0], ("Corn",),
                                         due=JETZT - timedelta(minutes=30)))
    besuch = v.Visit()
    besuch.results = [_gang()]
    f = w.DustWindow(lambda liga: [], lambda liga: None, lambda: LIGA, account=lambda: KONTO, visit=besuch)
    reiter = f.tabs.indexOf(f.maps)
    assert "📦" in f.tabs.tabText(reiter) and not f.shipping.arrival.isHidden()
    f.shipping.not_a_ship.click()
    assert f.shipping.arrival.isHidden() and "📦" in f.tabs.tabText(reiter)
    f.maps.save_button.click()
    assert "📦" not in f.tabs.tabText(reiter) and besuch.results == []
    besuch.results = [_gang()]
    f.visit_changed()
    f.maps.save_button.click()
    assert f.shipping.arrival.isHidden()                # der andere Reiter weiß es sofort
    f.close()
