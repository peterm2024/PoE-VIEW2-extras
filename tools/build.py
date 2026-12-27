"""Baut aus jedem Paket unter ``src`` eine Datei für den Extras-Ordner:

    ../PoE-VIEW2/.venv/Scripts/python.exe tools/build.py              # alle
    ../PoE-VIEW2/.venv/Scripts/python.exe tools/build.py kingsmarch   # nur eins

Ergebnis: ``dist/<key>.pvx``. Gleicher Inhalt gibt dieselbe Datei, Byte für
Byte: PoE-VIEW2 merkt sich die Prüfsumme und fragt sonst bei jedem Bauen neu.
Danach sieht PoE-VIEW2 selbst nach, ob es die Dateien laden würde.
"""

from __future__ import annotations

import json
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

from _pfade import ROOT, SRC

DIST = ROOT / "dist"
_ZEIT = (2026, 1, 1, 0, 0, 0)


def keys() -> list[str]:
    return sorted(p.name.removeprefix("pvx_") for p in SRC.glob("pvx_*") if p.is_dir())


def build(key: str, ordner: Path = DIST) -> Path:
    paket = SRC / f"pvx_{key}"
    angaben = json.loads((paket / "extra.json").read_text(encoding="utf-8"))
    if angaben["key"] != key:
        raise SystemExit(f"{paket.name}: key ist {angaben['key']!r}")
    inhalt = {"extra.json": paket / "extra.json", "LICENSE": ROOT / "LICENSE"}
    inhalt |= {p.relative_to(SRC).as_posix(): p for p in sorted(paket.rglob("*.py"))}
    ordner.mkdir(parents=True, exist_ok=True)
    ziel = ordner / f"{key}.pvx"
    with zipfile.ZipFile(ziel, "w") as archiv:
        for name, pfad in inhalt.items():
            eintrag = zipfile.ZipInfo(name, _ZEIT)
            eintrag.compress_type = zipfile.ZIP_DEFLATED
            eintrag.create_system = 0
            # Git liefert je nach Rechner CRLF oder LF.
            archiv.writestr(eintrag, pfad.read_bytes().replace(b"\r\n", b"\n"))
    return ziel


def problems(dateien: list[Path]) -> dict[str, str]:
    """Datei → was PoE-VIEW2 an ihr auszusetzen hat, leer = ladbar."""
    from poe_view import config
    from poe_view.extras import loader
    echt = config.APP_DATA_DIR
    with tempfile.TemporaryDirectory() as temp:
        config.APP_DATA_DIR = Path(temp)
        try:
            loader.folder().mkdir()
            for datei in dateien:
                shutil.copy(datei, loader.folder())
            return {d.path.name: d.problem for d in loader.scan()}
        finally:
            config.APP_DATA_DIR = echt


def main() -> int:
    dateien = [build(k) for k in (sys.argv[1:] or keys())]
    grund = problems(dateien)
    for datei in dateien:
        print(f"{datei}  {datei.stat().st_size / 1000:.0f} kB  {grund[datei.name] or 'ok'}")
    return 1 if any(grund.values()) else 0


if __name__ == "__main__":
    sys.exit(main())
