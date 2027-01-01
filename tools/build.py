"""Baut aus jedem Paket unter ``src`` eine Datei für den Extras-Ordner:

    ../PoE-VIEW2/.venv/Scripts/python.exe tools/build.py              # alle
    ../PoE-VIEW2/.venv/Scripts/python.exe tools/build.py kingsmarch   # nur eins

Ergebnis: ``dist/<key>.pvx``. Gleicher Inhalt gibt dieselbe Datei, Byte für
Byte: PoE-VIEW2 merkt sich die Prüfsumme und fragt sonst bei jedem Bauen neu.
Danach lädt und öffnet sie das zuletzt veröffentlichte PoE-VIEW2: Ein Modul
muss mit der .exe laufen, die die Nutzer haben.
"""

from __future__ import annotations

import ast
import json
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

from _pfade import POE_VIEW2, ROOT, SHARED, SRC

DIST = ROOT / "dist"
_ZEIT = (2026, 1, 1, 0, 0, 0)


def keys() -> list[str]:
    return sorted(p.name.removeprefix("pvx_") for p in SRC.glob("pvx_*") if p.is_dir())


def shared_parts(key: str) -> set[str]:
    """Was das Modul aus ``src/shared`` importiert."""
    paket, teile = f"pvx_{key}.shared", set()
    for pfad in (SRC / f"pvx_{key}").rglob("*.py"):
        for knoten in ast.walk(ast.parse(pfad.read_text(encoding="utf-8"))):
            if isinstance(knoten, ast.ImportFrom) and knoten.module:
                if knoten.module == paket:
                    teile |= {n.name for n in knoten.names}
                elif knoten.module.startswith(paket + "."):
                    teile.add(knoten.module.removeprefix(paket + "."))
    return teile


def build(key: str, ordner: Path = DIST) -> Path:
    paket = SRC / f"pvx_{key}"
    angaben = json.loads((paket / "extra.json").read_text(encoding="utf-8"))
    if angaben["key"] != key:
        raise SystemExit(f"{paket.name}: key ist {angaben['key']!r}")
    inhalt = {"extra.json": paket / "extra.json", "LICENSE": ROOT / "LICENSE"}
    inhalt |= {p.relative_to(SRC).as_posix(): p for p in sorted(paket.rglob("*.py"))}
    if teile := shared_parts(key):
        inhalt |= {f"pvx_{key}/shared/{t}.py": SHARED / f"{t}.py" for t in sorted({"__init__", *teile})}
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


def released_poe_view2(ordner: Path) -> Path:
    """Das zuletzt veröffentlichte PoE-VIEW2, aus dessen Git geholt."""
    def git(*args: str) -> str:
        return subprocess.run(["git", "-C", str(POE_VIEW2), *args], check=True, text=True,
                              capture_output=True, encoding="utf-8").stdout.strip()
    version = git("describe", "--tags", "--abbrev=0", "--match", "v*")
    git("archive", "--format=zip", "-o", str(ordner / "quelle.zip"), version, "poe_view")
    with zipfile.ZipFile(ordner / "quelle.zip") as archiv:
        archiv.extractall(ordner / version)
    return ordner / version


def check(poe_view2: Path, dateien: list[Path]) -> tuple[bool, str]:
    """Laden und öffnen sie sich dort? Dazu, was dabei ausgegeben wurde."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as daten:
        lauf = subprocess.run(
            [sys.executable, str(Path(__file__).with_name("load_check.py")), str(poe_view2), daten,
             *map(str, dateien)],
            capture_output=True, text=True, encoding="utf-8", timeout=120, check=False)
    return lauf.returncode == 0, lauf.stdout + lauf.stderr


def main() -> int:
    dateien = [build(k) for k in (sys.argv[1:] or keys())]
    for datei in dateien:
        print(f"{datei}  {datei.stat().st_size / 1000:.0f} kB")
    with tempfile.TemporaryDirectory() as temp:
        poe_view2 = released_poe_view2(Path(temp))
        gut, ausgabe = check(poe_view2, dateien)
        print(f"PoE-VIEW2 {poe_view2.name}: {'ok' if gut else ausgabe}")
    return 0 if gut else 1


if __name__ == "__main__":
    sys.exit(main())
