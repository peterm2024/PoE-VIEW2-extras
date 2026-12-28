"""Die eigenen Arbeiter, je Liga gemerkt (§4.85).

Peter, 2026-12-27: "Wir sollten in PV auch eine Tabelle mit unseren aktuell
rekrutierten Arbeitern anzeigen". Die API kennt sie nicht, also wächst die
Liste aus den Ablesungen: Raulfs rechte Liste und die Workers-Fenster der
Stationen zeigen je sechs oder sieben auf einmal.

Der Name ist Handschrift und wird nicht gelesen, sondern als kleines Bild
aufgehoben. Wiedererkannt wird ein Arbeiter an Berufen, Rängen und Lohn;
stehen auf EINEM Bild zwei gleiche, sind es zwei. War ein Rang oder der Lohn
einmal verlesen, verrät ihn das Namensbild: dieselbe Person, die neue Ablesung gilt.

Wer entlassen wurde, fehlt einfach, und das sagt kein Bild allein. Oben im
Fenster steht aber, wie viele es sind ("18/90"): Sind so viele innerhalb von
``SCAN`` gelesen, gehören die übrigen nicht mehr dazu. Gezählt wird erst ab
dem Bild, auf dem sich zuletzt etwas geändert hatte: Wer davor gelesen wurde,
kann inzwischen der Entlassene sein.
"""

from __future__ import annotations

import base64
import itertools
import json
import logging
from collections.abc import Iterable
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, NamedTuple

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QRect, Qt
from PySide6.QtGui import QImage

from poe_view.extras.api import account_file, write_json
from pvx_kingsmarch import recruits as r
from pvx_kingsmarch.recruits import Recruit, Sheet, Skill
from pvx_kingsmarch.workers import Workers

log = logging.getLogger(__name__)

SCAN = timedelta(minutes=15)
IDLE = "Idle"
# In der Zeile bzw. Karte: x, y, Breite, Höhe bei 1440 Bildzeilen.
_NAME_LISTE, _NAME_KARTE = (18, 2, 178, 34), (0, 2, 160, 34)
_TUN = (10, 50, 304, 20)        # was jemand gerade tut, nur auf den Karten
_IDLING = range(35, 63)         # so breit ist "Idling"; "Mapping" hat 76
# Namensbilder, 34 hoch. Dieselben decken sich zu 100 %, verschiedene höchstens
# zu 84 % (67 Bilder, 2026-12-28).
_NAME_HOCH, _RAND, _TIEF = 34, 2, 80
_VERSATZ, _GLEICH = (6, 4), 0.93


class Seen(NamedTuple):
    """Ein Arbeiter auf dem Bild von eben."""
    recruit: Recruit
    works: str | None           # Station, ``IDLE`` oder ``None`` = nicht zu sehen
    name: QImage


class Worker(NamedTuple):
    skills: tuple[Skill, ...]
    wage: int
    works: str                  # wo zuletzt gesehen, "" = noch nicht bekannt
    seen: datetime
    name: str                   # PNG, base64
    gone: bool = False
    number: int = 0             # unterscheidet zwei gleiche

    @property
    def recruit(self) -> Recruit:
        return Recruit(0, self.skills, None, self.wage, own=True)

    def name_image(self) -> QImage:
        return QImage.fromData(QByteArray.fromBase64(self.name.encode("ascii")))


class Crew(NamedTuple):
    total: int | None           # laut Spiel, ``None`` = noch nie gelesen
    workers: tuple[Worker, ...]     # ohne die entlassenen

    @property
    def complete(self) -> bool:
        """Ob die Liste mit der Zahl im Spiel übereinstimmt. Nur dann rät das
        Programm zum Entlassen: Wer auf See geblieben ist und noch in der
        Liste steht, wäre sonst der "billigere andere"."""
        return bool(self.workers) and len(self.workers) == self.total


# --- Vom Bild ------------------------------------------------------------------ #

def _breite(bild: QImage, feld: QRect) -> int:
    """So breit ist die graue Schrift im Feld, gemessen am Papier jeder Spalte."""
    g = r._Grau(bild)
    def tinte(x: int) -> bool:
        spalte = [g(x, y) for y in range(feld.top(), feld.bottom() + 1)]
        papier = sorted(spalte)[len(spalte) * 3 // 4]
        return sum(wert < papier - 22 for wert in spalte) >= 2
    xs = [x for x in range(feld.left(), feld.right() + 1) if tinte(x)]
    return xs[-1] - xs[0] + 1 if xs else 0


def from_picture(bild: QImage, blatt: Sheet | Workers) -> list[Seen]:
    """Die eigenen, soweit vollständig gelesen."""
    karte, f = isinstance(blatt, Workers), blatt.scale
    if karte and bild.height() != r.HEIGHT:
        klein = bild.scaledToHeight(r.HEIGHT, Qt.TransformationMode.SmoothTransformation)
    else:
        klein = bild
    liste = []
    for w in blatt.recruits:
        if not (w.own and w.complete and w.skills):
            continue
        zeile = blatt.row_rect(w)
        x, y, breite, hoehe = _NAME_KARTE if karte else _NAME_LISTE
        name = bild.copy(zeile.left() + round(x * f), zeile.top() + round(y * f),
                         round(breite * f), round(hoehe * f))
        tut = None
        if karte and w.assigned:
            tut = blatt.job or None
        elif karte:
            x, y, breite, hoehe = _TUN
            feld = QRect(round(zeile.left() / f) + x, round(zeile.top() / f) + y, breite, hoehe)
            tut = IDLE if _breite(klein, feld) in _IDLING else None
        liste.append(Seen(w, tut, name))
    return liste


def _tinte(bild: QImage) -> set[tuple[int, int]]:
    """Die schwarzen Punkte der Handschrift, ohne den dunklen Rand der Karten."""
    if bild.isNull():
        return set()
    grau = bild.convertToFormat(QImage.Format.Format_Grayscale8)
    breite, hoehe, zeile, roh = grau.width(), grau.height(), grau.bytesPerLine(), bytes(grau.constBits())
    papier = sorted(roh[y * zeile + x] for y in range(hoehe) for x in range(breite))[breite * hoehe * 3 // 4]
    return {(x, y) for y in range(_RAND, hoehe - _RAND) for x in range(_RAND, breite - _RAND)
            if roh[y * zeile + x] < papier - _TIEF}


def same_name(a: QImage, b: QImage) -> bool:
    """Ob zwei Namensbilder denselben Namen zeigen. In Raulfs Liste sitzt er
    ein paar Pixel anders als auf den Karten der Stationen."""
    eins, zwei = _tinte(a), _tinte(b)
    if min(len(eins), len(zwei)) < 100:         # ein Name hat 470 bis 880
        return False
    dick_eins, dick_zwei = ({(x + i, y + j) for x, y in tinte for i in (-1, 0, 1) for j in (-1, 0, 1)}
                            for tinte in (eins, zwei))
    dx, dy = _VERSATZ
    return any(sum((x + i, y + j) in dick_zwei for x, y in eins) >= _GLEICH * len(eins)
               and sum((x - i, y - j) in dick_eins for x, y in zwei) >= _GLEICH * len(zwei)
               for i in range(-dx, dx + 1) for j in range(-dy, dy + 1))


def _png(bild: QImage) -> str:
    puffer = QBuffer()
    puffer.open(QIODevice.OpenModeFlag.WriteOnly)
    bild.scaledToHeight(_NAME_HOCH, Qt.TransformationMode.SmoothTransformation).convertToFormat(
        QImage.Format.Format_Grayscale8).save(puffer, "PNG")
    return bytes(puffer.data().toBase64()).decode("ascii")


# --- Datei --------------------------------------------------------------------- #

def crew_path(konto: str) -> Path:
    """Als Funktion, damit die Testfixture greift."""
    return account_file("kingsmarch-workers", konto)


def _lesen(konto: str) -> dict[str, Any] | None:
    """``None``, wenn die Datei da ist, aber nicht zu lesen: Dann darf sie auch
    niemand überschreiben."""
    try:
        roh = json.loads(crew_path(konto).read_text(encoding="utf-8"))
        return roh if isinstance(roh, dict) else None
    except FileNotFoundError:
        return {}
    except (OSError, ValueError):
        log.exception("Kingsmarch: eigene Arbeiter nicht gelesen")
        return None


def _arbeiter(roh: dict[str, Any], liga: str) -> tuple[int | None, list[Worker]]:
    eintrag = roh.get(liga) or {}
    return eintrag.get("total"), [
        Worker(tuple(Skill(str(job), int(rang)) for job, rang in d["skills"]), int(d["wage"]),
               str(d["works"]), datetime.fromisoformat(d["seen"]), str(d["name"]),
               bool(d["gone"]), int(d["number"])) for d in eintrag.get("workers", [])]


def leagues(konto: str) -> list[str]:
    return list(_lesen(konto) or {})


def load(konto: str, liga: str) -> Crew:
    try:
        total, alle = _arbeiter(_lesen(konto) or {}, liga)
    except (KeyError, TypeError, ValueError):
        log.exception("Kingsmarch: eigene Arbeiter von %s nicht gelesen", liga)
        return Crew(None, ())
    return Crew(total, tuple(w for w in alle if not w.gone))


def _kann_derselbe_sein(w: Worker, r_: Recruit) -> bool:
    """Lohn und Ränge ändern sich im Spiel nicht, verlesen wird höchstens eines
    davon. Zwei Leute gleichen Namens bleiben so zwei."""
    return w.wage == r_.wage or w.skills == r_.skills


def add(konto: str, liga: str, gesehen: Iterable[Seen], total: int | None,
        jetzt: datetime | None = None) -> bool:
    """Eintragen, was auf einem Bild stand. ``False``, wenn nichts gespeichert
    werden konnte."""
    jetzt, roh = jetzt or datetime.now(), _lesen(konto)
    if roh is None:
        return False
    try:
        alt, liste = _arbeiter(roh, liga)
    except (KeyError, TypeError, ValueError):
        log.exception("Kingsmarch: eigene Arbeiter von %s nicht gelesen", liga)
        return False
    alle = {(w.skills, w.wage, w.number): w for w in liste}
    bekannt = set(alle)
    vergeben: dict[tuple, Seen] = {}
    neue = []
    for s in gesehen:                   # zuerst, wer sich unter seinesgleichen am Namen verrät
        zwillinge = [k for k in alle if k[:2] == (s.recruit.skills, s.recruit.wage) and k not in vergeben]
        treffer = [k for k in zwillinge if len(zwillinge) > 1 and same_name(alle[k].name_image(), s.name)]
        if treffer:
            vergeben[treffer[0]] = s
        else:
            neue.append(s)
    for s in neue:
        nummer = next(n for n in itertools.count()
                      if (s.recruit.skills, s.recruit.wage, n) not in vergeben)
        vergeben[s.recruit.skills, s.recruit.wage, nummer] = s
    for schluessel, s in vergeben.items():
        verlesen = [k for k, w in alle.items() if k not in vergeben and k[:2] != schluessel[:2]
                    and _kann_derselbe_sein(w, s.recruit) and same_name(w.name_image(), s.name)]
        vorher = alle.get(schluessel) or (alle[verlesen[0]] if verlesen else None)
        for k in verlesen:
            del alle[k]
        alle[schluessel] = Worker(
            *schluessel[:2], s.works if s.works is not None else vorher.works if vorher else "", jetzt,
            vorher.name if vorher else _png(s.name), False, schluessel[2])
    total = alt if total is None else total
    neueste = sorted(alle.values(), key=lambda w: w.seen, reverse=True)
    try:
        seit = datetime.fromisoformat((roh.get(liga) or {})["since"])
    except (KeyError, TypeError, ValueError):
        seit = jetzt
    if total != alt or alle.keys() - bekannt:
        seit = jetzt
    if (total and len(neueste) > total and neueste[total - 1].seen >= max(seit, neueste[0].seen - SCAN)
            and neueste[total].seen < neueste[total - 1].seen):
        neueste[total:] = [w._replace(gone=True) for w in neueste[total:]]
    roh[liga] = {"total": total, "since": seit.isoformat(timespec="seconds"), "workers": [
        {**w._asdict(), "skills": [list(s) for s in w.skills],
         "seen": w.seen.isoformat(timespec="seconds")} for w in neueste]}
    try:
        crew_path(konto).parent.mkdir(parents=True, exist_ok=True)
        write_json(crew_path(konto), roh)
    except OSError:
        log.exception("Kingsmarch: eigene Arbeiter nicht gespeichert")
        return False
    return True
