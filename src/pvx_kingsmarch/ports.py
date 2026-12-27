"""Was ein Hafen sich gerade wünscht (§4.97).

Peter, 2026-12-27: "Und auch die Boni der einzelnen Häfen beim Mouse-Over
erfassen". Steht im Harbour die Maus auf einem Hafen, zeigt das Spiel ein
Fenster mit bis zu drei Waren, der schon gelieferten und der gewünschten Menge
und dem Bonus. Gelesen wird es mit derselben Taste wie die Arbeiter: ein
Tastendruck, ein Bild.

Wörter liest die Texterkennung von Windows; sie steht auch bei Verisium und
Pumpkin richtig, von denen es noch kein Bild gibt. Bei den Zahlen rät sie ("+800/6"),
die liest der eigene Ziffernleser. Was eine Ware bringt, steht dort nicht und
hier auch nicht (§shipping).
"""

from __future__ import annotations

import json
import logging
from datetime import datetime
from difflib import SequenceMatcher
from pathlib import Path
from typing import NamedTuple

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QImage

from poe_view.extras import api
from pvx_kingsmarch import recruits as r
from pvx_kingsmarch.shipping import CONFIRMED, GOODS, PORTS, Knowledge

log = logging.getLogger(__name__)

# Alles vom Anfang des Worts "Favoured" in der Überschrift aus, bei 1440
# Bildzeilen. Gemessen an den Fenstern aller sechs Häfen.
_ZEILEN = (42, 87, 132)         # je Ware
_NAME_BIS = 125                 # danach kommt der Strich vor den Zahlen
_ZAHLEN = (121, 170, 28)        # x, Breite, Höhe
# Die Zahlen stehen mittig, "0/280.000 +80%" füllt das Feld fast. Wie das Spiel
# Platz für eine größere gelieferte Menge schafft, zeigte noch kein Bild: Was
# bis an den Rand reicht, könnte abgeschnitten sein.
_RAND = 8
_TITEL = (-100, -60)            # y des Hafennamens
_FENSTER = (-143, -100, 465, 372)
_HINWEIS = (-143, 276, 465, 92)     # unter dem Fenster
_AEHNLICH = 0.7                 # "lanthimum" sind 0,94, die ähnlichsten zwei Waren 0,46
# Grün auf Papier; schwarze Schrift hat höchstens 4.
_GRUEN = 20
_SCHWELLEN, _EINIG = (85, 95, 105, 115, 125), 2


class Wish(NamedTuple):
    good: str
    sent: int | None
    wanted: int | None
    bonus: int | None           # Prozent


class Port(NamedTuple):
    name: str
    wishes: tuple[Wish, ...]
    read: datetime

    def wish(self, good: str) -> Wish | None:
        return next((w for w in self.wishes if w.good == good), None)


class Found(NamedTuple):
    port: Port
    complete: bool
    box: QRect                  # das Fenster des Spiels, in Bildpixeln
    note: QRect                 # Platz für unser Schild


def _wort(text: str, moegliche: tuple[str, ...]) -> str:
    """Das ähnlichste, "" wenn keins passt."""
    def gleich(m: str) -> float:
        return SequenceMatcher(None, text.lower(), m.lower()).ratio()
    bestes = max(moegliche, key=gleich)
    return bestes if gleich(bestes) >= _AEHNLICH else ""


def _zahlen_bei(g: r._Grau, x: int, y: int, schwelle: int) -> list[int | None]:
    """"0/280.000 +80%" → [0, 280000, 80], ``None`` für jede Zahl, an der der
    Vergleich zweifelt."""
    _x, breite, hoehe = _ZAHLEN
    farben = [[g.red_green(x + dx, y + dy) for dx in range(breite)] for dy in range(hoehe)]
    # Im Rotkanal ist das Grün fast so dunkel wie das Schwarz.
    maske = [[int(rot < schwelle) for rot, _gruen in zeile] for zeile in farben]
    texte, teil, zweifel, prozent = ["", "", ""], 0, set(), False
    for fleck in sorted(api.blobs(maske), key=lambda f: min(p[0] for p in f)):
        xs, ys = [p[0] for p in fleck], [p[1] for p in fleck]
        w, h = max(xs) - min(xs) + 1, max(ys) - min(ys) + 1
        gruen = sum(farben[py][px][1] - farben[py][px][0] for px, py in fleck) / len(fleck) > _GRUEN
        if h > 16 and w <= 7 and not gruen and teil == 0:
            teil = 1                    # der Schrägstrich
        elif gruen and teil < 2:
            teil = 2                    # das Plus
        elif teil == 2 and (h < 10 or w >= 12):
            prozent = True
            break
        elif h >= 10:
            zeichen = [[0] * w for _ in range(h)]
            for px, py in fleck:
                zeichen[py - min(ys)][px - min(xs)] = 1
            ziffer = api.digit(zeichen)
            if (ziffer is None or min(xs) < _RAND or gruen != (teil == 2)
                    or ziffer == "1" and h > r._EINS_HOECHSTENS):
                zweifel.add(teil)
            texte[teil] += ziffer or ""
        elif h >= 5:                    # Bruchstück einer Ziffer; der Punkt ist kleiner
            zweifel.add(teil)
    if teil < 2:                        # ohne Strich und Plus weiß man nicht, was was ist
        return [None] * 3
    zahlen = [int(t) if t and i not in zweifel else None for i, t in enumerate(texte)]
    if prozent and zahlen[2] and zahlen[2] % 10 == 0:       # der Bonus geht in Zehnern
        return zahlen
    return [*zahlen[:2], None]


def _zahlen(g: r._Grau, x: int, y: int) -> list[int | None]:
    """Bei anderen Auflösungen ist die Schrift weicher, deshalb mehrere
    Schwellen. Widersprechen sie sich oder zweifeln die meisten, gilt keine."""
    je_zahl = [[z for z in zahlen if z is not None]
               for zahlen in zip(*(_zahlen_bei(g, x, y, s) for s in _SCHWELLEN))]
    return [z[0] if len(z) >= _EINIG and len(set(z)) == 1 else None for z in je_zahl]


def read_port(bild: QImage, erkennen: api.Recognizer | None = None,
              jetzt: datetime | None = None) -> Found | None:
    """Das Fenster des Hafens unter der Maus; ``None``, wenn keins offen ist."""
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

    woerter = lesen(bild.rect())
    # Unten im Fenster steht das Wort noch einmal ("reroll Favoured Resources").
    anker = min((w for w in woerter if _wort(w.text, ("Favoured",))), key=lambda w: w.y, default=None)
    if anker is None:
        return None
    # Auf dem ganzen Bild fehlt manchmal ein Wort, das im Ausschnitt da ist.
    genauer = lesen(QRect(round(anker.x) + _FENSTER[0], round(anker.y) + _FENSTER[1],
                           *_FENSTER[2:]).intersected(bild.rect()))

    def zeile(von: float, bis: float, x_bis: float, moegliche: tuple[str, ...]) -> str:
        """Jede der beiden Ablesungen für sich, die genauere zuerst."""
        for ablesung in (genauer, woerter):
            text = " ".join(w.text for w in sorted(ablesung, key=lambda w: w.x)
                            if von <= w.y - anker.y <= bis and _FENSTER[0] < w.x - anker.x < x_bis)
            if wort := _wort(text, moegliche):
                return wort
        return ""

    name = zeile(*_TITEL, _FENSTER[0] + _FENSTER[2], PORTS)
    if not name:
        return None
    g, x, y = r._Grau(bild), round(anker.x), round(anker.y)
    wuensche, vollstaendig = [], True
    for ab in _ZEILEN:
        ware = zeile(ab - 14, ab + 14, _NAME_BIS, GOODS)
        zahlen = _zahlen(g, x + _ZAHLEN[0], y + ab - 7)
        if ware:
            wuensche.append(Wish(ware, *zahlen))
        # Eine leere Zeile ist in Ordnung: Te Onui hatte nur zwei Wünsche.
        if any(z is None for z in zahlen) if ware else any(z is not None for z in zahlen):
            vollstaendig = False

    def platz(dx: int, dy: int, breite: int, hoehe: int) -> QRect:
        return QRect(round((x + dx) * faktor), round((y + dy) * faktor),
                     round(breite * faktor), round(hoehe * faktor))
    return Found(Port(name, tuple(wuensche), jetzt or datetime.now()),
                 vollstaendig and bool(wuensche), platz(*_FENSTER), platz(*_HINWEIS))


# --- Datei --------------------------------------------------------------------- #

def path(konto: str) -> Path:
    """Als Funktion, damit die Testfixture greift."""
    return api.account_file("kingsmarch-ports", konto)


def _lesen(konto: str) -> dict | None:
    """``None`` = die Datei ist da, aber nicht lesbar: dann nie schreiben."""
    try:
        roh = json.loads(path(konto).read_text(encoding="utf-8"))
        return roh if isinstance(roh, dict) else None
    except FileNotFoundError:
        return {}
    except (OSError, ValueError):
        log.exception("Kingsmarch: Häfen nicht gelesen")
        return None


def load(konto: str, liga: str) -> dict[str, Port]:
    """Je Hafen der zuletzt gelesene Stand."""
    try:
        return {str(name): Port(str(name), tuple(Wish(str(w[0]), *w[1:]) for w in d["wishes"]),
                                datetime.fromisoformat(d["read"]))
                for name, d in ((_lesen(konto) or {}).get(liga) or {}).items()}
    except (KeyError, TypeError, ValueError, AttributeError, IndexError):
        log.exception("Kingsmarch: Häfen von %s nicht gelesen", liga)
        return {}


def put(konto: str, liga: str, port: Port) -> bool:
    roh = _lesen(konto)
    if roh is None:
        return False
    if not isinstance(roh.get(liga), dict):
        roh[liga] = {}
    roh[liga][port.name] = {"read": port.read.isoformat(timespec="seconds"),
                            "wishes": [list(w) for w in port.wishes]}
    try:
        path(konto).parent.mkdir(parents=True, exist_ok=True)
        api.write_json(path(konto), roh)
    except OSError:
        log.exception("Kingsmarch: Häfen nicht gespeichert")
        return False
    return True


def note(port: Port, wissen: Knowledge) -> str:
    """Für das Schild unter dem Fenster des Spiels: je Wunsch, was der Spieler
    selbst schon herausgefunden hat."""
    zeilen = []
    for w in port.wishes:
        feld = wissen.cells[w.good, port.name]
        arten = sorted(feld.kinds, key=lambda a: (-feld.kinds[a], a))     # das Schild ist schmal
        mehr = f" +{len(arten) - 2} more" if len(arten) > 2 else ""
        bringt = (f"brought {', '.join(arten[:2])}{mehr} "
                  + ("✅" if feld.status == CONFIRMED else "❔")) if feld.kinds else "not sent yet"
        zeilen.append(f"<b>{w.good}</b> {bonus(w)}: {bringt}")
    return "<br>".join(zeilen)


def bonus(w: Wish) -> str:
    return "+?" if w.bonus is None else f"+{w.bonus}%"
