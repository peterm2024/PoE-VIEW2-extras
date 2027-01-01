"""Erzeugt die README-Bilder aus erfundenen Daten.

    ../PoE-VIEW2/.venv/Scripts/python.exe tools/make_screenshots.py

Nie von Hand aufnehmen: So geraten echte Namen in die README. Gelesen und
geschrieben wird nur in einem temporären Ordner. Läuft mit den echten
Windows-Schriften (nicht ``offscreen``), die Fenster bleiben aber unsichtbar.
"""

from __future__ import annotations

import random
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

import _pfade

from poe_view import config

_TMP = Path(tempfile.mkdtemp(prefix="poe-view2-extras-bilder-"))
config.APP_DATA_DIR, config.LOG_DIR = _TMP, _TMP / "logs"     # vor allem anderen

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtGui import QColor, QFont, QImage, QPainter  # noqa: E402
from PySide6.QtWidgets import QApplication, QWidget  # noqa: E402

from poe_view.api.models import Item  # noqa: E402
from poe_view.extras import ItemPlace, api  # noqa: E402
from poe_view.extras.api import LEFT_OF_ONE  # noqa: E402
from poe_view.services.atlas import AtlasPoint  # noqa: E402
from poe_view.services.season_log import Season  # noqa: E402
from poe_view.services.zone_catalog import LeagueStats, LevelStats, ZoneRecord  # noqa: E402
from poe_view.services.zone_catalog import MAP as MAP_CATEGORY  # noqa: E402
from pvx_atlas.layouts import LAYOUTS, MAP, SLOT  # noqa: E402
from pvx_atlas.window import AtlasWindow  # noqa: E402
from pvx_bucket_list import goals, store  # noqa: E402
from pvx_bucket_list.window import BucketWindow  # noqa: E402
from pvx_client_log.window import ClientLogWindow  # noqa: E402
from pvx_delve import trips  # noqa: E402
from pvx_delve import window as delve_window  # noqa: E402
from pvx_delve.depth import monster_level  # noqa: E402
from pvx_delve.mine import STEP, MapStore, MineMap  # noqa: E402
from pvx_gold import gold_log  # noqa: E402
from pvx_gold.live import GoldListener  # noqa: E402
from pvx_gold.window import GoldWindow  # noqa: E402
from pvx_kingsmarch import (crew, map_loot, maps, ports, recruit_panel, shipping, shipping_log,  # noqa: E402
                            stock, visit)
from pvx_kingsmarch.recruits import Recruit, Skill  # noqa: E402
from pvx_kingsmarch.window import DustWindow  # noqa: E402
from pvx_lab.board import LabBoard  # noqa: E402
from pvx_lab.runs import MERCILESS, LabRun  # noqa: E402

OUT = _pfade.ROOT / "docs" / "screenshots"
LIGA = "Demo League"
JETZT = datetime(2026, 12, 27, 20, 0)


def _bild(fenster: QWidget, name: str, breite: int, hoehe: int) -> None:
    fenster.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    fenster.resize(breite, hoehe)
    fenster.show()
    for _ in range(3):
        QApplication.processEvents()
    OUT.mkdir(parents=True, exist_ok=True)
    ziel = OUT / name
    assert fenster.grab().save(str(ziel)), f"{name} ließ sich nicht schreiben"
    print(f"  {name}  ({ziel.stat().st_size // 1024} KB)")


# --- Atlas -------------------------------------------------------------------- #

def _atlas() -> None:
    """Ein Atlas nach zwei Wochen: vom Anfang her erledigt, außen offen."""
    zufall = random.Random(4)
    lage = LAYOUTS["Coven"]
    karten = [n for n in lage.nodes if n.kind == MAP]
    mitte = (sum(n.x for n in karten) / len(karten), sum(n.y for n in karten) / len(karten))
    karten.sort(key=lambda n: (n.x - mitte[0]) ** 2 + (n.y - mitte[1]) ** 2)
    punkte, zeilen = [], []
    def zeile(name: str, art: str, besuche: int) -> None:
        zeilen.append(ZoneRecord(area_id="Demo" + name, name=name, category=art, leagues={
            LIGA: LeagueStats(by_level={75: LevelStats(
                visits=besuche, entries=besuche, deaths=0, seconds=240.0 * besuche,
                timed_visits=besuche, last_seen="2026-12-20T20:00:00")})}))
    for i, karte in enumerate(karten[:71]):
        zeile(karte.name, MAP_CATEGORY, zufall.randint(1, 6))
        if i < 40 or zufall.random() < 0.7:
            punkte.append(AtlasPoint(JETZT - timedelta(days=12, hours=-3 * i), karte.name, LIGA))
    sonder = [n for n in lage.nodes if n.kind not in (MAP, SLOT)]
    for knoten in zufall.sample(sonder, 14):
        zeile(knoten.name, "Demo", 1)
    _bild(AtlasWindow(lambda: (punkte, zeilen), current_league=lambda: LIGA,
                      seasons=lambda: [Season("Coven", datetime(2026, 11, 13, 20))],
                      current_map=lambda _zeilen: karten[60].name),
          "atlas.png", 1300, 860)


# --- Client log --------------------------------------------------------------- #

_ZEILEN = (
    ": You have entered Karui Shores.",
    "@From WitchOfPeter: Hi, I would like to buy your Tabula Rasa listed for 15 chaos",
    "@To WitchOfPeter: sure, party invite sent",
    ": Trade accepted.",
    ": 12 Items identified",
    ": You have entered Grotto.",
    ": You have killed 48210 monsters.",
    ": Demo Ranger (Deadeye) is now level 84",
    ": You have received an Atlas Skill Point.",
    ": You have entered Karui Shores.",
    "#PeterM: anyone up for a Labyrinth run?",
    ": You have entered Cage.",
    ": You have killed 48455 monsters.",
    ": Demo Ranger has been slain.",
    ": You have entered Cage.",
    ": You have killed 48731 monsters.",
    ": You have received an Atlas Skill Point.",
    ": You have entered Kingsmarch.",
    "Raulf: Need another pair of hands?",
    ": You have entered Azurite Mine.",
)


def _client_log() -> None:
    pfad = _TMP / "Client.txt"
    pfad.write_text("".join(
        f"{JETZT - timedelta(seconds=95 * (len(_ZEILEN) - i)):%Y/%m/%d %H:%M:%S} 1 abc "
        f"[INFO Client 1] {text}\n" for i, text in enumerate(_ZEILEN)), encoding="utf-8")
    fenster = ClientLogWindow(pfad)
    fenster.poll()
    _bild(fenster, "client-log.png", 1000, 620)


# --- Kingsmarch --------------------------------------------------------------- #

class _Preise:
    divine_rate = 170.0
    _werte = {"Headhunter": 9800.0, "The Scourge": 3.0, "Kaom's Heart": 14.0, "Tabula Rasa": 9.0,
              "Goldrim": 1.0, "Abyssus": 5.0, "Tulborn": 2.0, "Astramentis": 6.0,
              "Inpulsa's Broken Heart": 24.0, "Lioneye's Glare": 4.0, "Windripper": 38.0}

    def price_for(self, item: Item) -> float | None:
        return self._werte.get(item.name)


_UNIQUES = (("Headhunter", "Leather Belt", 84, 2, 1), ("The Scourge", "Terror Claw", 81, 2, 2),
            ("Kaom's Heart", "Glorious Plate", 85, 2, 3), ("Tabula Rasa", "Simple Robe", 84, 2, 3),
            ("Goldrim", "Leather Cap", 68, 2, 2), ("Abyssus", "Ezomyte Burgonet", 83, 2, 2),
            ("Tulborn", "Spiraled Wand", 82, 1, 3), ("Astramentis", "Onyx Amulet", 80, 1, 1),
            ("Inpulsa's Broken Heart", "Sadist Garb", 86, 2, 3),
            ("Lioneye's Glare", "Imperial Bow", 78, 2, 4), ("Windripper", "Imperial Bow", 84, 2, 4),
            ("The Scourge", "Terror Claw", 74, 2, 2))
_ARBEITER = (("Mara", (("Mining", 1),), 96, "Mining"), ("Old Tobin", (("Mining", 3),), 402, "Idle"),
             ("Ysolde", (("Smelting", 2), ("Mining", 1)), 188, "Smelting"),
             ("Brannoc", (("Smelting", 4),), 835, "Idle"), ("Fenn", (("Farming", 4),), 319, "Farming"),
             ("Little Odo", (("Farming", 1),), 118, "Farming"), ("Captain Wren", (("Shipping", 3),), 466, "Shipping"),
             ("Hesper", (("Disenchanting", 2), ("Mapping", 1)), 240, "Disenchanting"),
             ("Corvin", (("Mapping", 3),), 512, "Mapping"))


def _name(text: str) -> QImage:
    """Der Name steht im Spiel in Handschrift und wird als Bild gemerkt."""
    bild = QImage(178, 34, QImage.Format.Format_RGB32)
    bild.fill(QColor(150, 150, 150))
    p = QPainter(bild)
    p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
    schrift = QFont("Segoe Print")
    schrift.setPixelSize(19)
    p.setFont(schrift)
    p.setPen(QColor(45, 45, 45))
    p.drawText(bild.rect().adjusted(6, 0, 0, 0), Qt.AlignmentFlag.AlignVCenter, text)
    p.end()
    return bild


# ERFUNDEN: Was die Häfen wirklich geben, soll jeder selbst herausfinden.
_FAHRTEN = ((0, ("Corn",), ("Flasks",)), (0, ("Corn",), ("Flasks",)), (1, ("Bismuth",), ("Boots", "Jewels")),
            (1, ("Pumpkin",), ("Wands", "Jewels")), (3, ("Wheat", "Verisium"), ("Quivers",)),
            (4, ("Orgourd",), ("Shields",)), (2, ("Wheat",), ()), (4, ("Verisium",), ()))


_KARTEN = ((1, (120, 135), 60, 100, 1700, 4), (1, (120, 135, 240), 90, 100, 1450, 1),
           (3, (120, 135, 240), 40, 100, 1900, 6), (3, (120, 135, 240, 260), 65, 100, 1700, 2))
_KARTENBEUTE = ((1, (120, 135), 3, 120, 11.0, {"Chaos Orb": 4, "Orb of Alchemy": 9, "Jeweller's Orb": 12}),
                (1, (120, 135, 240), 8, 199, 41.0, {"Chaos Orb": 14, "Vaal Orb": 3, "Orb of Fusing": 10}),
                (3, (120, 135, 240, 260), 5, 357, 47.0, {"Chaos Orb": 17, "Orb of Scouring": 7}))


def _kingsmarch() -> None:
    orte = [ItemPlace(Item.model_validate({
        "name": n, "typeLine": b, "baseType": b, "ilvl": lvl, "frameType": 3, "identified": True,
        "w": w, "h": h, "x": 0, "y": 0}), "Uniques" if i % 3 else "Dump", 3 + i % 3, "PremiumStash")
        for i, (n, b, lvl, w, h) in enumerate(_UNIQUES)]
    crew.add("", LIGA, [crew.Seen(Recruit(0, tuple(Skill(*s) for s in berufe), None, lohn, own=True),
                              wo, _name(name)) for name, berufe, lohn, wo in _ARBEITER],
             len(_ARBEITER), JETZT)
    recruit_panel.RecruitPanel.start = lambda self: None      # keine echte Taste belegen
    fenster = DustWindow(lambda liga: orte, lambda liga: _Preise(), lambda: LIGA)
    _bild(fenster, "kingsmarch-dust.png", 1280, 545)
    fenster.tabs.setCurrentIndex(2)
    _bild(fenster, "kingsmarch-workers.png", 1280, 440)
    for i, (hafen, ladung, fund) in enumerate(_FAHRTEN):
        shipping_log.put("", LIGA, shipping.Voyage(
            JETZT + timedelta(hours=i), LIGA, shipping.PORTS[hafen], ladung,
            shipping.BACK if fund else shipping.AT_SEA, None, {a: {"": 1} for a in fund},
            due=None if fund else datetime.now() + timedelta(minutes=20 * i - 122)))
    # Erfunden wie alles hier; nach der letzten Fahrt gelesen, sonst fehlen deren Waren.
    stock.put("", LIGA, shipping.Stock(
        JETZT + timedelta(hours=20), (0, 350, 0, 0, 0, 2100, 2650, 420, 1150, 260, 5200, 900, 0, 2700, 0), 480))
    fenster.shipping.refresh()
    erster = fenster.shipping.orders[0]
    ports.put("", LIGA, ports.Port(erster.port, (ports.Wish(erster.cargo[0], 0, 40000, 50),),
                                   JETZT + timedelta(hours=20)))
    fenster.shipping.refresh()
    fenster.tabs.setCurrentIndex(3)
    _bild(fenster, "kingsmarch-shipping.png", 1280, 750)
    # Erfunden: Mannschaften, Beute und Preise.
    heute = datetime.now()
    for stufe, loehne, von, bis, dauer, risiko in _KARTEN:
        maps.add_try("", LIGA, maps.Try(stufe, loehne, von, bis, dauer, risiko, heute - timedelta(hours=2)))
    for stufe, loehne, zahl, gold, chaos, dinge in _KARTENBEUTE:
        map_loot.add("", LIGA, map_loot.Loot(heute - timedelta(days=1), stufe, loehne, zahl, gold * zahl,
                                             {"Currency": dinge}, chaos))
    fenster.maps.visit.results.append(visit.Trip(
        LIGA, {"Currency": {"Chaos Orb": 2, "Orb of Alteration": 9}, "Rings": {"Gold Ring": 1}},
        heute.replace(hour=20, minute=15), {"Chaos Orb": 1.0}, ship=False))
    fenster.maps.refresh()
    fenster.tabs.setCurrentIndex(4)
    _bild(fenster, "kingsmarch-maps.png", 1280, 420)
    fenster.close()


# --- Lab und Delve ------------------------------------------------------------ #

def _lab_board() -> None:
    """Die Bestenliste am Ende eines Lab-Runs (§board): erfundene
    Merciless-Runs, der jüngste auf Platz 2."""
    beginn = datetime(2026, 9, 27, 20, 0)
    dauern = [412, 389, 455, 371, 402, 366, 430, 395, 381, 449, 377, 359]
    runs = []
    for i, sekunden in enumerate(dauern):
        start = beginn + timedelta(minutes=12 * i)
        runs.append(LabRun(started=start, difficulty=MERCILESS, level=75,
                           ended=start + timedelta(seconds=sekunden)))
    letzter = LabRun(started=beginn + timedelta(hours=3), difficulty=MERCILESS, level=75)
    letzter.ended = letzter.started + timedelta(seconds=363)
    runs.append(letzter)
    brett = LabBoard()
    brett.show_run(runs, letzter)
    brett._timer.stop()
    _bild(brett, "lab-board.png", brett.width(), brett.height())
    brett.close()


def _demo_mine() -> MineMap:
    """Eine erfundene Mine, gebaut wie eine echte (Peters Karte vom
    2026-12-27 als Vorbild): ein Schacht voller Knoten, oben nur kurze
    Abstecher, unten verwinkelte Seitengänge. Raster wie mine: STEP
    Punkte je Tiefe, x quer zur Schachtmitte."""
    zufall = random.Random(11)
    mine = MineMap()
    mine.cells.update((0, y) for y in range(0, 111 * STEP + 1))
    mine.nodes.update((0, t * STEP) for t in range(1, 112) if t == 111 or zufall.random() < 0.75)

    def gang(tiefe: int, seite: int, schritte: int, hoch: int = 1) -> tuple[int, int]:
        """Rechtwinklig von Knoten zu Knoten, meist nach außen."""
        x, y = 0, tiefe
        mine.nodes.add((0, tiefe * STEP))
        for nr in range(schritte):
            dx, dy = (seite, 0) if nr == 0 or zufall.random() < 0.6 else (0, zufall.choice((-hoch, 1)))
            for n in range(STEP + 1):
                mine.cells.add(((x * STEP + dx * n), (y * STEP + dy * n)))
            x, y = x + dx, y + dy
            mine.nodes.add((x * STEP, y * STEP))
        return x * STEP, y * STEP

    for tiefe, seite, schritte in ((2, 1, 2), (8, 1, 1), (15, 1, 2), (24, -1, 2), (28, 1, 3),
                                   (31, -1, 1), (35, 1, 2), (40, -1, 4), (45, -1, 1), (58, 1, 5),
                                   (61, -1, 2), (63, 1, 6), (71, 1, 7), (74, -1, 6), (81, 1, 4),
                                   (84, -1, 3), (91, 1, 8), (91, -1, 9), (95, -1, 14), (98, 1, 7),
                                   (103, 1, 9), (104, -1, 8), (108, 1, 4)):
        gang(tiefe, seite, schritte)
    mine.here = gang(109, -1, 16)
    return mine


def _delve_window() -> None:
    """Das Delve-Fenster (§4.73) mit einem erfundenen Ausflug: zehn Knoten
    um Tiefe 100 für einen Charakter auf Level 88, Ring und Mini-Karte an.
    Die Ring-Taste meldet sich nicht beim System an (``game_is_foreground``
    gepatcht): Läuft das Spiel gerade vorn, finge sie sonst ``^`` ab."""
    delve_window.game_is_foreground = lambda: False
    beginn = datetime(2026, 12, 21, 20, 0)
    knoten = [("Azurite Cavity, Fungal Caverns", 96, 410, 9.1),
              ("Azurite Vault, Frozen Hollow", 97, 655, 12.4),
              ("Infested Warren, Fungal Caverns", 99, 0, 10.2),
              ("Azurite Cavity, Sulphur Vents", 100, 380, 11.0),
              ("Azurite Fissure, Petrified Forest", 102, 912, 16.8),
              ("Haunted Tomb, Fungal Caverns", 103, 0, 14.1),
              ("Azurite Vault, Sulphur Vents", 104, 702, 13.5),
              ("Smuggler's Stash, Frozen Hollow", 106, 0, 15.9),
              ("Azurite Cavity, Frozen Hollow", 108, 455, 14.4),
              ("The Grand Architect's Temple, Vaal Outpost", 110, 0, 21.7)]
    trip = trips.Trip(beginn, None, [trips.Area(beginn, beginn + timedelta(seconds=40), 34),
                                  trips.Area(beginn + timedelta(seconds=40), None, 83)])
    readings, xp, sulphite, azurite, sekunde, kills = [], [], 5200, 3100, 60, 0
    for i, (name, tiefe, gebracht, mio) in enumerate(knoten):
        at = beginn + timedelta(seconds=sekunde)
        flares = 9 if i % 4 else 7
        readings.append(trips.Reading(at, sulphite, note=f"Azurite {azurite:,} · flares "
                                   f"{flares}/9 · dynamite 3/3"))
        readings.append(trips.Reading(at, None, tiefe, monster_level(tiefe), 190 + 4 * i, name))
        trip.kills.append((at + timedelta(seconds=1), kills))
        dauer = 150 + 17 * (i % 5)
        if mio:                     # die XP des ganzen Knotens, bis zum nächsten Klick
            xp.append(trips.XpGain(at + timedelta(seconds=dauer + 20), mio * 1e6, dauer + 20,
                                monster_level(tiefe), 88, "Demo Ranger"))
        kills += 260 + 40 * (i % 3)
        sulphite -= 190 + 4 * i
        azurite += gebracht or 35 + 13 * i      # kleine Adern am Weg
        sekunde += dauer + 20
    # Beendet: Die Kachel "in the mine" zählt nur beendete Ausflüge.
    trip.ended = beginn + timedelta(seconds=sekunde + 30)
    trip.areas[-1] = trip.areas[-1]._replace(left=trip.ended)
    readings.append(trips.Reading(trip.ended - timedelta(seconds=25), sulphite, note=f"Azurite "
                               f"{azurite:,} · flares 6/9 · dynamite 2/3"))
    data = trips.DelveData([trip], xp, readings)
    mine = _demo_mine()
    karten = MapStore(lambda: "TestAccount#1234", lambda: "Demo League")
    karten._save(mine)
    fenster = delve_window.DelveWindow(lambda: data, lambda r: None, lambda at, k: None,
                             grab=lambda ganz: None, read=lambda bild, ganz: None,
                             hotkey=LEFT_OF_ONE, character_level=lambda: 88,
                             level_lookup=lambda: (lambda at: 88), maps=karten,
                             league=lambda: "Demo League")     # sonst bleibt die Mini-Karte leer
    fenster.metric_combo.setCurrentText("Depth, with the best range")
    _bild(fenster, "delve.png", 1400, 760)
    fenster.close()


# --- Gold --------------------------------------------------------------------- #

def _gold() -> None:
    jetzt = datetime.now()                  # die Löhne laufen bis zur echten Uhrzeit
    zufall, seasons = random.Random(11), [Season("Demo", jetzt - timedelta(days=51))]
    api.load_seasons = lambda: seasons
    zeit, stand, kasse = seasons[0].start + timedelta(hours=5), 3_000, 0
    while zeit < jetzt:
        kasse = max(0, kasse - zufall.randint(15_000, 45_000)) or min(120_000, stand // 3)
        gold_log.add("TestAccount#1234", LIGA, gold_log.Entry(zeit, stand - min(kasse, stand), kasse))
        zeit += timedelta(hours=zufall.randint(20, 70))
        stand = max(2_000, stand + zufall.randint(-70_000, 120_000))
    gold_log.add("TestAccount#1234", LIGA, gold_log.Entry(
        jetzt - timedelta(hours=2), None, 96_400, 3_480, 11 * 3600))
    fenster = GoldWindow(GoldListener(), lambda: "TestAccount#1234", lambda: LIGA)
    _bild(fenster, "gold.png", 980, 520)
    fenster.close()


ZIELE = """o Targets
    x 6-link for the chest
    x Uber Lab
    o All maps of the atlas
    o Level 95
o Bosses
    x The Maven
    o The Shaper
    o The Elder
o Farm
    x Cloak of Flame
    o Lightning Coil
    o Timeless Splinters
        x Maraketh
        x Vaal
        o Karui
        o Templar
        o Eternal Empire
Heist"""


def _bucket_list() -> None:
    liste = goals.parse(ZIELE)
    for ziel, farbe in zip(liste, ("green", "orange", "blue", "purple")):
        ziel.color = farbe
    liste[-1].note = ("Gear to look for\n\nBrooch: increased job speed\nCloak: less alert from chests\n\n"
                      "Sell blueprints with fewer than three wings.")
    store.save("TestAccount#1234", LIGA, store.Board(liste, []))
    fenster = BucketWindow(lambda: "TestAccount#1234", lambda: LIGA)
    fenster.tree.setCurrentItem(fenster.tree.item_of(fenster.board.goals[-1]))
    _bild(fenster, "bucket-list.png", 860, 520)
    fenster.close()


def main() -> None:
    app = QApplication([])
    print("Bilder aus erfundenen Daten:")
    _atlas()
    _bucket_list()
    _client_log()
    _kingsmarch()
    _lab_board()
    _delve_window()
    _gold()
    app.processEvents()


if __name__ == "__main__":
    main()
