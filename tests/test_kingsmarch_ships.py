"""Schiffe auf See lesen, ihre Fahrten eintragen und Bescheid sagen (§4.99).

Peters Bild liegt nicht im Repo; ``_hafenbild`` zeichnet die Karten nach: Zahlen
aus den Vorlagen des Ziffernlesers, Symbole aus denen der Waren."""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest
from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import QPushButton

from poe_view.extras import api
from poe_view.extras.api import Word, ZoneChange
from pvx_kingsmarch import clock, live, ships, shipping, shipping_log, stock
from pvx_kingsmarch import shipping_panel as sp
from pvx_kingsmarch.shipping import AT_SEA, BACK, METALS, PORTS, ROWS, Stock, Voyage
from pvx_kingsmarch.ships import Found, Ship, read_ships
from tests.test_kingsmarch_ports import _breit, _schreibe
from tests.test_kingsmarch_recruits import _grau, panel, welt  # noqa: F401
from tests.test_kingsmarch_stock import _lager

KONTO, LIGA = "TestAccount#1234", "Covens"
T0 = datetime(2026, 12, 27, 23, 48)
M, N = METALS[:2]
BARREN_M = next(i for i, z in enumerate(ROWS) if z == next(r for r in ROWS if r.good == M and r.form == "bars"))
BARREN_N = next(i for i, z in enumerate(ROWS) if z == next(r for r in ROWS if r.good == N and r.form == "bars"))
ERZ_M = next(i for i, z in enumerate(ROWS) if z.good == M and z.form != "bars")
DUST = len(ROWS)
KARTEN = [(PORTS[0], (2, 23, 21), [(BARREN_M, 1000)]),
          (PORTS[1], (1, 46, 23), [(BARREN_N, 1667), (ERZ_M, 278), (DUST, 45)]),
          None]


def _symbol(maler: QPainter, nummer: int, x: int, y: int) -> None:
    werte = ships._VORLAGEN[nummer]
    for k in range(49):
        rg, gb = werte[2 * k], werte[2 * k + 1]
        gruen = 128 - (rg - gb) // 2
        maler.fillRect(x + 3 + k % 7 * 4, y + 3 + k // 7 * 4, 4, 4, QColor(gruen + rg, gruen, gruen - gb))


def _hafenbild(karten=KARTEN, zeit: bool = True, liegt: str = "Docked") -> tuple[QImage, list[Word]]:
    """Das Bild und die Wörter, die Windows darauf fände; ``None`` = im Hafen."""
    bild = QImage(2560, 1440, QImage.Format.Format_RGB32)
    bild.fill(_grau(130))
    maler, woerter = QPainter(bild), []

    def wort(text: str, x: int, mitte: int) -> None:
        for teil in text.split():
            woerter.append(Word(teil, x - 90, mitte - 57 - 8, 9 * len(teil), 16))
            x += 9 * len(teil) + 6
    for k, karte in enumerate(karten):
        dy = 333 * k
        # Rechtsbündig wie im Spiel: Je länger das Wort, desto weiter links alles.
        zustand = liegt if karte is None else "At Sea"
        links = {"At Sea": 545, "Docked": 538, "Returned": 520}[zustand]
        wort("Ship", links - 112, 73 + dy)
        wort("Status:", links - 67, 73 + dy)
        wort(zustand, links, 73 + dy)
        if karte is None:
            continue
        hafen, dauer, ladung = karte
        wort(hafen, 138, 342 + dy)
        if zeit:
            for i, teil in enumerate(dauer):
                for j, ziffer in enumerate(f"{teil:02}"):
                    _schreibe(maler, int(ziffer), 292 + 24 * i + 10 * j, 336 + dy, _grau(30))
        for i, (nummer, zahl) in enumerate(ladung):
            links, oben = (379, 412) if i % 2 == 0 else (490, 524), 140 + dy + 40 * (i // 2)
            _symbol(maler, nummer, links[0], oben - 12)
            if zahl is not None:
                _schreibe(maler, zahl, links[1] + 2, oben, _grau(30))
            else:
                maler.fillRect(links[1] + 2, oben, 30, 12, _grau(30))
    maler.end()
    return bild, woerter


def _lies(karten=KARTEN, jetzt: datetime = T0, **mehr) -> Found | None:
    bild, woerter = _hafenbild(karten, **mehr)
    return read_ships(bild, lambda _b: woerter, jetzt)


def _schiff(slot: int = 0, hafen: str = PORTS[0], ware: str = M, minuten: float | None = 120,
            zahl: int | None = 1000) -> Ship:
    return Ship(slot, hafen, None if minuten is None else T0 + timedelta(minutes=minuten),
                ((ware, "bars", zahl),))


def _eintragen(fahrten: list[Voyage], *schiffe: Ship, jetzt: datetime = T0) -> list[Voyage]:
    """Der neue Stand des Logbuchs."""
    neu = {f.sent: f for f in shipping.note_ships(fahrten, LIGA, schiffe, jetzt)}
    return [neu.pop(f.sent, f) for f in fahrten] + list(neu.values())


# --- Lesen -------------------------------------------------------------------- #

def test_port_cargo_and_time_are_read_from_the_cards() -> None:
    fund = _lies()
    assert fund.ships == (
        Ship(0, PORTS[0], T0 + timedelta(hours=2, minutes=23, seconds=21), ((M, "bars", 1000),)),
        Ship(1, PORTS[1], T0 + timedelta(hours=1, minutes=46, seconds=23),
             ((N, "bars", 1667), (M, ROWS[ERZ_M].form, 278))))          # Dust zählt nicht
    assert fund.complete and fund.ships[1].goods == (N, M)


def test_a_bigger_screen_moves_the_note() -> None:
    bild, woerter = _hafenbild()
    fund = read_ships(bild.scaledToHeight(2160), lambda _b: woerter, T0)
    assert [s.port for s in fund.ships] == list(PORTS[:2])
    assert fund.note == QRect(1854, 366, 705, 168)


def test_time_and_amounts_are_read_from_a_smaller_picture_too() -> None:
    bild, woerter = _hafenbild()
    klein = bild.scaledToHeight(1200, Qt.TransformationMode.SmoothTransformation)
    assert read_ships(klein, lambda _b: woerter, T0).ships == _lies().ships


def test_ships_in_the_harbour_are_not_at_sea_and_other_windows_have_none() -> None:
    for zustand in ("Docked", "Returned"):          # zurück, Belohnung noch an Bord
        fund = _lies([None, None, None], liegt=zustand)
        assert fund.free == 3
        assert fund.ships == () and fund.complete
    assert read_ships(_lager(), lambda _b: [Word("Shipment", 300, 20, 60, 16)], T0) is None


def test_an_unreadable_time_keeps_the_ship_without_a_return() -> None:
    fund = _lies(zeit=False)
    assert [s.due for s in fund.ships] == [None, None] and not fund.complete
    # 99 Minuten gibt es nicht: verlesen.
    assert _lies([(PORTS[0], (1, 99, 0), [(BARREN_M, 5)]), None, None]).ships[0].due is None


def test_a_ship_without_port_goods_or_status_is_reported_not_guessed() -> None:
    assert _lies([("Xyzzy", (1, 0, 0), [(BARREN_M, 1000)]), None, None]).unclear == (0,)
    assert _lies([(PORTS[0], (1, 0, 0), []), None, None]).unclear == (0,)
    bild, woerter = _hafenbild()
    ohne = [w for w in woerter if not (w.text in ("At", "Sea") and w.y < 100)]
    fund = read_ships(bild, lambda _b: ohne, T0)
    assert fund.unclear == (0,) and [s.slot for s in fund.ships] == [1]
    nur_at = [w for w in woerter if w.text != "Sea"]
    assert len(read_ships(bild, lambda _b: nur_at, T0).ships) == 2
    kurz = [w._replace(text="Doc") if w.text == "Docked" else w for w in woerter]       # Peters Bild
    assert read_ships(bild, lambda _b: kurz, T0).unclear == ()


def test_an_unknown_picture_is_no_good() -> None:
    bild, woerter = _hafenbild()
    maler = QPainter(bild)
    maler.fillRect(375, 124, 38, 40, QColor(30, 200, 30))
    maler.end()
    assert read_ships(bild, lambda _b: woerter, T0).unclear == (0,)


def test_every_good_is_told_from_the_others() -> None:
    for nummer in range(len(ROWS) + 1):
        bild = QImage(60, 60, QImage.Format.Format_RGB32)
        bild.fill(_grau(130))
        maler = QPainter(bild)
        _symbol(maler, nummer, 11, 9)
        maler.end()
        assert ships.good_at(ships.Colours(bild), 10, 10) == nummer


# --- Eintragen ---------------------------------------------------------------- #

def test_a_ship_is_entered_once_however_often_the_key_is_pressed() -> None:
    eins = _eintragen([], _schiff(0), _schiff(1, PORTS[1], N))
    assert [(f.port, f.cargo, f.state, f.ship) for f in eins] == [
        (PORTS[0], (M,), AT_SEA, 0), (PORTS[1], (N,), AT_SEA, 1)]
    assert len({f.sent for f in eins}) == 2 and all(f.sent < T0 for f in eins)
    # Zehn Minuten später, die Uhr ist beim Lesen um eine Sekunde versetzt.
    spaeter = T0 + timedelta(minutes=10)
    zwei = shipping.note_ships(eins, LIGA, [_schiff(0, minuten=120.02), _schiff(1, PORTS[1], N)], spaeter)
    assert zwei == []


def test_a_voyage_sent_by_hand_gets_its_return_and_amounts() -> None:
    von_hand = Voyage(T0 - timedelta(minutes=1), LIGA, PORTS[0], (M,))
    andere = Voyage(T0 - timedelta(minutes=2), "Standard", PORTS[1], (N,))
    [eine, zweite, dritte] = _eintragen([von_hand, andere], _schiff(0), _schiff(1, PORTS[1], N))
    assert eine == von_hand._replace(ship=0, due=T0 + timedelta(hours=2), load=((M, "bars", 1000),))
    assert zweite == andere and dritte.league == LIGA      # eine andere Liga geht sie nichts an


def test_same_port_and_cargo_after_the_return_is_a_new_voyage() -> None:
    alt = Voyage(T0 - timedelta(hours=3), LIGA, PORTS[0], (M,), ship=0, due=T0 - timedelta(hours=1))
    assert len(_eintragen([alt], _schiff(0))) == 2
    unterwegs = alt._replace(due=T0 + timedelta(hours=1))
    assert len(_eintragen([unterwegs], _schiff(0))) == 1
    assert len(_eintragen([unterwegs], _schiff(1))) == 2        # ein anderes Schiff, gleiche Ladung
    assert len(_eintragen([unterwegs], _schiff(0, ware=N))) == 2


def test_a_later_return_is_announced_again_and_nothing_known_gets_lost() -> None:
    alt = Voyage(T0, LIGA, PORTS[0], (M,), ship=0, due=T0 - timedelta(minutes=1), told=True,
                 load=((M, "bars", 1000),))
    [neu] = _eintragen([alt], _schiff(0, minuten=30))
    assert neu.due == T0 + timedelta(minutes=30) and not neu.told
    assert _eintragen([alt], _schiff(0, minuten=None, zahl=None)) == [alt]


def test_the_log_keeps_the_new_fields_and_reads_old_files() -> None:
    f = _eintragen([], _schiff(0, zahl=None))[0]._replace(told=True)
    assert shipping_log.put(KONTO, LIGA, f)
    assert shipping_log.load(KONTO, LIGA).voyages == (f,)
    pfad = shipping_log.path(KONTO, LIGA)

    def ohne(wert):
        if isinstance(wert, dict):
            return {k: ohne(v) for k, v in wert.items() if k not in ("ship", "due", "load", "told")}
        return [ohne(v) for v in wert] if isinstance(wert, list) else wert
    pfad.write_text(json.dumps(ohne(json.loads(pfad.read_text(encoding="utf-8")))), encoding="utf-8")
    assert shipping_log.load(KONTO, LIGA).voyages == (Voyage(f.sent, LIGA, PORTS[0], (M,)),)


def test_what_a_ship_took_is_subtracted_from_the_stock() -> None:
    zahlen = [0] * len(ROWS)
    zahlen[BARREN_M], zahlen[ERZ_M], zahlen[BARREN_N] = 1500, 80, 700
    lager = Stock(T0, tuple(zahlen), 0)
    f = Voyage(T0 + timedelta(minutes=1), LIGA, PORTS[0], (M,), load=((M, "bars", 1000),))
    rest = shipping.available(lager, [f], LIGA)
    assert [rest[ROWS[i]] for i in (BARREN_M, ERZ_M, BARREN_N)] == [500, 80, 700]
    assert shipping.sent_since(lager, [f], LIGA) == set()
    unklar = f._replace(load=((M, "bars", None),))              # dann zählt die Ware gar nicht
    assert shipping.available(lager, [unklar], LIGA)[ROWS[BARREN_M]] == 0
    assert shipping.sent_since(lager, [unklar], LIGA) == {M}
    vorher = f._replace(sent=T0 - timedelta(seconds=9))
    assert shipping.available(lager, [vorher], LIGA)[ROWS[BARREN_M]] == 1500


# --- Die Taste im Harbour ----------------------------------------------------- #

@pytest.fixture
def aufgehoben(monkeypatch):
    bilder: list[str] = []
    monkeypatch.setattr(api, "keep_image", lambda bild, fehlt, prefix="": bilder.append(prefix))
    return bilder


def test_one_press_enters_the_voyages(panel, welt, aufgehoben) -> None:  # noqa: F811
    bild, _woerter = _hafenbild()
    welt["bild"], welt["schiffe"] = bild, _lies(jetzt=datetime.now())
    panel.read_now()
    panel.read_now()
    fahrten = shipping_log.load(panel._account(), LIGA).voyages
    assert [f.port for f in fahrten] == list(PORTS[:2]) and all(f.due for f in fahrten)
    assert "2 ships at sea" in panel.status.text() and aufgehoben == []
    assert PORTS[0] in panel.overlay.labels[0].text() and "back at" in panel.overlay.labels[0].text()


def test_a_ship_that_could_not_be_read_is_said_and_kept(panel, welt, aufgehoben) -> None:  # noqa: F811
    welt["bild"], _w = _hafenbild()
    welt["schiffe"] = _lies([("Xyzzy", (1, 0, 0), [(BARREN_M, 1000)]), None, None])
    panel.read_now()
    assert "1 of the ships could not be read" in panel.status.text() and aufgehoben == ["ship"]
    welt["schiffe"] = _lies([None, None, None])
    panel.read_now()
    assert "No ship at sea" in panel.status.text() and aufgehoben == ["ship"]


def test_the_stock_of_the_same_press_already_lacks_the_cargo(panel, welt) -> None:  # noqa: F811
    welt["bild"], welt["schiffe"] = _lager(), _lies([(PORTS[0], (1, 0, 0), [(BARREN_M, 10)]), None, None])
    panel.read_now()
    konto = panel._account()
    lager, fahrten = stock.load(konto, LIGA), list(shipping_log.load(konto, LIGA).voyages)
    assert len(fahrten) == 1
    assert shipping.available(lager, fahrten, LIGA)[ROWS[BARREN_M]] == lager.counts[BARREN_M]


def test_ships_in_the_harbour_get_their_orders_while_another_is_at_sea(panel, welt) -> None:  # noqa: F811
    """Peter, 2026-12-28: "Solange noch ein Schiff unterwegs ist, habe ich keine
    neuen Info Boxen im Harbour"."""
    gefragt = []
    panel._order_note = lambda frei: gefragt.append(frei) or "⚓ hin damit"
    welt["bild"], _w = _hafenbild()
    welt["schiffe"] = _lies([KARTEN[0], None, None])
    panel.read_now()
    assert [s.text() for s in panel.overlay.labels][0] == "⚓ hin damit" and gefragt == [2]
    assert not panel.overlay.labels[0].geometry().intersects(panel.overlay.labels[1].geometry())
    welt["schiffe"] = _lies([KARTEN[0], KARTEN[1], KARTEN[0]])
    panel.read_now()
    assert len(panel.overlay.labels) == 1 and gefragt == [2]       # alle unterwegs


# --- Der Reiter --------------------------------------------------------------- #

def test_the_list_shows_when_a_ship_is_back(qapp) -> None:
    jetzt = datetime.now()
    f = Voyage(jetzt - timedelta(hours=1), LIGA, PORTS[0], (M,), due=jetzt + timedelta(minutes=139, seconds=30))
    shipping_log.put(KONTO, LIGA, f)
    p = sp.ShippingPanel(lambda: LIGA, lambda: KONTO)
    [(label, _f)] = p.sea_labels
    assert "in 2:20 h" in label.text() and "sent" not in label.text()
    assert "next back at" in p._naechste()
    p.sea_labels = [(label, f._replace(due=jetzt - timedelta(minutes=1)))]
    p._zeiten()                                     # die Uhr läuft ohne Neuaufbau weiter
    assert "<b>back</b> since" in label.text()
    assert not sp.ShippingPanel(lambda: LIGA, lambda: "Other#1").sea_labels
    p._uhr.stop()


def test_a_return_after_midnight_is_only_a_time(qapp) -> None:
    bald, alt = datetime.now() + timedelta(hours=11), datetime.now() - timedelta(days=2)
    assert sp.ShippingPanel._uhrzeit(bald) == f"{bald:%H:%M}"
    assert sp.ShippingPanel._uhrzeit(alt) == f"{alt:%Y-%m-%d %H:%M}"


# --- Bescheid sagen ----------------------------------------------------------- #

@pytest.fixture
def uhr(qapp, monkeypatch):
    stand = SimpleNamespace(gong=0, status=[], neu=0, vorn=True, schilder=[])
    monkeypatch.setattr(api, "play_gong", lambda *a: setattr(stand, "gong", stand.gong + 1))
    monkeypatch.setattr(api, "game_is_foreground", lambda: stand.vorn)
    monkeypatch.setattr(clock.ShipClock, "_zeigen", lambda self, da: stand.schilder.append(len(da)))
    stand.kontext = SimpleNamespace(account_name=lambda: KONTO, current_league=lambda: LIGA,
                                    show_status=stand.status.append)
    stand.uhr = clock.ShipClock(lambda: setattr(stand, "neu", stand.neu + 1))
    stand.uhr.watch(stand.kontext)
    yield stand
    stand.uhr.stop()


def _faellig(minuten: float, **mehr) -> Voyage:
    f = Voyage(T0 - timedelta(hours=2, minutes=minuten), LIGA, PORTS[0], (M,), due=T0 - timedelta(minutes=minuten))
    shipping_log.put(KONTO, LIGA, f._replace(**mehr))
    return f


def test_a_ship_is_announced_once_when_it_is_back(uhr) -> None:
    f = _faellig(1)
    uhr.uhr.check(f.due - timedelta(seconds=1))
    assert uhr.gong == 0 and uhr.status == []
    uhr.uhr.check(T0)
    uhr.uhr.check(T0)
    clock_neu = clock.ShipClock()                   # auch nach einem Neustart nicht noch einmal
    clock_neu._kontext = uhr.kontext
    clock_neu.check(T0)
    assert (uhr.gong, uhr.schilder, uhr.neu, len(uhr.status)) == (1, [1], 1, 1)
    assert PORTS[0] in uhr.status[0]
    assert shipping_log.load(KONTO, LIGA).voyages[0].told


def test_an_open_window_does_not_write_the_old_state_back(uhr, monkeypatch) -> None:
    f = _faellig(1)
    p = sp.ShippingPanel(lambda: LIGA, lambda: KONTO)
    uhr.uhr._changed = p.refresh

    def kaputt(self, da):
        raise RuntimeError
    monkeypatch.setattr(clock.ShipClock, "_zeigen", kaputt)
    with pytest.raises(RuntimeError):
        uhr.uhr.check(T0)
    assert [v.told for v in p.voyages] == [True] and p.voyages[0].sent == f.sent
    p._uhr.stop()


def test_long_back_or_not_playing_is_quieter(uhr) -> None:
    _faellig(90)
    uhr.uhr.check(T0)
    assert (uhr.gong, uhr.schilder, len(uhr.status)) == (0, [], 1)
    uhr.vorn = False
    _faellig(1)
    uhr.uhr.check(T0)
    assert (uhr.gong, uhr.schilder, len(uhr.status)) == (1, [], 2)


def test_emptied_ships_and_a_cleared_checkbox_stay_silent(uhr) -> None:
    _faellig(1, state=BACK)
    uhr.uhr.check(T0)
    p = sp.ShippingPanel(lambda: LIGA, lambda: KONTO)
    assert p.remind.isChecked()
    p.remind.setChecked(False)
    _faellig(2)
    uhr.uhr.check(T0)
    assert uhr.gong == 0 and uhr.status == [] and not clock.is_on()
    p._uhr.stop()


def test_a_log_that_cannot_be_written_does_not_repeat_the_sound(uhr, monkeypatch) -> None:
    _faellig(1)
    monkeypatch.setattr(shipping_log, "put", lambda *a: False)
    uhr.uhr.check(T0)
    uhr.uhr.check(T0)
    assert uhr.gong == 1


def test_the_clock_runs_from_the_first_zone_change_until_the_module_is_off(qapp) -> None:
    import pvx_kingsmarch as km
    kontext = SimpleNamespace(account_name=lambda: KONTO, current_league=lambda: LIGA,
                              request_items=lambda: True, show_status=lambda t: None)
    hoert = live.KingsmarchListener(lambda: None)
    hoert.zone_changed(kontext, ZoneChange("Strand Map", "MapWorldsStrand", "", 70))
    assert hoert.clock._timer.isActive()
    hoert.clock.stop()
    km.listener.clock.watch(kontext)
    km.EXTRA.close()
    assert not km.listener.clock._timer.isActive()


def test_the_note_stays_although_somebody_clicks(panel, welt, monkeypatch) -> None:  # noqa: F811
    # ``game_screen`` bleibt echt: Nachgestellt verdeckte es am 2026-12-28 einen
    # falschen Aufruf, und Peter bekam nur den Gong.
    monkeypatch.setattr(api, "play_gong", lambda: None)
    _faellig(1)
    uhr = clock.ShipClock()
    uhr._kontext = SimpleNamespace(account_name=lambda: KONTO, current_league=lambda: LIGA,
                                   show_status=lambda t: None)
    uhr.check(T0)
    schild = uhr._schild
    assert schild.isVisible() and PORTS[0] in schild.labels[0].text()
    assert not schild._klick.isActive() and schild._ende.interval() == clock.NOTE_MS
    uhr.stop()
    assert uhr._schild is None
