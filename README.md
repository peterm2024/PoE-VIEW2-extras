# PoE-VIEW2-extras

Optional extras for [PoE-VIEW2](https://github.com/peterm2024/PoE-VIEW2), a
desktop viewer for your Path of Exile characters and stash tabs. PoE-VIEW2
works without any of them; pick the ones you want.

| Extra | What it does |
|---|---|
| 🧭 [**Atlas**](#-atlas) | your atlas as a picture: done, entered, still open |
| 📜 [**Client log**](#-client-log) | the game's `Client.txt` as a searchable table |
| ⚓ [**Kingsmarch**](#-kingsmarch) | dust values of your uniques, and which workers are worth their wage |

*All pictures here show invented demo data, not a real account.*

## Installation

They need PoE-VIEW2 v0.36.0 or newer.

1. Download the `.pvx` files you want from the
   [releases page](https://github.com/peterm2024/PoE-VIEW2-extras/releases).
2. In PoE-VIEW2 click **Settings → Extras → Open extras folder** and put the
   files there.
3. Restart PoE-VIEW2 and answer its question with *Yes*.

The extra is now in the **🧰 Extras** menu and brings its own chapter in
**Help**. To update one, replace its file; PoE-VIEW2 asks again. To remove
one, delete its file while PoE-VIEW2 is closed. What it collected stays in
PoE-VIEW2's data folder.

An extra is a program and can do everything on your PC that you can. Only load
files from a source you trust. PoE-VIEW2 never downloads extras by itself.

## 🧭 Atlas

![The atlas as a picture: green maps are done, yellow ones entered without a point, hollow ones open](docs/screenshots/atlas.png)

Your atlas as a picture — every map
at its place with the lines between them and its tier, green when it
gave you an atlas point, yellow when you entered it without one, hollow
when it is still open, with the count above ("Atlas 64/100"). The
unique maps, guardians, bosses and league areas are drawn too, as
diamonds, filled once you entered them this season. Hover a map for
its visits, deaths, average time and XP per hour; mouse wheel zooms,
dragging moves, right-click saves the whole atlas as a picture 4000
pixels wide, whatever the window shows. Every league keeps its
own atlas, earlier ones included: each atlas point is stored with the
league it came in, so it survives the game truncating `Client.txt` and
the end of the season. Map positions and lines come from the atlas
page of [poedb.tw](https://poedb.tw/us/Atlas_of_Worlds), written into
the extra once per season (the picture there is not used).

## ⚓ Kingsmarch

### Dust from uniques

![Uniques with their dust, price and dust per chaos, the cheapest dust on top](docs/screenshots/kingsmarch-dust.png)

Shows how much Thaumaturgic Dust your uniques give when Rog disenchants
them, one line per unique of the league you are playing in, or of another
one chosen from the list above the table — loaded stash tabs and character
inventories, not what a character wears — with item level, quality, dust,
price, dust per chaos, dust per inventory slot, how many copies you have and
where it lies. The cheapest dust is on top; every column sorts and filters
(`<=5` under *Value*). Select rows to add up their dust, price and slots
(Rog's window holds 120). Legacy versions are marked: the price shown is
that of the current version, and disenchanting cannot be undone. Right-click
copies the search text for the game's stash search. Item level, quality,
influences and corrupted implicits are counted in. Magic and rare items are
not in this window; their dust is in the *Dust* column of PoE-VIEW2's item
table. The value per unique comes from
[poedb.tw](https://poedb.tw/us/Kingsmarch), written into PoE-VIEW2 once per
season.

### Workers

![Your workers with wage, output, gold per 1,000 bars and who should work first](docs/screenshots/kingsmarch-workers.png)

The *Recruits* tab tells you which of Raulf's workers are worth their
wage. Open his Recruitment window and press the key (`^` unless you
choose another): PoE-VIEW2 takes one picture, reads his list and your own
workers beside it, and writes
next to each worker what they are best used for and what the same amount
of work costs with them, a higher rank counted as more work. Choose a
minimum rank per job, or that you do not need it. In the *Workers* window
of a station the same key marks in green who belongs there. Each note
repeats the wage it read and, for miners, smelters and farmers, says how
much they make per hour and what 1,000 bars, ore or crops cost in wages.
Workers without work cost nothing, so your own get an order per job: who
does the same work for the least gold comes first, and whoever is clearly
dearer should stay idle. For a new worker it says how much gold they save
against your cheapest and after how many hours of work the cost of hiring
is back. The *Your workers* tab lists everyone you have hired, as far
as you have read them, with wage, output and where they were last seen;
whoever left disappears once the rest of the list has been read again.
Every worker read is remembered per league; from the sixth with the same job on you see how
many were more expensive, and as long as you have nobody for that job, the
cheapest quarter gets a green frame. The
notes disappear with your next click. The game must run in windowed or
windowed-fullscreen mode; so far this has been tried at
2560×1440 only.

Reading the workers takes one picture of the game per key press, and only
compares it with small stored shapes on your computer. The picture is never
sent anywhere. Pictures that could not be read completely, and those showing
rank V, which has rarely been seen so far, are kept in PoE-VIEW2's log folder,
the last 20 of them, so a reading error can be traced.

## 📜 Client log

![The game log as a table, each type of line in its own colour](docs/screenshots/client-log.png)

Path of Exile's
`Client.txt` as one table, newest line first — zone changes, deaths,
level-ups, /kills, atlas points, trades, whispers, NPC lines and
system messages, each in its own colour. Tick boxes show and hide each
type (technical lines start hidden); the search jumps to the newest
matching line, Enter to the next older one, Shift+Enter back. It
follows the file live without moving what you are reading. It only
reads; nothing from the log is stored.

## Development

Put this repository next to PoE-VIEW2 (`../PoE-VIEW2`) or point the
environment variable `POEVIEW2` to it, and use its Python environment:

```bash
../PoE-VIEW2/.venv/Scripts/python.exe tools/run_tests.py   # all tests
../PoE-VIEW2/.venv/Scripts/python.exe tools/build.py       # dist/*.pvx
../PoE-VIEW2/.venv/Scripts/python.exe tools/make_screenshots.py
```

A `.pvx` file is a ZIP with `extra.json` and one Python package
`pvx_<key>`. An extra may only use what `poe_view/extras/api.py` offers, plus
the libraries listed in `poe_view/extras/contract.py`; a test checks that.

## License

[MIT](LICENSE)

## Disclaimer

This product isn't affiliated with or endorsed by **Grinding Gear Games** in
any way.
