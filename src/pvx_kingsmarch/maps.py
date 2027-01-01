"""Was eine Karte kostet und wann die Karten fertig sind (§4.100).

Peter, 2026-12-28: "Ja bitte, bau das so". Zeigt die Maus im Mapping-Fenster
auf eine Karte, nennt das Spiel Erfolg, Dauer und Todesrisiko; mit dem Lohn der
Mannschaft aus dem Workers-Fenster ergibt das Gold je Karte. Läuft schon eine,
steht die Restzeit auf ihr.
"""

from __future__ import annotations

import logging
import re
from datetime import datetime, timedelta
from typing import NamedTuple

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QImage

from poe_view.extras import api
from pvx_kingsmarch import look
from pvx_kingsmarch import recruits as r
from pvx_kingsmarch.shared import league_file

log = logging.getLogger(__name__)

# Bei 1440 Bildzeilen, gemessen vom Wort "Mapping" über dem Fenster.
_SUCHE = (0, 180, 2560, 880)
_TITEL_BIS = 420                        # tiefer steht "Suspend Mapping"
_LAEUFER = (-12, 57, 130, 44)           # "4/6", auf dem großen Ausschnitt oft übersehen
_FACH_0, _FACH, _FAECHER = (-378, 339), 73.7, 12
_ZEIT = (0, 24, 74, 26)                 # im Fach
_ZEILE = 29                             # Zeilenabstand im Tooltip
_TOOLTIP = (-8, -10, 740, 125)          # vom Wort "Expected"
_HINWEIS = (-167, 455, 470, 112)
_FENSTER = (-420, -40, 1000, 860)
_BELEGT = 25                            # mittlere Helligkeit; leere Fächer haben 7
_SCHWELLEN, _EINIG = (180, 190, 200, 210, 220), 2
_HELL_LAEUFER = (140, 170, 200)
WORKER = 2_500                          # ein verlorener Arbeiter: einmal neu auslosen und anheuern
KEEP = timedelta(hours=12)              # so lange gilt die zuletzt gezeigte Dauer für wartende Karten


class Quote(NamedTuple):
    """Der Tooltip einer Karte; ``None`` = nicht zu lesen."""
    tier: int | None
    completion: int | None              # mindestens; das Spiel nennt oft eine Spanne, "31-94%"
    most: int | None
    seconds: int | None
    risk: int | None


class Found(NamedTuple):
    runners: int | None                 # "4/6"
    quote: Quote | None                 # die Maus steht auf keiner Karte: ``None``
    left: timedelta | None              # Restzeit der laufenden
    waiting: int                        # Karten danach
    box: QRect
    note: QRect


class Team(NamedTuple):
    wages: tuple[int, ...]
    read: datetime

    @property
    def wage(self) -> int:
        return sum(self.wages)


class Try(NamedTuple):
    """Eine Mannschaft an einer Karte dieser Stufe."""
    tier: int
    wages: tuple[int, ...]
    completion: int
    most: int
    seconds: int
    risk: int
    read: datetime

    @property
    def gold(self) -> float:
        return sum(self.wages) * self.seconds / 3600

    @property
    def per_full_map(self) -> float:
        """Lohn und Todesrisiko, auf eine ganze Karte gerechnet. Vom Erfolg
        zählt die Mitte der Spanne."""
        erfolg = (self.completion + self.most) / 200
        return (self.gold + self.risk / 100 * WORKER) / erfolg if erfolg else float("inf")


class Clock(NamedTuple):
    due: datetime
    maps: int                           # so viele sind dann fertig
    waiting: int = 0                    # so viele kommen danach noch
    told: bool = False


# --- Lesen --------------------------------------------------------------------- #

def _tooltip(woerter: list[api.Word], anker: api.Word) -> str:
    x, y, breite, hoehe = _TOOLTIP
    drin = [w for w in woerter if x <= w.x - anker.x <= breite and y <= w.y - anker.y <= hoehe]
    return " ".join(w.text for w in sorted(drin, key=lambda w: (round((w.y - anker.y) / _ZEILE), w.x)))


def _werte(text: str) -> tuple[int | None, int | None, int | None, int | None]:
    """(mindestens, höchstens, Sekunden, Risiko)"""
    def prozent(muster: str) -> int | None:
        treffer = re.search(muster, text, re.IGNORECASE)
        return int(treffer.group(1)) if treffer and int(treffer.group(1)) <= 100 else None
    zeit = re.search(r"\b(\d\d):([0-5]\d):([0-5]\d)\b", text)
    risiko = prozent(r"\b(\d{1,3})% chance")
    if risiko is None and not re.search("chance|runner|killed", text, re.IGNORECASE):
        risiko = 0                      # dann fehlt die Zeile
    erfolg = re.search(r"Completion:? (?:(\d{1,3}) ?[-–—] ?)?(\d{1,3})%", text, re.IGNORECASE)
    hoechstens = int(erfolg[2]) if erfolg else 101
    mindestens = int(erfolg[1] or erfolg[2]) if erfolg else 101
    if not mindestens <= hoechstens <= 100:
        mindestens = hoechstens = None
    return (mindestens, hoechstens,
            int(zeit[1]) * 3600 + int(zeit[2]) * 60 + int(zeit[3]) if zeit else None, risiko)


def _laeufer(feld: QImage) -> int | None:
    """"2/6" aus den Ziffern: Windows übersieht "1/6" und "2/6"."""
    hell = _helligkeit(feld)
    gelesen = set()
    for schwelle in _HELL_LAEUFER:
        flecken = [f for f in api.blobs([[int(p >= schwelle) for p in zeile] for zeile in hell])
                   if 15 <= max(p[1] for p in f) - min(p[1] for p in f) + 1 <= 32]
        text = [api.digit(_zeichen(f)) for f in sorted(flecken, key=lambda f: min(p[0] for p in f))]
        # Der Schrägstrich ist keine Ziffer, manchmal sieht er aus wie eine 1.
        gelesen.add(text[0] if len(text) == 3 and text[2] == "6" else None)
    wert = gelesen.pop() if len(gelesen) == 1 else None
    return int(wert) if wert is not None and wert in "0123456" else None


def _helligkeit(feld: QImage) -> list[list[int]]:
    return [[min((c := feld.pixelColor(i, j)).red(), c.green(), c.blue()) for i in range(feld.width())]
            for j in range(feld.height())]


def _zeichen(fleck) -> list[list[int]]:
    xs, ys = [p[0] for p in fleck], [p[1] for p in fleck]
    zeichen = [[0] * (max(xs) - min(xs) + 1) for _ in range(max(ys) - min(ys) + 1)]
    for px, py in fleck:
        zeichen[py - min(ys)][px - min(xs)] = 1
    return zeichen


def _restzeit(bild: QImage, x: int, y: int) -> timedelta | None:
    """Weiße Ziffern auf der laufenden Karte."""
    dx, dy, breite, hoehe = _ZEIT
    feld = bild.copy(x + dx, y + dy, breite, hoehe)
    hell = _helligkeit(feld)
    gelesen = []
    for schwelle in _SCHWELLEN:
        text = ""
        for fleck in sorted(api.blobs([[int(p >= schwelle) for p in zeile] for zeile in hell]),
                            key=lambda f: min(p[0] for p in f)):
            zeichen = _zeichen(fleck)
            if 10 <= len(zeichen) <= 15:            # sonst Doppelpunkte, Glanzlichter, der Rahmen
                text += api.digit(zeichen) or "?"
        if re.fullmatch(r"\d\d[0-5]\d[0-5]\d", text):
            gelesen.append(text)
    if len(gelesen) < _EINIG or len(set(gelesen)) > 1:
        return None
    t = gelesen[0]
    return timedelta(hours=int(t[:2]), minutes=int(t[2:4]), seconds=int(t[4:]))


def _belegt(bild: QImage, x: int, y: int) -> bool:
    werte = [bild.pixelColor(x + i, y + j).lightness() for i in range(10, 62, 4) for j in range(10, 62, 4)]
    return sum(werte) / len(werte) > _BELEGT


def read_maps(bild: QImage, erkennen: api.Recognizer | None = None) -> Found | None:
    """``None``, wenn das Mapping-Fenster nicht offen ist."""
    if erkennen is None:
        if not api.can_read_text():
            return None
        erkennen = api.recognize
    faktor = bild.height() / r.HEIGHT
    if bild.height() != r.HEIGHT:
        bild = bild.scaledToHeight(r.HEIGHT, Qt.TransformationMode.SmoothTransformation)

    def lesen(ort: QRect) -> list[api.Word]:
        try:
            return [w._replace(x=w.x + ort.x(), y=w.y + ort.y()) for w in erkennen(bild.copy(ort))]
        except Exception:  # noqa: BLE001 — Windows' Texterkennung wirft vieles
            log.exception("Kingsmarch: Texterkennung")
            return []

    woerter = lesen(QRect(*_SUCHE).intersected(bild.rect()))
    titel = min((w for w in woerter if w.y < _TITEL_BIS and w.text.upper().strip("'’`.") == "MAPPING"),
                key=lambda w: w.y, default=None)
    if titel is None:
        return None
    x, y = round(titel.x), round(titel.y)
    dx, dy, breite, hoehe = _LAEUFER
    ort = QRect(x + dx, y + dy, breite, hoehe)
    # Hochgerechnet verschwimmen die Ziffern: Bei 1080 wurde aus der 3 eine 5.
    laeufer = _laeufer(bild.copy(ort)) if faktor >= 1 else None
    if laeufer is None:
        laeufer = next((int(t[1]) for w in lesen(ort) if (t := re.fullmatch(r"([0-6])[/1l|]6", w.text))), None)
    angebot = None
    anker = min((w for w in woerter if w.text == "Expected"), key=lambda w: w.y, default=None)
    if anker is not None:
        # Zweimal gelesen, einmal nur der Tooltip: Was nicht übereinstimmt, gilt nicht.
        genauer = lesen(QRect(round(anker.x) + _TOOLTIP[0], round(anker.y) + _TOOLTIP[1],
                              *_TOOLTIP[2:]).intersected(bild.rect()))
        zweite = min((w for w in genauer if w.text == "Expected"), key=lambda w: w.y, default=anker)
        paare = zip(_werte(_tooltip(woerter, anker)), _werte(_tooltip(genauer, zweite)))
        stufe = re.search(r"\bTIER (\d{1,2})\b", " ".join(w.text.strip("()") for w in woerter).upper())
        angebot = Quote(int(stufe[1]) if stufe else None, *(a if a == b else None for a, b in paare))
    faecher = [(x + _FACH_0[0] + round(k * _FACH), y + _FACH_0[1]) for k in range(_FAECHER)]
    belegt = [_belegt(bild, *f) for f in faecher]
    rest, wartend = None, 0
    for k, fach in enumerate(faecher):
        if belegt[k] and (rest := _restzeit(bild, *fach)) is not None:
            wartend = sum(belegt[k + 1:])
            break

    def platz(ort: tuple[int, int, int, int]) -> QRect:
        return QRect(round((x + ort[0]) * faktor), round((y + ort[1]) * faktor),
                     round(ort[2] * faktor), round(ort[3] * faktor))
    return Found(laeufer, angebot, rest, wartend, platz(_FENSTER), platz(_HINWEIS))


# --- Datei --------------------------------------------------------------------- #

FILE = "kingsmarch-maps"


def stored(konto: str, liga: str, teil: str, lesen, leer):
    try:
        roh = league_file.load(FILE, konto, liga).get(teil)
        return lesen(roh) if roh else leer
    except (KeyError, TypeError, ValueError, AttributeError):
        log.exception("Kingsmarch: Karten von %s nicht gelesen", liga)
        return leer


def load_team(konto: str, liga: str) -> Team | None:
    return stored(konto, liga, "team", lambda d: Team(
        tuple(int(w) for w in d["wages"]), datetime.fromisoformat(d["read"])), None)


def put_team(konto: str, liga: str, loehne: list[int | None], jetzt: datetime | None = None) -> bool:
    """Die Mannschaft auf dem Workers-Fenster eines Map-Devices. Fehlt ein
    Lohn, gilt auch die vorige nicht mehr."""
    neu = None if None in loehne or not loehne else {
        "wages": sorted(loehne), "read": (jetzt or datetime.now()).isoformat(timespec="seconds")}
    return league_file.put(FILE, konto, liga, {"team": neu})


def load_tries(konto: str, liga: str) -> tuple[Try, ...]:
    return stored(konto, liga, "tries", lambda liste: tuple(
        Try(int(d["tier"]), tuple(int(w) for w in d["wages"]), int(d["completion"]),
            int(d.get("most", d["completion"])), int(d["seconds"]), int(d["risk"]),
            datetime.fromisoformat(d["read"])) for d in liste if d["risk"] is not None), ())


def add_try(konto: str, liga: str, neu: Try) -> bool:
    """Je Stufe und Mannschaft zählt die letzte Ablesung."""
    alle = [t for t in load_tries(konto, liga) if (t.tier, t.wages) != (neu.tier, neu.wages)] + [neu]
    return league_file.put(FILE, konto, liga, {"tries": [
        {**t._asdict(), "read": t.read.isoformat(timespec="seconds")} for t in alle]})


def load_clock(konto: str, liga: str) -> Clock | None:
    return stored(konto, liga, "clock", lambda d: Clock(
        datetime.fromisoformat(d["due"]), int(d["maps"]), int(d["waiting"]), bool(d["told"])), None)


def put_clock(konto: str, liga: str, uhr: Clock) -> bool:
    return league_file.put(FILE, konto, liga, {"clock": {
        **uhr._asdict(), "due": uhr.due.isoformat(timespec="seconds")}})


# --- Rechnen ------------------------------------------------------------------- #

def clock(gefunden: Found, versuche: tuple[Try, ...], team: Team | None, jetzt: datetime) -> Clock | None:
    """Für wartende Karten gilt die Dauer, die der Tooltip dieser Mannschaft
    zuletzt nannte; ohne sie meldet sich die Uhr schon nach der ersten."""
    if gefunden.left is None:
        return None
    due = (jetzt + gefunden.left).replace(microsecond=0)
    dauer = max((t for t in versuche if team and t.wages == team.wages and jetzt - t.read < KEEP),
                key=lambda t: t.read, default=None)
    if gefunden.waiting and dauer is None:
        return Clock(due, 1, gefunden.waiting)
    return Clock(due + gefunden.waiting * timedelta(seconds=dauer.seconds if dauer else 0),
                 1 + gefunden.waiting)


def usable(gefunden: Found, team: Team | None) -> bool:
    """Ob die zuletzt gelesene Mannschaft die an diesem Map-Device sein kann.
    Ohne die Zahl der Läufer weiß das niemand."""
    return team is not None and gefunden.runners == len(team.wages)


def duration_text(sekunden: int) -> str:
    return f"{sekunden // 3600}:{sekunden % 3600 // 60:02} h"


def _risiko(risiko: int) -> str:
    return f"{risiko}% risk of losing a worker"


def completion_text(wert: Quote | Try) -> str:
    return f"{wert.completion}%" if wert.completion == wert.most else f"{wert.completion}–{wert.most}%"


def note(gefunden: Found, versuch: Try | None, versuche: tuple[Try, ...], uhr: Clock | None) -> tuple[str, str]:
    """(Text, Stufe nach §look) für das Schild im Mapping-Fenster."""
    zeilen, ton = [], look.PLAIN
    if uhr is not None:
        karten = "map" if uhr.maps == 1 else f"{uhr.maps} maps"
        zeilen.append(f"🗺 {'First ' if uhr.waiting else ''}{karten} done at <b>{uhr.due:%H:%M}</b>")
    q = gefunden.quote
    if versuch is not None:
        andere = [t for t in versuche if t.tier == versuch.tier and t.wages != versuch.wages]
        beste = min(andere, key=lambda t: t.per_full_map, default=None)
        zeilen += [f"<b>{versuch.gold:,.0f} gold</b> for this Tier {versuch.tier} map",
                   f"{completion_text(versuch)} in {duration_text(versuch.seconds)}, {_risiko(versuch.risk)}",
                   f"{versuch.per_full_map:,.0f} per full map with the risk"]
        if beste is None:
            zeilen.append("Swap workers and press again to compare")
        elif versuch.per_full_map <= beste.per_full_map:
            zeilen.append("✅ Best crew so far for this tier")
            ton = look.GOOD
        else:
            leute = "1 worker" if len(beste.wages) == 1 else f"{len(beste.wages)} workers"
            zeilen.append(f"Better: {leute} for {sum(beste.wages):,}/h, {beste.per_full_map:,.0f}")
            ton = look.WARN
    elif q is not None:
        if None not in q:
            zeilen.append(f"{completion_text(q)} in {duration_text(q.seconds)}, {_risiko(q.risk)}")
            zeilen.append("What does it cost? Press the key once<br>in the workers window of this device"
                          if gefunden.runners is not None else "How many workers? Could not be read")
        else:
            zeilen.append("This map could not be read completely")
            ton = look.WARN
    return "<br>".join(zeilen), ton
