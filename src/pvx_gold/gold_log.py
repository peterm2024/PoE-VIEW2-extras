"""Alle Ablesungen des Goldstands und die Season, in die sie fallen.

Gold gehört allen Charakteren einer Liga gemeinsam, deshalb je Konto eine
Datei und darin je Liga eine Liste. Wer sein Inventar oft öffnet, soll keine
Tausende Zeilen bekommen: Ändert sich nichts oder zu schnell, rückt die letzte
Zeile nach, statt dass eine dazukommt (§_verdichtet).

In der Datei steht nur, was wirklich gelesen wurde: "gold" im Inventar, "town" in
der Kasse von Kingsmarch, nach dem Umlagern beides. Erst beim Laden bekommt jeder
Zeitpunkt den letzten Stand des anderen dazu.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import NamedTuple

from poe_view.extras import api
from poe_view.extras.api import Season

log = logging.getLogger(__name__)

# Feiner als das zeigt kein Graph über eine ganze Season.
CLOSE = timedelta(minutes=5)
# Wie lange eine Season dauert, sagt niemand vorher. Allflame lief 16 Wochen.
USUAL_LENGTH = timedelta(weeks=16)


class Entry(NamedTuple):
    """Eine Zeile der Datei; ``None`` = davon war nichts zu sehen."""

    at: datetime
    gold: int | None = None
    town: int | None = None


class Reading(NamedTuple):
    """Der Stand zu einer Zeit. ``town`` ist ``None``, solange die Kasse noch nie
    gelesen wurde, ``town_at`` wann zuletzt."""

    at: datetime
    gold: int
    town: int | None = None
    town_at: datetime | None = None

    @property
    def total(self) -> int:
        return self.gold + (self.town or 0)


class Span(NamedTuple):
    """Die Zeitachse. ``season`` ist "", wenn keine bekannt ist; ``expected``
    heißt, das Ende ist angenommen."""

    season: str
    start: datetime
    end: datetime
    expected: bool


def path(konto: str) -> Path:
    return api.account_file("gold", konto)


def _lesen(konto: str) -> dict | None:
    """``None`` = die Datei ist da, aber nicht lesbar: dann nie schreiben."""
    try:
        roh = json.loads(path(konto).read_text(encoding="utf-8"))
        return roh if isinstance(roh, dict) else None
    except FileNotFoundError:
        return {}
    except (OSError, ValueError):
        log.exception("Gold: nicht gelesen")
        return None


def _eine(zeile: object) -> Entry | None:
    try:
        gold, stadt = (None if zeile.get(k) is None else int(zeile[k]) for k in ("gold", "town"))
        return None if gold is stadt is None else Entry(datetime.fromisoformat(zeile["at"]), gold, stadt)
    except (AttributeError, KeyError, TypeError, ValueError):
        return None


def _liste(roh: dict, liga: str) -> list[Entry]:
    zeilen = roh.get(liga)
    return sorted(filter(None, map(_eine, zeilen if isinstance(zeilen, list) else [])),
                  key=lambda e: e.at)


def _staende(eintraege: list[Entry]) -> list[Reading]:
    """Je Eintrag der Stand danach; ``gold`` ist ``None``, solange unbekannt.

    Von selbst wird die Kasse nur leerer. Ist mehr darin, kam es aus dem
    Inventar, auch wenn niemand den Klick auf "ADD" gesehen hat. Was dort seit der
    letzten Kasse schon fehlt, ist dann bereits abgezogen."""
    staende: list[Reading] = []
    gold, stadt, wann, damals = None, None, None, None
    for e in eintraege:
        if e.gold is not None:
            gold, damals = e.gold, e.gold if damals is None else damals
        elif gold is not None and stadt is not None and e.town > stadt:
            gold = max(0, gold - max(0, e.town - stadt - max(0, damals - gold)))
        if e.town is not None:
            stadt, wann, damals = e.town, e.at, gold
        staende.append(Reading(e.at, gold, stadt, wann))
    return staende


def load(konto: str) -> dict[str, list[Reading]]:
    """Je Liga die Stände, ältester zuerst; ohne Inventar keiner."""
    roh = _lesen(konto) or {}
    alle = {liga: [r for r in _staende(_liste(roh, liga)) if r.gold is not None] for liga in roh}
    return {liga: staende for liga, staende in alle.items() if staende}


def _verdichtet(bisher: list[Entry], neu: Entry) -> bool:
    """Ob ``neu`` die letzte Zeile ersetzt. Dazwischen lag dann eine Gerade
    ohne Änderung, oder weniger als ``CLOSE``; der neueste Stand steht immer da.
    Nur, wenn beide dasselbe gelesen haben, sonst ginge das andere verloren."""
    letzte = bisher[-1]
    if (letzte.gold is None, letzte.town is None) != (neu.gold is None, neu.town is None):
        return False
    werte = {(r.gold, r.town) for r in _staende([*bisher, neu])[-3:]}
    return len(werte) == 1 or timedelta(0) <= neu.at - bisher[-2].at < CLOSE


def add(konto: str, liga: str, neu: Entry) -> bool:
    roh = _lesen(konto)
    if roh is None or not isinstance(roh.get(liga, []), list):
        return False
    bisher = _liste(roh, liga)
    zeilen = roh.setdefault(liga, [])
    # Ersetzt wird nur, was sicher unsere letzte Zeile ist.
    if len(bisher) > 1 and _eine(zeilen[-1]) == bisher[-1] and _verdichtet(bisher, neu):
        zeilen.pop()
    zeilen.append({"at": neu.at.isoformat(timespec="seconds"),
                   **{k: w for k, w in (("gold", neu.gold), ("town", neu.town)) if w is not None}})
    try:
        path(konto).parent.mkdir(parents=True, exist_ok=True)
        api.write_json(path(konto), roh)
    except OSError:
        log.exception("Gold: nicht gespeichert")
        return False
    return True


def span_at(zeit: datetime, seasons: list[Season], jetzt: datetime,
            erste: datetime | None = None) -> Span:
    """Die Season, in der ``zeit`` liegt. Die laufende endet angenommen so
    lange nach ihrem Beginn wie die davor, frühestens aber jetzt. Vor der ersten
    bekannten Season beginnt die Achse am Tag der Ablesung ``erste``."""
    seasons = sorted(seasons, key=lambda s: s.start)
    davor = [s for s in seasons if s.start <= zeit]
    if not davor:
        ende = next((s.start for s in seasons), None)
        beginn = (erste or zeit).replace(hour=0, minute=0, second=0, microsecond=0)
        return Span("", beginn, ende or max(jetzt, beginn + USUAL_LENGTH), ende is None)
    season = davor[-1]
    danach = [s for s in seasons if s.start > season.start]
    if danach:
        return Span(season.id, season.start, danach[0].start, False)
    laenge = season.start - davor[-2].start if len(davor) > 1 else USUAL_LENGTH
    return Span(season.id, season.start, max(jetzt, season.start + laenge), True)


def title(liga: str, span: Span) -> str:
    """"Standard, Coven" — nur bei Ligen, die eine Season überdauern."""
    return liga if not span.season or span.season in liga else f"{liga}, {span.season}"


def moved(konto: str, liga: str, town: int) -> int | None:
    """Was im Inventar bleibt, wenn die Kasse eben durch "ADD" oder "REMOVE" auf
    ``town`` kam: Das Gold hat nur den Platz gewechselt. ``None`` ohne Stand davor."""
    letzte = (load(konto).get(liga) or [None])[-1]
    if letzte is None or letzte.town is None:
        return None
    return max(0, letzte.gold - (town - letzte.town))


def difference(vorher: Reading, nachher: Reading) -> int:
    """Kannte man die Kasse vorher noch nicht, zählt sie nicht als verdient."""
    return (nachher.gold - vorher.gold if vorher.town is None else nachher.total - vorher.total)


def change(readings: list[Reading], seit: timedelta) -> tuple[int, timedelta] | None:
    """Um wie viel sich der Stand über mindestens ``seit`` geändert hat und
    über wie lange wirklich; reicht die Liste nicht so weit zurück, seit der
    ersten Ablesung. Ist die Kasse bekannt, zählt nur, was auch sie kennt: Sonst
    sähe Eingezahltes aus wie ausgegeben oder ihr Inhalt wie verdient."""
    readings = [r for r in readings if readings[-1].town is None or r.town is not None]
    if len(readings) < 2:
        return None
    letzte = readings[-1]
    vorher = next((r for r in reversed(readings[:-1]) if letzte.at - r.at >= seit), readings[0])
    return difference(vorher, letzte), letzte.at - vorher.at
