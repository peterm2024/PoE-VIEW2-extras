"""Die Kacheln oben im Delve-Fenster: was der Ausflug ergab, und der
zuletzt gelesene Vorrat.

Peter, 2026-12-20: "ja, mach die Kopfzeile mit Kacheln". Vorher standen
beide als Textzeilen da ("3 areas · 22:29 in the mine · 0 deaths · …"), und
ein leerer Flare-Vorrat ging darin unter. Inhalt und Stufe kommen aus
reinen Funktionen (``trip_tiles``, ``supply_tiles``), das Widget
(``api.TileRow``) zeigt nur an."""

from __future__ import annotations

import re
from datetime import datetime

from poe_view.extras.api import TILE_BAD as BAD
from poe_view.extras.api import TILE_OK as OK
from poe_view.extras.api import TILE_WARN as WARN
from poe_view.extras.api import Tile, format_duration, short_number
from pvx_delve import trips as dl
from pvx_delve.depth import best_range


def _spanne(von: int, bis: int) -> str:
    return str(von) if von == bis else f"{von}–{bis}"


def trip_tiles(data: dl.DelveData, character_level: int = 0) -> list[Tile]:
    """Was die Auswahl zusammen ergibt; der Schnitt je Sulphite nur über
    Knoten, deren XP schon da sind."""
    if not data.trips:
        return [Tile("–", "no Delve trips in the game log yet")]
    abschnitte = sum(len(t.delved) for t in data.trips)
    # Eine laufende Auswahl zeigte "–" (Peter, 2026-12-29: "irgendwas stimmt
    # glaub ich nicht").
    sekunden = sum(t.seconds(data.readings) for t in data.trips)
    laeuft = " so far" if any(t.ended is None for t in data.trips) else ""
    kacheln = [Tile(format_duration(sekunden) if sekunden else "–",
                    f"in the mine{laeuft} · {abschnitte} {'area' if abschnitte == 1 else 'areas'}",
                    tip="From entering the mine to leaving it; for the trip you are on,\n"
                        "to the last thing known of it.\n"
                        "An area is a loading screen, not a node.")]
    if data.xp:
        xp, zeit = sum(x.gain for x in data.xp), sum(x.seconds for x in data.xp)
        kacheln.append(Tile(f"{short_number(xp * 3600 / zeit)}/h" if zeit else "–",
                            f"XP · {short_number(xp)} in total",
                            tip="Recorded while PoE-VIEW2 was running."))
    knoten = dl.nodes(data)
    if knoten:
        mit_xp = [n for n in knoten if n.xp is not None]
        je = (f" · {short_number(sum(n.xp for n in mit_xp) / sum(n.spent for n in mit_xp))} "
              "XP each" if mit_xp else "")
        kacheln.append(Tile(f"{sum(n.spent for n in knoten):,}", f"Sulphite spent{je}"))
    tode = sum(len(t.deaths) for t in data.trips)
    kacheln.append(Tile(str(tode), "death" if tode == 1 else "deaths", BAD if tode else OK))
    bereich = best_range(character_level)
    if bereich is not None:
        kacheln.append(Tile(_spanne(*bereich), f"best depth for level {character_level}",
                            tip="XP per monster after the level penalty, against its life.\n"
                                "It does not know your build."))
    return kacheln


_VORRAT = re.compile(r"(flares|dynamite) (\d+)/(\d+)")


def _stufe(da: int, voll: int) -> str:
    """Unter der Hälfte rot, sonst bis voll gelb (Peter, 2026-12-20: "Ich bin
    mit fast leeren Flares losgerannt")."""
    return OK if da >= voll else BAD if da * 2 < voll else WARN


def supply_tiles(readings: list[dl.Reading], now: datetime) -> list[Tile]:
    """Der jüngste gelesene Vorrat, immer aus EINER Ablesung: Gemischt stünde
    eine alte Zahl neben neuen, ohne dass man es sieht."""
    r = next((r for r in sorted(readings, key=lambda r: r.at, reverse=True)
              if r.note and not r.is_node), None)
    if r is None:
        return []
    wann = f"{r.at:%H:%M}" if r.at.date() == now.date() else f"{r.at:%Y-%m-%d %H:%M}"
    tip = (f"Read from the game at your click on the ring, {wann}. Path of Exile\n"
           "tells no program when these numbers change in between.")
    kacheln = []
    if r.sulphite is not None:
        kacheln.append(Tile(f"{r.sulphite:,}", f"Sulphite · {wann}", tip=tip))
    azurite = re.search(r"Azurite ([\d,]+)", r.note)
    if azurite:
        kacheln.append(Tile(azurite.group(1), "Azurite", tip=tip))
    for name, da, voll in _VORRAT.findall(r.note):
        kacheln.append(Tile(f"{da}/{voll}", name, _stufe(int(da), int(voll)), tip))
    return kacheln
