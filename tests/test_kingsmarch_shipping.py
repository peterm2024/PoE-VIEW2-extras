"""Forschungsfahrten in Kingsmarch (§4.94).

Alle Ergebnisse hier sind ERFUNDEN: Was eine Ware wirklich bringt, soll jeder
selbst herausfinden (Peter, 2026-12-27), auch wer den Quelltext liest."""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest
from PySide6.QtWidgets import QLabel, QMessageBox, QPushButton

from poe_view.extras.api import Item, ItemPlace, ItemsUpdate, ZoneChange
from pvx_kingsmarch import live, ports, shipping, shipping_log
from pvx_kingsmarch import shipping_panel as sp
from pvx_kingsmarch import visit as v
from pvx_kingsmarch.shipping import (AT_SEA, BACK, CONFIRMED, CROPS, GOODS, LOST, METALS, PORTS,
                                     SUSPECTED, UNKNOWN, Voyage)

KONTO, LIGA = "TestAccount#1234", "Covens"
T0 = datetime(2026, 12, 27, 12)
HAFEN = PORTS[0]
A, B, C = CROPS[:3]
M, N = METALS[:2]


def _fahrt(cargo, *arten: str, hafen: str = HAFEN, state: str = BACK, h: int = 0) -> Voyage:
    cargo = (cargo,) if isinstance(cargo, str) else tuple(cargo)
    return Voyage(T0 + timedelta(hours=h), LIGA, hafen, cargo, state,
                  T0 if state == BACK else None, {a: {f"{a} X": 1} for a in arten})


def _feld(fahrten, ware, hafen=HAFEN):
    return shipping.knowledge(fahrten).cells[ware, hafen]


# --- Wissen ------------------------------------------------------------------- #

def test_one_voyage_is_a_hint_and_two_are_proof() -> None:
    assert _feld([], A).status == UNKNOWN
    assert _feld([_fahrt(A, "Flasks")], A).status == SUSPECTED
    assert _feld([_fahrt(A, "Flasks"), _fahrt(A, "Flasks", h=1)], A).status == CONFIRMED
    assert _feld([_fahrt(A, "Flasks")], A, PORTS[1]).status == UNKNOWN     # nur dieser Hafen


def test_a_lost_ship_proves_nothing() -> None:
    fahrten = [_fahrt(A, state=LOST), _fahrt(A, state=AT_SEA), _fahrt(A)]
    assert _feld(fahrten, A).status == UNKNOWN


def test_uniques_and_the_unrecognised_say_nothing_about_the_cargo() -> None:
    wissen = shipping.knowledge([_fahrt(A, shipping.UNIQUES, shipping.OTHER)])
    assert wissen.count(SUSPECTED) == 0 and wissen.kinds() == []


def test_what_comes_with_every_kind_of_cargo_belongs_to_the_port() -> None:
    wissen = shipping.knowledge([_fahrt(A, "Flasks", "Jewels"), _fahrt(M, "Belts", "Jewels")])
    assert wissen.extras[HAFEN] == {"Jewels": 2} and wissen.extras[PORTS[1]] == {}
    assert wissen.cells[A, HAFEN].kinds == {"Flasks": 1} and wissen.cells[M, HAFEN].kinds == {"Belts": 1}
    # Zwei Früchte allein beweisen das noch nicht.
    assert shipping.knowledge([_fahrt(A, "Jewels"), _fahrt(B, "Jewels")]).extras[HAFEN] == {}


def test_a_mixed_cargo_counts_only_when_it_can_be_told_apart() -> None:
    offen = shipping.knowledge([_fahrt((A, M), "Flasks", "Belts")])
    assert offen.count(SUSPECTED) == 0
    assert offen.open[HAFEN] == {"Flasks": {A, M}, "Belts": {A, M}}
    # Mit einer bekannten Ware gehört der ganze Rest der anderen.
    wissen = shipping.knowledge([_fahrt((A, M), "Flasks", "Belts", "Rings"), _fahrt(M, "Belts", h=1)])
    assert wissen.cells[M, HAFEN].kinds == {"Belts": 2}
    assert wissen.cells[A, HAFEN].kinds == {"Flasks": 1, "Rings": 1}
    assert wissen.open[HAFEN] == {}


def test_one_answer_solves_the_next_mixed_cargo() -> None:
    wissen = shipping.knowledge([_fahrt((B, C), "Flasks", "Rings"), _fahrt((A, B), "Flasks", "Belts"),
                                 _fahrt(A, "Belts")])
    assert [wissen.cells[w, HAFEN].kinds for w in (A, B, C)] == [
        {"Belts": 2}, {"Flasks": 2}, {"Rings": 1}]


def test_if_both_can_bring_it_neither_gets_the_credit() -> None:
    wissen = shipping.knowledge([_fahrt(A, "Flasks"), _fahrt(B, "Flasks"), _fahrt((A, B), "Flasks")])
    assert wissen.cells[A, HAFEN].kinds == wissen.cells[B, HAFEN].kinds == {"Flasks": 1}


def test_two_voyages_that_disagree_raise_a_flag() -> None:
    alt = [_fahrt(A, "Flasks"), _fahrt(A, "Flasks", h=1)]
    assert not _feld(alt, A).changed
    assert not _feld([*alt, _fahrt(A, "Belts", h=2)], A).changed          # einmal kann Zufall sein
    assert _feld([*alt, _fahrt(A, "Belts", h=2), _fahrt(A, "Belts", h=3)], A).changed


def test_the_ways_to_a_thing_start_with_the_surest() -> None:
    wissen = shipping.knowledge([
        _fahrt(A, "Flasks"), _fahrt(B, "Flasks", hafen=PORTS[2]), _fahrt(B, "Flasks", hafen=PORTS[2]),
        _fahrt(A, "Jewels", hafen=PORTS[1]), _fahrt(M, "Jewels", hafen=PORTS[1])])
    assert wissen.kinds() == ["Flasks", "Jewels"]
    assert wissen.ways("Flasks") == [(2, B, PORTS[2]), (1, A, HAFEN)]
    assert wissen.ways("Jewels") == [(2, "", PORTS[1])]


def test_what_all_finds_share_is_named_but_not_from_a_single_one() -> None:
    fahrt = _fahrt(A)._replace(found={"Boots": {"Hide Boots (Dex/Int)": 1, "Silk Slippers (Int)": 2}})
    namen = shipping.names([fahrt], HAFEN, "Boots", A)
    assert list(namen) == ["Silk Slippers (Int)", "Hide Boots (Dex/Int)"]
    assert shipping.shared(namen) == "Int"
    assert shipping.shared({"Hide Boots (Dex/Int)": 1}) == ""
    assert shipping.shared({"Hide Boots (Dex)": 1, "Silk Slippers (Int)": 1}) == ""
    assert shipping.shared({"Gold Ring": 5}) == ""


# --- Aufträge ----------------------------------------------------------------- #

def test_three_orders_offer_three_ports_and_different_goods() -> None:
    auftraege = shipping.orders([])
    assert len({o.port for o in auftraege}) == len({o.cargo for o in auftraege}) == 3
    assert {o.cargo[0] in CROPS for o in auftraege} == {True, False}
    assert shipping.orders([]) == auftraege                         # nicht jedes Mal andere
    assert shipping.orders([], 1) != auftraege


def test_taking_one_order_leaves_the_others_alone() -> None:
    erst, *rest = shipping.orders([])
    fahrt = _fahrt(erst.cargo, hafen=erst.port, state=AT_SEA)
    danach = shipping.orders([fahrt], stehen=[erst, *rest])
    assert danach[:2] == rest and len(danach) == 3
    assert (danach[2].port, danach[2].cargo) != (erst.port, erst.cargo)


def test_a_known_good_rides_along_with_an_unknown_one() -> None:
    """Der zweite Beweis kostet so keine eigene Fahrt."""
    fahrten = [_fahrt(M, "Belts")]
    auftrag = next(o for r in range(200) for o in shipping.orders(fahrten, r)
                   if o.port == HAFEN and o.cargo[0] in CROPS)
    assert auftrag.cargo[1] == M and "Two questions" in auftrag.reason
    unterwegs = [*fahrten, _fahrt(M, state=AT_SEA, h=1)]
    assert all(M not in o.cargo for r in range(60) for o in shipping.orders(unterwegs, r)
               if o.port == HAFEN)


def test_following_the_orders_explores_the_whole_map() -> None:
    """Mit einer erfundenen Welt: je Ware und Hafen eine Art. Am Ende ist alles
    sicher, nichts davon falsch, und kein Auftrag steht mehr da."""
    welt = {(w, h): f"Art {i}" for i, (w, h) in enumerate((w, h) for w in GOODS for h in PORTS)}
    fahrten: list[Voyage] = []
    while auftraege := shipping.orders(fahrten):
        o = auftraege[0]
        fahrten.append(_fahrt(o.cargo, *{welt[w, o.port] for w in o.cargo}, hafen=o.port, h=len(fahrten)))
        assert len(fahrten) < 130
    wissen = shipping.knowledge(fahrten)
    assert wissen.count(CONFIRMED) == len(welt) == 60
    assert all(set(wissen.cells[ort].kinds) == {art} for ort, art in welt.items())
    assert len(fahrten) < 100                       # ohne Beiladung wären es 120
    assert shipping.rank(wissen) == ("Legend of the Seas", None)


def test_titles_grow_with_the_map() -> None:
    assert shipping.rank(shipping.knowledge([])) == ("Landlubber", 1)
    assert shipping.rank(shipping.knowledge([_fahrt(A, "Flasks")])) == ("Deckhand", 5)


# --- Logbuch ------------------------------------------------------------------- #

def test_the_logbook_survives_and_ruthless_has_its_own() -> None:
    fahrt = _fahrt(A, "Flasks")
    assert shipping_log.put(KONTO, LIGA, fahrt)
    assert shipping_log.put(KONTO, "SSF R Covens", fahrt._replace(league="SSF R Covens", port=PORTS[1]))
    assert shipping_log.load(KONTO, "Standard").voyages == (fahrt,)         # gilt über Ligen hinweg
    assert [f.port for f in shipping_log.load(KONTO, "Ruthless Covens").voyages] == [PORTS[1]]
    assert shipping_log.leagues(KONTO) == [LIGA, "SSF R Covens"]
    assert shipping_log.put(KONTO, LIGA, fahrt._replace(state=LOST))        # ersetzt, nicht doppelt
    assert [f.state for f in shipping_log.load(KONTO, LIGA).voyages] == [LOST]


def test_a_new_chapter_empties_the_map_but_not_the_file() -> None:
    assert not shipping_log.new_chapter(KONTO, LIGA)                        # nichts da
    shipping_log.put(KONTO, LIGA, _fahrt(A, "Flasks"))
    shipping_log.put(KONTO, LIGA, _fahrt(B, state=AT_SEA, h=1))
    assert shipping_log.new_chapter(KONTO, LIGA, T0)
    jetzt = shipping_log.load(KONTO, LIGA)
    assert (jetzt.number, jetzt.started, [f.cargo for f in jetzt.voyages]) == (2, T0, [(B,)])
    datei = json.loads(shipping_log.path(KONTO, LIGA).read_text(encoding="utf-8"))
    assert [len(k["voyages"]) for k in datei["chapters"]] == [1, 1]


def test_an_unreadable_logbook_is_never_overwritten() -> None:
    pfad = shipping_log.path(KONTO, LIGA)
    pfad.parent.mkdir(parents=True, exist_ok=True)
    pfad.write_text('{"chapters": [{"sta', encoding="utf-8")
    assert not shipping_log.put(KONTO, LIGA, _fahrt(A))
    assert not shipping_log.new_chapter(KONTO, LIGA)
    assert pfad.read_text(encoding="utf-8") == '{"chapters": [{"sta'
    assert shipping_log.load(KONTO, LIGA).voyages == ()


# --- Was ankam ------------------------------------------------------------------ #

def _item(basis: str, id: str = "", platz: str = v.INVENTORY, stapel: int | None = None, **mehr) -> Item:
    return Item.model_validate({"id": id or basis, "typeLine": basis, "baseType": basis, "inventoryId": platz,
                                "frameType": 5 if stapel else 2, "stackSize": stapel, **mehr})


def _braucht(*attribute: str) -> dict:
    return {"requirements": [{"name": a, "values": [["50", 0]], "displayMode": 1} for a in attribute],
            "properties": [{"name": "Armour", "values": [["90", 0]], "displayMode": 0}]}


@pytest.mark.parametrize(("item", "art"), [
    (_item("Gold Ring"), ("Rings", "Gold Ring")),
    (_item("Hydrascale Boots", **_braucht("Str", "Dex")), ("Boots", "Hydrascale Boots (Str/Dex)")),
    (_item("Runic Sabatons", properties=[{"name": "Ward", "values": [["90", 0]], "displayMode": 0}]),
     ("Boots", "Runic Sabatons (Ward)")),
    (_item("Eventuality Rod", properties=[{"name": "Warstaff", "values": [], "displayMode": 0}]),
     ("Staves", "Eventuality Rod")),
    (_item("Chaos Orb", stapel=3), ("Currency", "Chaos Orb")),
    (_item("Tattoo of the Probe", stapel=1, properties=[
        {"name": "Stack Size", "values": [["1/10", 0]], "displayMode": 0},
        {"name": "Replaces one {0} Passive Skill", "values": [["Small Dexterity", 0]], "displayMode": 3}]),
     ("Tattoos", "Tattoo of the Probe (Dexterity)")),
    (_item("Runegraft of the Probe", stapel=1), ("Runegrafts", "Runegraft of the Probe")),
    (_item("Gold Ring", name="Ventor's Gamble", frameType=3), (shipping.UNIQUES, "Ventor's Gamble")),
    (_item("Strange Thing"), (shipping.OTHER, "Strange Thing")),
])
def test_everything_gets_a_kind(item, art) -> None:
    assert v.classify(item) == art


def test_only_what_is_new_in_the_inventory_counts() -> None:
    vorher = [_item("Gold Ring", "r1"), _item("Chaos Orb", "c", stapel=5), _item("Paua Amulet", "a", "Amulet")]
    nachher = [_item("Gold Ring", "r1"), _item("Gold Ring", "r2"), _item("Chaos Orb", "c", stapel=9),
               _item("Paua Amulet", "a"), _item("Jade Amulet", "j", "Amulet"), _item("Coral Ring", "alt")]
    assert v.arrived(vorher, nachher, truhe=["alt"]) == {
        "Rings": {"Gold Ring": 1}, "Currency": {"Chaos Orb": 4}}


def _besuch() -> v.Visit:
    b = v.Visit()
    b.zone(v.AREA, True, 0)
    assert b.here and not b.items("PeterM", LIGA, [_item("Gold Ring", "r1")], jetzt=5)
    return b


def test_a_visit_is_the_difference_between_coming_and_going() -> None:
    b = _besuch()
    b.zone("1_1_town", True, 600)
    assert b.waiting and b.results == []
    assert not b.items("WitchOfPeter", LIGA, [_item("Coral Ring", "x")], jetzt=601)     # wer anders
    assert not b.items("PeterM", LIGA, [_item("Gold Ring", "r1")], jetzt=601)           # noch der alte Stand
    assert b.items("PeterM", LIGA, [_item("Gold Ring", "r1"), _item("Leather Belt", "g")], jetzt=605)
    gang, = b.results
    assert gang[:2] == (LIGA, {"Belts": {"Leather Belt": 1}}) and not b.waiting
    assert abs(datetime.now() - gang.left) < timedelta(seconds=30)
    assert b.next("Standard", bool) is None and b.next(LIGA, lambda _w: False) is None
    assert b.take(LIGA, bool) == gang and b.results == []


def test_hideout_and_straight_back_loses_nothing() -> None:
    """Peter, 2026-12-27: /hideout und /kingsmarch. Der neue Stand kommt erst,
    wenn man schon zurück ist, und gilt zugleich als Anfang für das nächste
    Schiff."""
    ring, guertel, amulett = _item("Gold Ring", "r1"), _item("Leather Belt", "g"), _item("Jade Amulet", "j")
    b = _besuch()
    b.zone("HideoutProbe", True, 600)
    b.zone(v.AREA, True, 603)
    assert b.items("PeterM", LIGA, [ring, guertel], jetzt=604)
    b.zone("HideoutProbe", True, 700)
    assert b.items("PeterM", LIGA, [ring, guertel, amulett], jetzt=701)
    # Wieder zurück, diesmal ohne frischen Stand: Der vom Hideout gilt.
    b.zone(v.AREA, True, 703)
    b.zone("HideoutProbe", True, 800)
    assert b.items("PeterM", LIGA, [amulett, _item("Coral Ring", "k")], jetzt=801)
    assert [g.found for g in b.results] == [{"Belts": {"Leather Belt": 1}}, {"Amulets": {"Jade Amulet": 1}},
                                          {"Rings": {"Coral Ring": 1}}]


def test_what_was_seen_in_town_still_counts_after_a_quick_return() -> None:
    b = _besuch()
    b.items("PeterM", LIGA, [_item("Gold Ring", "r1"), _item("Leather Belt", "g")], jetzt=300)
    b.zone("HideoutProbe", True, 600)
    b.zone(v.AREA, True, 603)
    assert b.items("PeterM", LIGA, [_item("Gold Ring", "r1")], jetzt=604)     # Gürtel schon im Fach
    assert b.next(LIGA, bool).found == {"Belts": {"Leather Belt": 1}}


def test_the_state_may_still_come_when_a_map_begins() -> None:
    b = _besuch()
    b.zone("HideoutProbe", True, 600)
    b.zone("MapWorldsProbe", False, 620)
    assert b.items("PeterM", LIGA, [_item("Leather Belt", "g")], jetzt=621)


def test_what_was_stored_in_the_hideout_does_not_hide_the_next_load() -> None:
    b = _besuch()
    b.zone("HideoutProbe", True, 600)
    assert b.items("PeterM", LIGA, [_item("Chaos Orb", "c", stapel=10)], jetzt=601)
    b.zone(v.AREA, True, 620)                           # die zehn liegen jetzt in der Truhe
    assert b.needs_start
    b.items("PeterM", LIGA, [], jetzt=700)              # kommt spät, ist aber der Anfang
    assert not b.needs_start
    b.zone("HideoutProbe", True, 800)
    assert b.items("PeterM", LIGA, [_item("Chaos Orb", "d", stapel=8)], jetzt=801)
    assert b.results[-1].found == {"Currency": {"Chaos Orb": 8}}


def test_the_load_before_does_not_swallow_the_next_one() -> None:
    """Peter, 2026-12-30: "Bis auf die Town Portal Scrolls kommt alles aus dem
    Schiff", gezeigt wurden 4 von 29. GGG zeigte in Kingsmarch noch die vorige
    Ladung, die da schon in der Truhe lag."""
    rollen = _item("Portal Scroll", "p", stapel=35)
    erste = [rollen, _item("Chaos Orb", "c1", stapel=12), _item("Orb of Alchemy", "a1", stapel=20),
             _item("Orb of Scouring", "s1", stapel=3)]
    b = _besuch()
    b.zone("HideoutProbe", True, 600)
    assert b.items("PeterM", LIGA, erste, jetzt=601)
    b.zone(v.AREA, True, 605)
    b.items("PeterM", LIGA, erste, jetzt=606)           # veraltet, auch beim zweiten Mal
    b.items("PeterM", LIGA, erste, jetzt=628)
    b.zone("HideoutProbe", True, 655)
    assert b.items("PeterM", LIGA, [rollen, _item("Chaos Orb", "c2", stapel=8),
                                    _item("Orb of Alchemy", "a2", stapel=6),
                                    _item("Orb of Scouring", "s2", stapel=4)], jetzt=656)
    assert b.results[-1].found == {"Currency": {"Chaos Orb": 8, "Orb of Alchemy": 6, "Orb of Scouring": 4}}


def test_a_kept_stack_that_is_split_or_grows_counts_once() -> None:
    vorher = [_item("Chaos Orb", "c", stapel=10), _item("Regal Orb", "r", stapel=4)]
    nachher = [_item("Chaos Orb", "c", stapel=6), _item("Chaos Orb", "neu", stapel=4),
               _item("Regal Orb", "r", stapel=9), _item("Regal Orb", "r2", stapel=2)]
    assert v.arrived(vorher, nachher) == {"Currency": {"Regal Orb": 7}}


def test_a_map_in_between_makes_the_last_state_useless() -> None:
    b = _besuch()
    b.zone("MapWorldsProbe", False, 600)
    b.zone(v.AREA, True, 900)                           # die Beute kennt noch niemand
    b.items("PeterM", LIGA, [_item("Leather Belt", "g")], jetzt=1000)
    b.zone("HideoutProbe", True, 1100)
    assert not b.items("PeterM", LIGA, [_item("Leather Belt", "g")], jetzt=1101) and b.results == []


def test_loot_of_the_next_map_is_not_a_reward() -> None:
    b = _besuch()
    b.zone("MapWorldsProbe", False, 600)
    b.zone("1_1_town", True, 900)
    assert not b.items("PeterM", LIGA, [_item("Leather Belt", "g")], jetzt=901)
    assert b.results == [] and not b.waiting


def test_a_late_arrival_state_moves_the_baseline_and_a_later_one_counts() -> None:
    """GGG zeigt nach der Ankunft manchmal erst den Stand davor. Was später in
    der Stadt auftaucht und beim Gehen schon eingelagert ist, zählt."""
    b = _besuch()
    b.items("PeterM", LIGA, [_item("Beute", "b")], jetzt=20)
    b.items("PeterM", LIGA, [_item("Beute", "b"), _item("Leather Belt", "g")], jetzt=300)
    b.zone("1_1_town", True, 600)
    assert b.items("PeterM", LIGA, [_item("Beute", "b")], jetzt=601)
    assert b.next(LIGA, bool).found == {"Belts": {"Leather Belt": 1}}


def test_the_listener_asks_once_more_when_it_was_too_soon(monkeypatch) -> None:
    antworten, spaeter = [], []
    monkeypatch.setattr(live.QTimer, "singleShot", lambda ms, tun: spaeter.append(tun))
    kontext = SimpleNamespace(request_items=lambda: antworten.append(1) or False, league_items=lambda liga: [],
                              price_index=lambda liga: None)
    ohr = live.KingsmarchListener(lambda: None)
    ohr.zone_changed(kontext, ZoneChange("Kingsmarch", v.AREA, ""))
    ohr.items_updated(kontext, ItemsUpdate("PeterM", LIGA, [], None))
    spaeter.pop()()                                     # der Anfang ist da: nichts zu holen
    assert len(antworten) == 1
    ohr.zone_changed(kontext, ZoneChange("My Hideout", "HideoutProbe", v.AREA))
    spaeter.pop()()
    assert len(antworten) == 3 and spaeter == []        # ein zweites Mal, nicht endlos
    ohr.items_updated(kontext, ItemsUpdate("PeterM", LIGA, [_item("Leather Belt", "g")], []))
    ohr.zone_changed(kontext, ZoneChange("Kingsmarch", v.AREA, "HideoutProbe"))
    spaeter.pop()()                                     # der Anfang fehlt noch
    assert len(antworten) == 5


def test_the_listener_asks_for_items_and_knows_the_stash() -> None:
    gebeten, gemeldet = [], []
    kontext = SimpleNamespace(
        request_items=lambda: gebeten.append(1) or True, price_index=lambda liga: None,
        league_items=lambda liga: [ItemPlace(_item("Coral Ring", "alt", "Stash1"), "Dump", 1, ""),
                                   ItemPlace(_item("Leather Belt", "g"), "PeterM", None, None)])
    ohr = live.KingsmarchListener(lambda: gemeldet.append(1))
    ohr.zone_changed(kontext, ZoneChange("Lioneye's Watch", "1_1_town", ""))
    assert gebeten == gemeldet == []
    ohr.zone_changed(kontext, ZoneChange("Kingsmarch", v.AREA, "1_1_town"))
    ohr.items_updated(kontext, ItemsUpdate("PeterM", LIGA, [], None))
    ohr.zone_changed(kontext, ZoneChange("Lioneye's Watch", "1_1_town", v.AREA))
    ohr.items_updated(kontext, ItemsUpdate("PeterM", LIGA, [_item("Coral Ring", "alt"),
                                                            _item("Leather Belt", "g")], []))
    assert [g[:2] for g in ohr.visit.results] == [(LIGA, {"Belts": {"Leather Belt": 1}})]
    assert len(gebeten) == 2 and len(gemeldet) == 3


# --- Der Reiter ------------------------------------------------------------------ #

@pytest.fixture
def panel(qapp):
    p = sp.ShippingPanel(lambda: LIGA, lambda: KONTO)
    yield p
    p.deleteLater()


def _gang(liga: str, fund, nach: timedelta = timedelta(0)) -> v.Trip:
    return v.Trip(liga, fund, datetime.now() + timedelta(seconds=1) + nach)


def _zu_sehen(k, panel) -> bool:
    while k is not panel:
        if k.isHidden():
            return False
        k = k.parentWidget()
    return True


def _knoepfe(panel, text: str) -> list[QPushButton]:
    return [k for k in panel.findChildren(QPushButton) if text in k.text() and _zu_sehen(k, panel)]


def _texte(panel) -> str:
    return " ".join(k.text() for k in panel.findChildren(QLabel) if _zu_sehen(k, panel))


def test_what_a_port_wants_stands_at_the_order_and_on_the_map(panel) -> None:
    """Peter, 2026-12-27: "die Boni der einzelnen Häfen beim Mouse-Over"."""
    ware, hafen = CROPS[-1], PORTS[-1]
    assert "⭐" not in _texte(panel) and "press the key" in panel.map.horizontalHeaderItem(0).toolTip()
    zelle = GOODS.index(ware), len(PORTS) - 1
    ports.put(KONTO, LIGA, ports.Port(hafen, (ports.Wish(ware, 0, 45000, 60),), datetime.now()))
    panel.refresh()
    panel._runde = 0
    panel._stand = None
    panel.refresh()
    assert (panel.orders[0].cargo[0], panel.orders[0].port) == (ware, hafen)
    assert f"⭐ {hafen} wants {ware}: +60%, 0 of 45,000 so far (read " in _texte(panel)
    assert "⭐ +60%" in panel.map.item(*zelle).text()
    assert f"{hafen} wants {ware}" in panel.map.item(*zelle).toolTip()
    # Unlesbare Zahlen werden nicht erfunden.
    ports.put(KONTO, LIGA, ports.Port(hafen, (ports.Wish(ware, None, 45000, None),), datetime.now()))
    panel.refresh()
    assert f"{hafen} wants {ware}: +? (read " in _texte(panel)


def test_three_clicks_take_a_voyage_from_the_order_to_the_map(panel) -> None:
    auftrag = panel.orders[0]
    ware, hafen = auftrag.cargo[0], auftrag.port
    assert auftrag.port in _texte(panel) and ware in _texte(panel)
    _knoepfe(panel, "Sent")[0].click()
    fahrt, = shipping_log.load(KONTO, LIGA).voyages
    assert (fahrt.port, fahrt.cargo, fahrt.state, fahrt.league) == (hafen, (ware,), AT_SEA, LIGA)
    zelle = panel.map.item(GOODS.index(ware), PORTS.index(hafen))
    assert zelle.text() == "? ⛵"
    panel.visit.results = [_gang(LIGA, {"Flasks": {"Ruby Flask": 2}, "Jewels": {"Cobalt Jewel": 1}})]
    panel.visit_changed()
    assert "Flasks ×2, Jewels ×1" in panel.arrival.text()
    _knoepfe(panel, "Rewards taken")[0].click()
    assert panel.arrival.isHidden() and list(panel.chips) == ["Flasks", "Jewels"]
    panel.chips["Jewels"].click()                       # das war nicht vom Schiff
    panel.save_button.click()
    fahrt, = shipping_log.load(KONTO, LIGA).voyages
    assert (fahrt.state, fahrt.found) == (BACK, {"Flasks": {"Ruby Flask": 2}})
    zelle = panel.map.item(GOODS.index(ware), PORTS.index(hafen))
    assert zelle.text() == "❔ Flasks" and "2 × Ruby Flask" in zelle.toolTip()
    assert panel.visit.results == [] and panel.want.currentText() == "Flasks"
    assert hafen in panel.answer.text() and ware in panel.answer.text()


def test_the_result_appears_by_itself_while_waiting(panel) -> None:
    panel.send(HAFEN, (A,))
    panel.visit.here = True
    panel.collect(panel.voyages[0].sent)
    assert "leave Kingsmarch" in panel.step.text().replace("<b>", "") and not panel.save_button.isEnabled()
    panel.visit.here, panel.visit.results = False, [_gang(LIGA, {"Rings": {"Gold Ring": 1}})]
    panel.visit_changed()
    assert list(panel.chips) == ["Rings"] and panel.save_button.isEnabled()


def test_a_big_load_takes_several_trips(panel) -> None:
    """Peter, 2026-12-27: "dass man nicht nur einmal zum Identifizieren ins
    Hideout portet und zurück kommt"."""
    panel.send(HAFEN, (A,))
    panel.visit.results = [_gang(LIGA, {"Rings": {"Gold Ring": 2}, "Jewels": {"Cobalt Jewel": 1}}),
                           _gang(LIGA, {"Rings": {"Gold Ring": 1, "Coral Ring": 4}})]
    panel.collect(panel.voyages[0].sent)                # zwei Gänge lagen schon bereit
    panel.chips["Jewels"].click()
    panel.visit.results.append(_gang(LIGA, {"Belts": {"Leather Belt": 1}}))
    panel.visit_changed()                               # ein dritter, während es offen ist
    assert "3 trips" in panel.step.text() and not panel.chips["Jewels"].isChecked()
    panel.save_button.click()
    assert panel.voyages[0].found == {"Rings": {"Gold Ring": 3, "Coral Ring": 4},
                                      "Belts": {"Leather Belt": 1}}
    assert panel.visit.results == []


def test_the_last_trip_can_belong_to_the_next_ship(panel) -> None:
    panel.send(HAFEN, (A,))
    panel.send(PORTS[1], (B,))
    panel.visit.results = [_gang(LIGA, {"Rings": {"Gold Ring": 1}})]
    panel.collect(panel.voyages[0].sent)
    assert _knoepfe(panel, "another ship") == []
    panel.visit.results.append(_gang(LIGA, {"Belts": {"Leather Belt": 1}}))
    panel.visit_changed()
    _knoepfe(panel, "another ship")[0].click()
    panel.visit_changed()                               # zurück nach Kingsmarch
    assert list(panel.chips) == ["Rings"] and "is empty" in panel.step.text()
    panel.save_button.click()
    panel.collect(panel.voyages[1].sent)
    panel.save_button.click()
    assert [list(f.found) for f in panel.voyages] == [["Rings"], ["Belts"]]


def test_not_yet_puts_every_trip_back_in_its_place(panel) -> None:
    panel.send(HAFEN, (A,))
    gaenge = [_gang(LIGA, {"Rings": {"Gold Ring": 1}}), _gang(LIGA, {"Belts": {"Leather Belt": 1}})]
    panel.visit.results = list(gaenge)
    panel.collect(panel.voyages[0].sent)
    _knoepfe(panel, "Not yet")[0].click()
    assert panel.visit.results == gaenge


def test_switching_ships_keeps_what_was_compared(panel) -> None:
    panel.send(HAFEN, (A,))
    panel.send(PORTS[1], (B,))
    panel.visit.results = [_gang(LIGA, {"Rings": {"Gold Ring": 1}})]
    panel.collect(panel.voyages[0].sent)
    panel.add_kind("Belts")                             # von Hand: gehört nur hierher
    panel.collect(panel.voyages[1].sent)
    assert list(panel.chips) == ["Rings"]


def test_a_visit_in_another_league_is_not_offered(panel) -> None:
    panel.send(HAFEN, (A,))
    panel.visit.results = [_gang("Standard", {"Rings": {"Gold Ring": 1}})]
    panel.visit_changed()
    assert panel.arrival.isHidden()
    panel.collect(panel.voyages[0].sent)
    assert panel.chips == {}


def test_map_rewards_are_not_offered_while_no_ship_can_be_back(panel) -> None:
    """Peter, 2026-12-28: "Das Reenter in Kingsmarch hat den Shipping-Event
    getriggert, ist aber Map-Belohnung". Auch nach der Rückkehr des Schiffs
    gehört dieser Gang nicht dazu."""
    jetzt = datetime.now()
    fahrt = Voyage(jetzt - timedelta(hours=2), LIGA, HAFEN, (A,), due=jetzt + timedelta(hours=1))
    shipping_log.put(KONTO, LIGA, fahrt)
    panel.refresh()
    karte = _gang(LIGA, {"Rings": {"Gold Ring": 1}})
    panel.visit.results = [karte]
    panel.visit_changed()
    assert panel.arrival.isHidden() and panel.not_a_ship.isHidden()
    panel.collect(fahrt.sent)
    assert panel.chips == {} and f"not back before {fahrt.due:%H:%M}" in panel.step.text()
    panel.visit.results.append(_gang(LIGA, {"Belts": {"Leather Belt": 1}}, timedelta(hours=1)))
    panel.visit_changed()                               # der Gang nach der Rückkehr
    assert list(panel.chips) == ["Belts"] and panel.visit.results == [karte]


def test_what_was_carried_before_the_ship_left_is_not_its_reward(panel) -> None:
    panel.visit.results = [_gang(LIGA, {"Rings": {"Gold Ring": 1}}, -timedelta(minutes=5))]
    panel.send(HAFEN, (A,))
    assert panel.arrival.isHidden()


def test_a_find_from_elsewhere_can_be_waved_off(panel) -> None:
    panel.send(HAFEN, (A,))
    guertel = _gang(LIGA, {"Belts": {"Leather Belt": 1}})
    ring = _gang(LIGA, {"Rings": {"Gold Ring": 1}})
    panel.visit.results = [ring, guertel]
    panel.visit_changed()
    panel.not_a_ship.click()
    # Für den Reiter "Maps" bleibt es stehen.
    assert panel.visit.results == [ring._replace(ship=False), guertel] and "Belts" in panel.arrival.text()
    panel.not_a_ship.click()
    assert panel.arrival.isHidden() and panel.not_a_ship.isHidden() and panel.voyages[0].state == AT_SEA


def test_without_a_comparison_kinds_are_picked_by_hand(panel) -> None:
    panel.send(HAFEN, (A,))
    panel.collect(panel.voyages[0].sent)
    assert "not seen anything" in panel.step.text()
    panel.add_kind("Belts")
    panel.add_kind("Rings")
    panel.chips["Belts"].click()
    panel.add_kind("Quivers")                           # Weggeklicktes bleibt weg
    assert not panel.chips["Belts"].isChecked()
    panel.visit.results = [_gang(LIGA, {"Jewels": {"Cobalt Jewel": 1}})]
    panel.visit_changed()                               # kommt dazu, überschreibt nichts
    panel.save_button.click()
    assert set(panel.voyages[0].found) == {"Rings", "Quivers", "Jewels"}


def test_lost_and_never_left_leave_the_list_but_stay_in_the_file(panel) -> None:
    panel.send(HAFEN, (A,))
    panel.send(HAFEN, (B,))
    _knoepfe(panel, "Lost")[0].click()
    _knoepfe(panel, "Never left")[0].click()
    assert [f.state for f in shipping_log.load(KONTO, LIGA).voyages] == [LOST, shipping.CANCELLED]
    assert _knoepfe(panel, "Rewards taken") == []


def test_an_ordinary_shipment_counts_too(panel) -> None:
    assert panel.other.isHidden()
    panel.other_button.setChecked(True)
    assert not panel.other.isHidden() and not panel.other_send.isEnabled()
    panel.other_port.setCurrentText(PORTS[3])
    panel.other_goods[N].click()
    panel.other_goods[C].click()
    panel.other_send.click()
    fahrt = panel.voyages[-1]
    assert (fahrt.port, set(fahrt.cargo)) == (PORTS[3], {C, N}) and panel.other.isHidden()


def test_other_orders_really_are_others(panel) -> None:
    vorher = panel.orders
    _knoepfe(panel, "Other orders")[0].click()
    assert panel.orders != vorher and len(panel.orders) == 3


def test_a_new_chapter_asks_first(panel, monkeypatch) -> None:
    assert not panel.chapter_button.isEnabled()
    shipping_log.put(KONTO, LIGA, _fahrt(A, "Flasks"))
    panel.refresh()
    antwort = [QMessageBox.StandardButton.No]
    monkeypatch.setattr(QMessageBox, "question", lambda *a: antwort[0])
    panel.chapter_button.click()
    assert panel.known.count(SUSPECTED) == 1
    antwort[0] = QMessageBox.StandardButton.Yes
    panel.chapter_button.click()
    assert panel.known.count(SUSPECTED) == 0 and panel.chapter.number == 2


def test_the_map_shows_the_port_itself_open_questions_and_changes(panel) -> None:
    for f in (_fahrt(A, "Flasks", "Jewels"), _fahrt(M, "Quivers", "Jewels", h=1),
              _fahrt((B, C), "Rings", h=2), _fahrt(A, "Flasks", h=3),
              *(_fahrt(A, "Belts", h=5 + i) for i in range(2))):
        shipping_log.put(KONTO, LIGA, f)
    panel.refresh()
    spalte = [panel.map.item(z, 0).text() for z in range(len(GOODS) + 1)]
    assert spalte[-1] == "Jewels"
    assert spalte[GOODS.index(B)] == "? (Rings)" == spalte[GOODS.index(C)]
    assert spalte[GOODS.index(A)].startswith("⚠ ")
    assert spalte[GOODS.index(M)] == "❔ Quivers"


def test_a_logbook_that_cannot_be_saved_says_so(panel, monkeypatch) -> None:
    monkeypatch.setattr(shipping_log, "put", lambda *a: False)
    panel.send(HAFEN, (A,))
    assert "could not be saved" in panel.arrival.text() and not panel.arrival.isHidden()


def test_no_finding_is_given_away() -> None:
    """Weder die Hilfe noch der Quelltext nennen, was eine Ware bringt."""
    from pvx_kingsmarch.help_text import HELP
    kapitel = HELP[HELP.index("<b>Shipping</b>"):]
    assert not [k for k in v.KINDS if k in kapitel]
