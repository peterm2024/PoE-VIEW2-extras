# PoE-VIEW2-extras

Optional extras for [PoE-VIEW2](https://github.com/peterm2024/PoE-VIEW2), a
desktop viewer for your Path of Exile characters and stash tabs. PoE-VIEW2
works without any of them; pick the ones you want.

| Extra | What it does |
|---|---|
| 🧭 [**Atlas**](#-atlas) | your atlas as a picture: done, entered, still open |
| 📜 [**Client log**](#-client-log) | the game's `Client.txt` as a searchable table |
| ⛏ [**Delve**](#-delve) | your trips into the Azurite Mine node by node, the best depth for your level, and a map of your mine |
| ⚓ [**Kingsmarch**](#-kingsmarch) | dust values of your uniques, which workers are worth their wage, and orders for your ships |
| 🏆 [**Lab**](#-lab) | your Labyrinth best times when Izaro falls, chamber times and a stopwatch |

Client log, Delve and Lab were part of PoE-VIEW2 up to v0.35.0. What they
recorded there is still used.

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

Delve, Kingsmarch and Lab can open their window by themselves when you enter
the Azurite Mine, Kingsmarch or the Aspirants' Plaza: tick it under
**Settings → Extras** (off by default, needs the zone watcher). The game keeps
the keyboard and mouse. If the window would cover the game, it only appears in
the taskbar. Close it yourself and it stays closed until you have played
somewhere else.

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

## ⛏ Delve

![The Delve window with one line per node, a depth graph and the mini map of the mine](docs/screenshots/delve.png)

Built to find the depth that pays best for your character: easy enough to
clear without dying, deep enough for good experience.

**One line per node** of your trips into the Azurite Mine in the league you
are playing (every league has its own mine; earlier leagues stay selectable
under *League*, mini map included): depth, monster level, time, kills, the
Azurite it brought, XP, XP per hour and Sulphite. A symbol in front of a node
says what its name gives away: ♛ city boss, ⚔ boss, ◆ Azurite, ✦ fossils;
hover for the boss. "All events" shows the raw data instead: areas loaded,
deaths, vendor stops, `/kills` and XP. Earlier trips come from `Client.txt`;
XP is recorded while PoE-VIEW2 is running with this extra switched on, whether
the window is open or not.

**Tiles** at the top sum up the trip: time in the mine, XP per hour, Sulphite
spent, deaths and the best depth for your level, next to your last read stock
of flares and dynamite (yellow when not full, red below half).

**Graphs**: the depth of every node against the range that paid best at your
level back then (experience per monster after the level penalty, against its
life — it does not know your build), XP per hour by depth from your own nodes,
and more: XP per hour, XP per Sulphite, kills and minutes per node, areas per
hour, depth per hour. CSV export included.

**The ring** (experimental): hold a key of your choice over a node on the
Subterranean Chart and double-click it. Pressing the key takes one picture of
the game and reads your Sulphite, Azurite, flares, dynamite, the node's name,
depth and cost and the paths you have walked; a tick or a cross right of the
ring shows at once whether your flares and dynamite are enough for that node.
The first click records the node, the second starts the delve. With flares or
dynamite short for the trip the ring turns red and holds the second click back
— how much may be missing depends on how long the trip is, worked out from the
node's cost and depth (short: two flares and one dynamite, medium: one of
each, long: nothing). One key press is one picture, as GGG's rules allow; the
picture never leaves your computer. So far tried at 2560×1440 with the English
game client only. A small reminder of the key appears in the mine's camp and
stays until you use it; switch it off under *Settings → Extras*.

**Mini map** at the right edge: your own mine, grown from the ring's pictures,
with depth and monster level; the greener the ground, the more experience that
depth promises at your level. Drag to move the view, use the mouse wheel to
zoom, double-click to return to the node you last clicked; arrows at the top
show where more paths are out of view. Each league's mine is its own file; to start one
over, close PoE-VIEW2 and delete `delve-map-<account>-<league>.json` in the
data folder.

Without the ring, type your Sulphite and depth under **Add reading…**: two
readings in one trip show how much XP each Sulphite brought.

Right-click the graph or the mini map to **save it as a picture** (PNG, in
Documents\PoE-VIEW2 unless you pick another folder); the mini map is always
saved as a whole.

The numbers in a node's tooltip are read twice: with the text recognition
built into Windows, and by comparison with small digit shapes. Pictures that
could not be read completely are kept in PoE-VIEW2's log folder, the last 20
of them, so a reading error can be traced.

Trips, maps and settings from PoE-VIEW2 v0.35.0 or older carry over. XP is the
one thing that cannot be filled in later: it is only recorded while this extra
is loaded.

## ⚓ Kingsmarch

### Dust from uniques

![Uniques with their dust, price and dust per chaos, the cheapest dust on top](docs/screenshots/kingsmarch-dust.png)

Shows how much Thaumaturgic Dust your uniques give when Rog disenchants
them, one line per unique of the league you are playing in, or of another
one chosen at the top of the window (it counts for all tabs) — loaded stash tabs and character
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
of a station and in the crew list of the harbour the same key marks in green
who belongs there. Each note
repeats the wage it read and, for miners, smelters and farmers, says how
much they make per hour and what 1,000 bars, ore or crops cost in wages.
Workers without work cost nothing, so your own get an order per job: who
does the same work for the least gold comes first, and whoever is clearly
dearer should stay idle (💤). On a ship and on a map the ranks of
everyone who goes add up, so sailors and mappers are compared by gold per rank;
add them in that order until the game's risk bar suits you. Whoever could be replaced by a cheaper one of
yours in every job they have is marked 🚪 *release: too costly*, once all
your workers have been read. For a new worker it says how much gold they save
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

### Shipping

![Three orders, two ships at sea and the map of what has been found out so far](docs/screenshots/kingsmarch-shipping.png)

A small game: what does each of the six ports give for each of your goods?
PoE-VIEW2 does not tell you. It gives you orders, you send the ships, and a
map fills in with what you find. (The finds in the picture are made up.) Pick
one of three orders, load the ship as it says and send it off. When it is
back, press *Rewards taken*, take everything into your inventory and leave
Kingsmarch, quickest with `/hideout` and back with `/kingsmarch`: PoE-VIEW2
compares your inventory before and after the visit, and you confirm what came
from the ship. If it is more than you can carry, go several times, every trip
is added until you confirm. Take one ship after the other, or their rewards
mix. The same goes for the rewards of a map device: take them on a trip of
their own and press *Not from a ship*. What you take before a ship can be back
is left out by itself. One voyage makes a field suspected, a
second one certain. Ordinary shipments count too, and *I need* looks up the
way to anything you have already found.

The orders can name amounts from your own stock: open *Shipment* of a ship in
the harbour and press the key from the *Recruits* tab. Each order gets its own
share, and a note beside the game's window says what goes where.

Once your ships are at sea, press the same key in the harbour: PoE-VIEW2 reads
where each one is going, what it carries and how long it takes, and enters the
voyages by itself. When a ship is back, you hear a sound and see a note on top
of the game, even with this window closed. A checkbox switches that off.
If other ships are in the harbour, a note says what to load on them.
Without the key, press *Sent* instead.

The same key works at a map device. Press it once in the device's workers
window, then point at a map: a note says how much gold in wages the map costs,
and which crew did it best so far. A lost worker counts as 2,500 gold, so a
cheap crew that gets itself killed does not win. While a map is running, press the key to
be told when the maps are done.

![What each crew costs per map and what the maps brought](docs/screenshots/kingsmarch-maps.png)

The *Maps* tab keeps the score (the numbers in the picture are made up). Take the rewards into your inventory and leave
Kingsmarch, as with a ship: they show up in the tab, one click adds them. For
every tier and crew you then see what the maps cost and what they brought, up to
chaos per 1,000 gold.

Ports pay a bonus on goods they want. Point at a port in the harbour and press
the key from the *Recruits* tab: PoE-VIEW2 reads what it wants, and the orders and the map
mark it with ⭐ and the bonus. The words are read by the text recognition built
into Windows, on your computer; so far this has been tried on pictures at
2560×1440 only.

This is new. The first voyages worked in the game, from the order to the
rewards.

It needs PoE-VIEW2 running and logged in, with the Client.txt set. What you
learn stays when a league ends; Ruthless keeps its own logbook.

## 🏆 Lab

![The Labyrinth best-times window after a Merciless run, placed second of thirteen](docs/screenshots/lab-board.png)

When Izaro falls, a window in the top left corner of the game shows your time,
your last 10 runs and your three fastest for that difficulty, with the time of
day in large print — these runs go by fast. Read from the game's own
`Client.txt`, so your earlier runs are already in it; **🧰 Extras → 🏆 Lab**
opens the list at any time, and an open list follows each run. An optional stopwatch shows the running time
during a run (*Settings → Extras*). Moving on to the next chamber briefly
shows how long the last one took against your best in that chamber.

The list, the chamber times and the stopwatch each have their own tick under
*Settings → Extras*. The best times you collected with PoE-VIEW2 v0.35.0 or
older are still there.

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
