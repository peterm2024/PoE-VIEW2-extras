"""Was für jedes Modul gilt: Es benutzt nur die Schnittstelle von PoE-VIEW2,
und die gebaute Datei lädt und öffnet sich dort."""

from __future__ import annotations

import ast
import importlib
import json
import pkgutil
import re
import zipfile
from pathlib import Path

import build
import pytest
from _pfade import POE_VIEW2, SHARED, SRC

from poe_view import config
from poe_view.extras import Extra, api, contract
from poe_view.services import extra_updates

# Beim Sammeln, bevor die Fixture den Datenordner umbiegt (wie in PoE-VIEW2,
# tests/test_isolation.py).
_ECHT = config.APP_DATA_DIR
_ALLE = [importlib.import_module(m.name) for k in build.keys()
         for m in [*pkgutil.iter_modules([str(SRC)]),
                   *pkgutil.walk_packages([str(SRC / f"pvx_{k}")], f"pvx_{k}.")]]
_ALLE += [importlib.import_module(f"pvx_{k}.shared.{t}") for k in build.keys() for t in build.shared_parts(k)]
_DATEIEN = sorted(SRC.rglob("*.py"))
_ERLAUBT = {*contract.STDLIB, *contract.QT, "__future__"}


def _verstoesse(key: str, pfad: Path, namen=tuple(api.__all__)) -> list[str]:
    raus = []
    for knoten in ast.walk(ast.parse(pfad.read_text(encoding="utf-8"))):
        if isinstance(knoten, ast.Import):
            importe = [(n.name, None) for n in knoten.names]
        elif isinstance(knoten, ast.ImportFrom):
            importe = [("." * knoten.level + (knoten.module or ""), n.name) for n in knoten.names]
        else:
            if (isinstance(knoten, ast.Attribute) and isinstance(knoten.value, ast.Name)
                    and knoten.value.id == "api" and knoten.attr not in namen):
                raus.append(f"{pfad.name}: api.{knoten.attr}")
            continue
        raus += [f"{pfad.name}: {quelle} {name or ''}" for quelle, name in importe
                 if not (quelle in _ERLAUBT or quelle.split(".")[0] == f"pvx_{key}"
                         or (quelle, name) == ("poe_view.extras", "api")
                         or quelle == "poe_view.extras.api" and name in namen)]
    return raus


def test_there_are_modules() -> None:
    assert {"atlas", "bucket_list", "client_log", "delve", "gold", "kingsmarch", "lab"} <= set(build.keys())


@pytest.mark.parametrize("key", build.keys())
def test_a_module_uses_only_what_poe_view2_promises(key) -> None:
    """Alles andere kann sich mit jeder Version ändern oder fehlt in der .exe."""
    assert [v for p in (SRC / f"pvx_{key}").rglob("*.py") for v in _verstoesse(key, p)] == []


@pytest.mark.parametrize("key", build.keys())
def test_the_manifest_says_the_same_as_the_module(key) -> None:
    angaben = json.loads((SRC / f"pvx_{key}" / "extra.json").read_text(encoding="utf-8"))
    extra = importlib.import_module(f"pvx_{key}").EXTRA
    assert isinstance(extra, Extra)
    assert (extra.key, extra.title, extra.description) == (
        angaben["key"], angaben["title"], angaben["description"]) and extra.key == key
    assert extra.help_html.strip().startswith(f"<h3>{extra.title}</h3>")
    assert len(angaben["description"]) <= 300                   # mehr zeigt PoE-VIEW2 nicht
    name = extra.title.split(" ", 1)[1]
    changelog = (SRC.parent / "CHANGELOG.md").read_text(encoding="utf-8")
    assert re.search(rf"^## {name} {re.escape(angaben['version'])} - ", changelog, re.M)


@pytest.mark.parametrize("key", build.keys())
def test_poe_view2_finds_the_version_for_its_update_notice(key) -> None:
    """Es liest die Datei am Tag des neuesten Releases von GitHub."""
    angaben = json.loads((SRC.parent / extra_updates.MANIFEST_PATH.format(key=key))
                         .read_text(encoding="utf-8"))
    assert angaben["page"] == extra_updates.PAGE
    assert re.fullmatch(r"\d+(\.\d+){1,2}", angaben["version"])


def test_no_module_holds_a_path_into_the_real_data_folder() -> None:
    assert config.APP_DATA_DIR != _ECHT
    assert [f"{m.__name__}.{n}" for m in _ALLE for n, w in vars(m).items()
            if isinstance(w, Path) and (w == _ECHT or _ECHT in w.parents)] == []


def test_building_twice_gives_the_same_file(tmp_path) -> None:
    """Sonst fragte PoE-VIEW2 nach jedem Bauen neu, ob es laden soll."""
    for key in build.keys():
        assert (build.build(key, tmp_path / "a").read_bytes()
                == build.build(key, tmp_path / "b").read_bytes())


@pytest.fixture(scope="module")
def released(tmp_path_factory) -> Path:
    return build.released_poe_view2(tmp_path_factory.mktemp("pv"))


@pytest.mark.parametrize("fassung", ["here", "released"])
def test_poe_view2_loads_and_opens_the_built_files(tmp_path, released, fassung) -> None:
    """Auch das veröffentlichte: Ein Modul darf keine neue .exe brauchen."""
    dateien = [build.build(key, tmp_path) for key in build.keys()]
    gut, ausgabe = build.check(POE_VIEW2 if fassung == "here" else released, dateien)
    assert gut, ausgabe
    assert [z for z in ausgabe.split("\n") if z.startswith("ok")] == [f"ok {k}" for k in build.keys()]


def test_the_released_poe_view2_has_everything_the_modules_use(released) -> None:
    """Das Öffnen allein findet nicht, was erst beim Lesen eines Bilds gebraucht wird."""
    baum = ast.parse((released / "poe_view/extras/api.py").read_text(encoding="utf-8"))
    namen = next(ast.literal_eval(k.value) for k in baum.body
                 if isinstance(k, ast.Assign) and k.targets[0].id == "__all__")
    assert [v for p in _DATEIEN for v in _verstoesse(p.relative_to(SRC).parts[0].removeprefix("pvx_"), p, namen)] == []


def test_a_file_brings_the_shared_parts_it_uses_and_no_others(tmp_path) -> None:
    def teile(key: str) -> set[str]:
        with zipfile.ZipFile(build.build(key, tmp_path)) as archiv:
            return {n.rsplit("/", 1)[1] for n in archiv.namelist() if "/shared/" in n}
    assert teile("lab") == set()
    assert teile("gold") == {"__init__.py", "number_reading.py"}
    assert teile("bucket_list") == {"__init__.py", "league_file.py", "league_choice.py"}


def test_shared_parts_do_not_use_each_other() -> None:
    """Sonst müsste ``build.shared_parts`` auch in ihnen nachsehen."""
    assert [v for p in SHARED.glob("*.py") for v in _verstoesse("shared", p)] == []
