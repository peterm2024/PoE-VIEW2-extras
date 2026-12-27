Diese Datei liest Claude Code automatisch. Sie nennt nur, was hier anders ist
als in PoE-VIEW2; dessen `CLAUDE.md` (`../PoE-VIEW2/CLAUDE.md`) gilt auch hier:
Sprache, private Daten, Gegenproben, Farben rechnen.

## Was das ist

Die Extras für PoE-VIEW2, je Modul ein Paket `src/pvx_<key>` mit eigener
Version in `extra.json`. PoE-VIEW2 bleibt schlicht; wer mehr will, legt die
gebaute `.pvx` in dessen Extras-Ordner.

## Regeln

- **Von PoE-VIEW2 nur `poe_view.extras.api`** und die Bibliotheken aus
  `poe_view/extras/contract.py`. Alles andere fehlt in der .exe oder ändert
  sich ohne Warnung. Fehlt etwas in `api.py`: dort ergänzen und
  `API_VERSION` erhöhen, dann hier `"api"` in `extra.json`.
- **Gemeinsamer Code gehört nach PoE-VIEW2**, nie kopiert hierher.
- Titel und Beschreibung stehen in `extra.json` UND in `EXTRA`; ein Test
  vergleicht sie.
- Tests ersetzen Bildschirm-Funktionen an `api`, nicht an ihrer Quelle.
- `tests/conftest.py` übernimmt den Schutz der PoE-VIEW2-Tests (kein Login,
  kein Netz, kein Schreiben in den echten Datenordner).

## Aufrufe

```bash
../PoE-VIEW2/.venv/Scripts/python.exe tools/run_tests.py
../PoE-VIEW2/.venv/Scripts/python.exe tools/build.py
```

Eine andere PoE-VIEW2-Fassung: Umgebungsvariable `POEVIEW2` setzen.

## Release

1. Version in `src/pvx_<key>/extra.json` und Überschrift im
   [CHANGELOG.md](CHANGELOG.md) (`## <Name> <Version> - <Datum>`).
2. Tests gegen das PoE-VIEW2, das die Nutzer haben.
3. `tools/build.py`, die `.pvx` in einer echten PoE-VIEW2-.exe öffnen.
4. Ein Release je Datum mit allen `.pvx`, damit es immer EINE Seite mit den
   aktuellen Dateien gibt.

Warum etwas so gebaut ist: [docs/ARCHITEKTUR.md](docs/ARCHITEKTUR.md).
