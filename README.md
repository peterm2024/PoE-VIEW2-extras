# PoE-VIEW2-extras

Optional extras for [PoE-VIEW2](https://github.com/peterm2024/PoE-VIEW2), a
desktop viewer for your Path of Exile characters and stash tabs. Take the ones
you want, PoE-VIEW2 works without any of them.

| Extra | |
|---|---|
| 🧭 [Atlas](#-atlas) | your atlas as a picture |
| 🎯 [Bucket list](#-bucket-list) | what you want to do in this league, to tick off |
| 📜 [Client log](#-client-log) | the game's log as a searchable table |
| ⛏ [Delve](#-delve) | your trips node by node, the best depth for your level, a map of your mine |
| 🪙 [Gold](#-gold) | your gold over the season as a graph |
| ⚓ [Kingsmarch](#-kingsmarch) | dust per unique, which workers are worth their wage, orders for your ships |
| 🏆 [Lab](#-lab) | your best times, shown when Izaro falls |

*All pictures show made-up demo data.*

## Installation

You need PoE-VIEW2 v0.37.0 or newer.

1. Download the `.pvx` files you want from the
   [releases page](https://github.com/peterm2024/PoE-VIEW2-extras/releases).
2. In PoE-VIEW2: *Settings → Extras → Open extras folder*. Put them there.
3. Restart PoE-VIEW2 and answer its question with *Yes*.

You find them in the **🧰 Extras** menu, and each has its own chapter in
**❓ Help** with all the details. To update one, replace the file. To remove one,
delete it while PoE-VIEW2 is closed; what it recorded stays.

An extra is a program and can do anything on your PC that you can. Only load
files from a source you trust.

If you like, Atlas, Delve, Kingsmarch and Lab open their window when you enter
their area, Atlas at your first map (*Settings → Extras*, off by default). This and most of what they do needs
zone tracking to be switched on in PoE-VIEW2 (*Settings → Zone Refresh*).

## 🧭 Atlas

![The atlas as a picture](docs/screenshots/atlas.png)

- Green maps with a golden rim are done, bonus included. Yellow ones you
  entered without it, hollow ones are open. Diamonds are unique maps, guardians, bosses and league
  areas.
- A red ring marks the map you are running.
- Small signs show maps with Sulphite, a Smuggler's Cache, a possible Forbidden
  Tome or a Pantheon boss.
- Search by name, tier or content ("Sulphite"), the other maps fade.
- Hover a map for visits, deaths, average time and XP per hour.
- Right-click saves the whole atlas as a picture.
- Earlier leagues are kept.

Map positions come from [poedb.tw](https://poedb.tw/us/Atlas_of_Worlds),
Pantheon souls from [poewiki.net](https://www.poewiki.net/wiki/The_Pantheon).

## 🎯 Bucket list

![Goals with sub-goals, colours and a note](docs/screenshots/bucket-list.png)

- Goals and sub-goals to tick off; drag them into the order you want.
- A colour and a note for each goal.
- Paste lists you already have as text.
- Every league has its own list. A new league can start with an old one, all
  goals open again.

## 📜 Client log

![The game log, each type of line in its own colour](docs/screenshots/client-log.png)

- `Client.txt` as a table, newest line first: zones, deaths, level-ups, trades,
  whispers, NPC lines and more.
- Show or hide each type. The search jumps from hit to hit.
- Follows the game live. Reads only, stores nothing.

## ⛏ Delve

![The Delve window](docs/screenshots/delve.png)

- One line per node with depth, time, kills, Azurite, Sulphite and XP.
- Graphs, for example XP per hour by depth, and the depth that should pay best
  at your level.
- A map of your mine that grows with every node you click.
- Right-click saves graph and map as a picture.

**The ring** (experimental) reads what the game writes down nowhere else. Hold
the hotkey (the key left of 1, unless you choose another) over the next node and
double-click it. One press takes one picture,
from which PoE-VIEW2 reads the node, your Sulphite, Azurite, flares and
dynamite. If your supplies are short for the trip, the ring turns red and holds
the click back.

XP is only recorded while this extra is loaded. It cannot be filled in later.

## 🪙 Gold

![Gold over the season](docs/screenshots/gold.png)

- Open your inventory in the game as always. PoE-VIEW2 reads your gold and adds
  it to the graph. The more often you do it, the more exact it gets.
- Open the Kingsmarch map with its key, and the gold in its treasury is added too.
  The blue part of the graph is what lies there.
- The dotted line shows your wages until all work is complete or the treasury is empty.
- Zoom with the mouse wheel, from the whole season down to an hour.
- Nothing to set up: PoE-VIEW2 knows both keys from the game's settings.
- It works while PoE-VIEW2 runs, the window can stay closed.
- The graph spans the whole season. Earlier leagues are kept.
- Tried at 2560×1440 and 1920×1080. In much smaller windows it often finds no number.
- Right-click saves it as a picture.

## ⚓ Kingsmarch

**Dust.** Your uniques with their dust, price and dust per chaos, most dust
per chaos first.

![Uniques with dust and price](docs/screenshots/kingsmarch-dust.png)

**Workers.** Press the hotkey (the key left of 1, unless you choose another) in
Raulf's Recruitment window, at a station or in the harbour. Notes appear beside
the workers: what each is best at, what the same work costs with them, who is too
expensive to keep.

There is no ready-made price list. PoE-VIEW2 learns what workers cost from every
list you read, so the picture builds up slowly: the more offers and workers of your
own it has seen, the better its advice.

![Your workers with wage and output](docs/screenshots/kingsmarch-workers.png)

**Shipping.** Build your own cheat sheet. Send your ships from port to port:
PoE-VIEW2 works out what each port trades for your goods and puts it into one
table. It stays from season to season, until you decide to start a new one.

1. In PoE-VIEW2, pick one of the three orders. In the game, load a ship with the
   goods and the amount it names, and send it to that port.
2. With the harbour window still open in the game, press the hotkey. PoE-VIEW2
   notes the port, the cargo and the time, and tells you when the ship is back.
3. Click *Rewards taken* in PoE-VIEW2. In the game, take everything from the ship
   into your inventory, then type `/hideout` and `/kingsmarch` in the chat.
4. PoE-VIEW2 lists what is new in your inventory. Remove what did not come from
   the ship and confirm. The result is now in your cheat sheet, and a second
   voyage makes it certain.

![Orders, ships at sea and the map of what is known so far](docs/screenshots/kingsmarch-shipping.png)

**Maps.** What a map costs in wages, which crew did it best, and what the maps
brought.

![Costs and rewards per tier and crew](docs/screenshots/kingsmarch-maps.png)

Dust values come from [poedb.tw](https://poedb.tw/us/Kingsmarch).

## 🏆 Lab

![The best times after a run](docs/screenshots/lab-board.png)

- When Izaro falls: your time, your last ten runs and your three fastest.
- After every chamber: your time against your best there.
- An optional stopwatch.
- Runs from before you installed it are already in the list, as far as
  `Client.txt` goes back.

## Reading the screen

The hotkeys in Delve and Kingsmarch and, with Gold, your keys for the inventory
and the Kingsmarch map and clicks on ADD and REMOVE there, take one picture of the
game per press, as GGG's rules allow, and read it on your computer. It is never
sent anywhere.
Pictures that could not be read completely are kept in PoE-VIEW2's log folder,
the last 20 of them.

So far this has only been tried at 2560×1440, Gold also at 1920×1080, with the
English client in windowed fullscreen mode. If it reads something wrong for you,
please open an issue.

## Development

Put this repository next to PoE-VIEW2, or point the environment variable
`POEVIEW2` to it, and use its Python environment:

```bash
../PoE-VIEW2/.venv/Scripts/python.exe tools/run_tests.py
../PoE-VIEW2/.venv/Scripts/python.exe tools/build.py              # dist/*.pvx
../PoE-VIEW2/.venv/Scripts/python.exe tools/make_screenshots.py
```

A `.pvx` file is a ZIP with `extra.json` and one Python package `pvx_<key>`. An
extra may only use `poe_view/extras/api.py` and the libraries listed in
`poe_view/extras/contract.py`.

## License

[MIT](LICENSE). This product isn't affiliated with or endorsed by **Grinding
Gear Games** in any way.
