"""Alle Ablesungen des Goldstands und die Season, in die sie fallen.

Gold gehört allen Charakteren einer Liga gemeinsam, deshalb je Konto eine
Datei und darin je Liga eine Liste. Wer sein Inventar oft öffnet, soll keine
Tausende Zeilen bekommen: Ändert sich nichts oder zu schnell, rückt die letzte
Zeile nach, statt dass eine dazukommt (§_verdichtet).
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


class Reading(NamedTuple):
    at: datetime
    gold: int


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


def _eine(zeile: object) -> Reading | None:
    try:
        return Reading(datetime.fromisoformat(zeile["at"]), int(zeile["gold"]))
    except (KeyError, TypeError, ValueError):
        return None


def _liste(roh: dict, liga: str) -> list[Reading]:
    zeilen = roh.get(liga)
    return sorted(filter(None, map(_eine, zeilen if isinstance(zeilen, list) else [])))


def load(konto: str) -> dict[str, list[Reading]]:
    """Je Liga die Ablesungen, älteste zuerst."""
    roh = _lesen(konto) or {}
    return {liga: gelesen for liga in roh if (gelesen := _liste(roh, liga))}


def _verdichtet(vorletzte: Reading, letzte: Reading, neu: Reading) -> bool:
    """Ob ``neu`` die ``letzte`` ersetzt. Dazwischen lag dann eine Gerade
    ohne Änderung, oder weniger als ``CLOSE``; der neueste Stand steht immer da."""
    return (vorletzte.gold == letzte.gold == neu.gold
            or timedelta(0) <= neu.at - vorletzte.at < CLOSE)


def add(konto: str, liga: str, neu: Reading) -> bool:
    roh = _lesen(konto)
    if roh is None or not isinstance(roh.get(liga, []), list):
        return False
    bisher = _liste(roh, liga)
    zeilen = roh.setdefault(liga, [])
    # Ersetzt wird nur, was sicher unsere letzte Zeile ist.
    if len(bisher) > 1 and _eine(zeilen[-1]) == bisher[-1] and _verdichtet(*bisher[-2:], neu):
        zeilen.pop()
    zeilen.append({"at": neu.at.isoformat(timespec="seconds"), "gold": neu.gold})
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


def change(readings: list[Reading], seit: timedelta) -> tuple[int, timedelta] | None:
    """Um wie viel sich der Stand über mindestens ``seit`` geändert hat und
    über wie lange wirklich; reicht die Liste nicht so weit zurück, seit der
    ersten Ablesung."""
    if len(readings) < 2:
        return None
    letzte = readings[-1]
    vorher = next((r for r in reversed(readings[:-1]) if letzte.at - r.at >= seit), readings[0])
    return letzte.gold - vorher.gold, letzte.at - vorher.at
