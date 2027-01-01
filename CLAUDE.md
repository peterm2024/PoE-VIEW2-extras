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
  sich ohne Warnung.
- **Jedes Modul läuft mit dem zuletzt veröffentlichten PoE-VIEW2** (Peter: "so wenig
  wie möglich neue PV2 zu veröffentlichen und uns nur auf die PVX konzentrieren").
  `tests/test_modules.py` und `tools/build.py` prüfen es. Fehlt etwas in `api.py`, zuerst
  hier lösen; nur wenn das nicht geht, dort ergänzen, und Peter vorher sagen, dass es
  eine neue .exe kostet.
- **Was mehrere Module brauchen, steht in `src/shared`** und wird beim Bauen in jede
  `.pvx` gepackt, die es benutzt (§4.106). Importiert wird es als
  `pvx_<key>.shared`, nie kopiert und nie aus einem anderen Modul. Ändert sich dort
  etwas, steigt die Version aller Module, die es benutzen.
- **Der Pfad einer Datei, die zu einem Konto gehört, kommt aus
  `api.account_file`**, nie selbst gebaut: Die Dateien ziehen später in
  Ordner je Konto um (PoE-VIEW2 ARCHITEKTUR §4.90).
- Ein Fenster ruft am Ende seines Aufbaus **`api.remember_window(self,
  "extras/<key>")`**, sonst merkt es sich Größe und Lage nicht
  (PoE-VIEW2 ARCHITEKTUR §4.91).
- Titel und Beschreibung stehen in `extra.json` UND in `EXTRA`; ein Test
  vergleicht sie.
- **Die README beschreibt nur, was schon veröffentlicht ist.** Texte zu Neuem
  sammelt [docs/README-naechstes-release.md](docs/README-naechstes-release.md).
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
2. Alle Tests auch gegen das PoE-VIEW2, das die Nutzer haben (`POEVIEW2` auf eine
   Arbeitskopie seines Tags).
3. Hat sich ein Fenster sichtbar geändert: `tools/make_screenshots.py`
   (erfundene Daten; nie von Hand aufnehmen). Die Texte aus
   `docs/README-naechstes-release.md` in die README, dann diese gegen den
   Changelog lesen.
4. `tools/build.py`, die `.pvx` in einer echten PoE-VIEW2-.exe öffnen.
5. Ein Release je Datum (Tag `2026-12-27`, ein zweites am selben Tag
   `2026-12-27-2`) mit ALLEN `.pvx`, auch den
   unveränderten: So stehen auf der neuesten Seite immer alle aktuellen
   Dateien. Text auf Englisch.
6. Den Tag auf den Commit mit den neuen Versionen setzen: PoE-VIEW2 liest am
   Tag des neuesten Releases `src/pvx_<key>/extra.json` und zeigt danach den
   Update-Hinweis (dort ARCHITEKTUR §4.57). Darum bleibt auch der Ort.

Warum etwas so gebaut ist: [docs/ARCHITEKTUR.md](docs/ARCHITEKTUR.md).
