"""Eine Datei je Konto, darin je Liga ein Satz Einträge: Wünsche der Häfen
(§4.97) und Lager (§4.98)."""

from __future__ import annotations

import json
import logging
from pathlib import Path

from poe_view.extras import api

log = logging.getLogger(__name__)


def path(name: str, konto: str) -> Path:
    """Als Funktion, damit die Testfixture greift."""
    return api.account_file(name, konto)


def _lesen(name: str, konto: str) -> dict | None:
    """``None`` = die Datei ist da, aber nicht lesbar: dann nie schreiben."""
    try:
        roh = json.loads(path(name, konto).read_text(encoding="utf-8"))
        return roh if isinstance(roh, dict) else None
    except FileNotFoundError:
        return {}
    except (OSError, ValueError):
        log.exception("Kingsmarch: %s nicht gelesen", name)
        return None


def load(name: str, konto: str, liga: str) -> dict:
    eintraege = (_lesen(name, konto) or {}).get(liga)
    return eintraege if isinstance(eintraege, dict) else {}


def put(name: str, konto: str, liga: str, eintraege: dict) -> bool:
    """Ersetzt nur die genannten Einträge dieser Liga."""
    roh = _lesen(name, konto)
    if roh is None:
        return False
    roh[liga] = {**(roh[liga] if isinstance(roh.get(liga), dict) else {}), **eintraege}
    try:
        path(name, konto).parent.mkdir(parents=True, exist_ok=True)
        api.write_json(path(name, konto), roh)
    except OSError:
        log.exception("Kingsmarch: %s nicht gespeichert", name)
        return False
    return True
