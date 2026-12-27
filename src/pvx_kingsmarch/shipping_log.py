"""Das Logbuch der Forschungsfahrten, je Konto (§4.94).

Das Wissen gilt über Ligen hinweg, Ruthless hat seine eigene Datei: Dort gibt
das Spiel anderes heraus. Ein neues Kapitel leert die Karte, nicht die Datei;
gelöscht wird nur von Hand.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import NamedTuple

from poe_view.extras.api import account_file, is_ruthless_league, write_json
from pvx_kingsmarch.shipping import AT_SEA, Voyage

log = logging.getLogger(__name__)


class Chapter(NamedTuple):
    number: int = 1
    started: datetime | None = None
    voyages: tuple[Voyage, ...] = ()


def path(konto: str, liga: str) -> Path:
    return account_file("kingsmarch-shipping", konto, "ruthless" if is_ruthless_league(liga) else None)


def _fahrt(d: dict) -> Voyage:
    return Voyage(datetime.fromisoformat(d["sent"]), str(d["league"]), str(d["port"]),
                  tuple(str(w) for w in d["cargo"]), str(d["state"]),
                  datetime.fromisoformat(d["back"]) if d["back"] else None,
                  {str(a): {str(n): int(z) for n, z in namen.items()}
                   for a, namen in d["found"].items()},
                  d.get("ship"), datetime.fromisoformat(d["due"]) if d.get("due") else None,
                  tuple((str(w), str(form), zahl) for w, form, zahl in d.get("load", ())),
                  bool(d.get("told")))


def _kapitel(pfad: Path) -> list[Chapter] | None:
    """``None`` = die Datei ist da, aber nicht lesbar: dann nie schreiben."""
    try:
        roh = json.loads(pfad.read_text(encoding="utf-8"))
        return [Chapter(i, datetime.fromisoformat(k["started"]),
                        tuple(_fahrt(d) for d in k["voyages"]))
                for i, k in enumerate(roh["chapters"], 1)]
    except FileNotFoundError:
        return []
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        log.exception("Kingsmarch: Logbuch %s nicht gelesen", pfad.name)
        return None


def _schreiben(pfad: Path, kapitel: list[Chapter]) -> bool:
    try:
        pfad.parent.mkdir(parents=True, exist_ok=True)
        write_json(pfad, {"chapters": [{
            "started": k.started.isoformat(timespec="seconds"),
            "voyages": [{**f._asdict(), "sent": f.sent.isoformat(),
                         "back": f.back.isoformat(timespec="seconds") if f.back else None,
                         "due": f.due.isoformat(timespec="seconds") if f.due else None}
                        for f in k.voyages]} for k in kapitel]})
    except OSError:
        log.exception("Kingsmarch: Logbuch nicht gespeichert")
        return False
    return True


def load(konto: str, liga: str) -> Chapter:
    """Das laufende Kapitel."""
    kapitel = _kapitel(path(konto, liga))
    return kapitel[-1] if kapitel else Chapter()


def put(konto: str, liga: str, fahrt: Voyage) -> bool:
    """Eintragen oder, bei gleichem ``sent``, ersetzen. ``False``, wenn nichts
    gespeichert wurde."""
    kapitel = _kapitel(path(konto, liga))
    if kapitel is None:
        return False
    k = kapitel[-1] if kapitel else Chapter(1, fahrt.sent)
    fahrten = [fahrt if f.sent == fahrt.sent else f for f in k.voyages]
    if fahrt not in fahrten:
        fahrten.append(fahrt)
    return _schreiben(path(konto, liga), [*kapitel[:-1], k._replace(voyages=tuple(fahrten))])


def new_chapter(konto: str, liga: str, jetzt: datetime | None = None) -> bool:
    """Von vorn anfangen. Schiffe, die noch unterwegs sind, kommen mit."""
    kapitel = _kapitel(path(konto, liga))
    if not kapitel:
        return False
    alt = kapitel[-1]
    unterwegs = tuple(f for f in alt.voyages if f.state == AT_SEA)
    fertig = tuple(f for f in alt.voyages if f.state != AT_SEA)
    return _schreiben(path(konto, liga), [
        *kapitel[:-1], alt._replace(voyages=fertig),
        Chapter(len(kapitel) + 1, jetzt or datetime.now(), unterwegs)])


def leagues(konto: str) -> list[str]:
    """Ligen mit Fahrten im laufenden Kapitel, auch Ruthless."""
    return list(dict.fromkeys(f.league for liga in ("", "Ruthless")
                              for f in load(konto, liga).voyages if f.league))
