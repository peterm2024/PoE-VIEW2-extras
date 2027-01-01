"""Das Kapitel im Hilfe-Fenster von PoE-VIEW2 (englisch)."""

HELP = """
<h3>⚓ Kingsmarch</h3>
<p><b>Extras → ⚓ Kingsmarch</b> lists the uniques of the league you are
playing in with the Thaumaturgic Dust they give when Rog disenchants
them, next to their price; the most dust per chaos is on top. Another league can
be chosen at the top, for all tabs. Only loaded stash
tabs and character inventories count, and nothing a character wears. Every
column sorts and filters. Select rows to see their dust, price and slots
added up — Rog's window holds 120. <i>(legacy)</i> marks old versions: they
can be worth more than the price shown. Right-click copies the search text
for the game's stash search.</p>
<p>Its <b>Recruits</b> tab helps you hire: open Raulf's Recruitment window in
Kingsmarch and press the key (<b>^</b> unless you choose another one).
PoE-VIEW2 takes one picture and writes next to each worker, on offer or
already yours, what they are best
used for and what a <i>work-hour</i> costs with them — the work a rank I
worker does in one hour. There is no ready-made price list: PoE-VIEW2 remembers
every worker it reads, so what they usually cost only shows bit by bit, and the advice
gets better with every new offer you read. From
the sixth worker with the same job on it also says how many were more
expensive; as long as you have nobody for that job yourself, the cheapest
quarter gets a green frame. Your own list shows seven at a time: scroll and press the key again.
The key also works in the <b>Workers</b> window of a station on the Kingsmarch
map: green marks who belongs there, the others show what they are better at.
Every note repeats the wage as PoE-VIEW2 read it. For miners, smelters and
farmers it adds what they make per hour and what 1,000 bars, ore or crops
cost in wages (<i>gold/1k</i>). A higher rank only gets the same work done
sooner, and idle workers cost nothing. So your own are put in order: <i>use
first</i> is whoever does the same work for the least gold. Take as many as you like in
that order, more of them are just faster. Whoever costs you a third more than your cheapest
is <i>too costly</i> for this job, and if another of their jobs suits them, it is named.
At the mine and the smelter a note below the list adds what all the ore there still costs in
wages and how long it takes, as it is and with your idle ✅ workers added. It needs the
<i>Town Resources</i> on the left, so open the station from the Kingsmarch map. The key also works for the crew list in the <b>harbour</b>. On a ship and on a map the ranks of everyone who goes add up,
so sailors and mappers are compared by <i>gold per rank</i>: the six cheapest belong there,
everyone after them is <i>spare</i>. Whoever is <i>too costly</i> does not belong there,
whatever their rank. You need not take all six: add sailors in the order of the
notes until the game's risk bar suits you. Everyone aboard costs their wage for
the whole voyage, and the game says that risk does not change the chance of
losing crew. Workers with <i>no rank in Shipping</i> can go too: they lower the
risk less than a sailor, but an empty ship is worse. <b>🚪 Release: too costly</b> means that for <i>every</i> job
of theirs another of your own takes a third less for the same work. Releasing cannot be undone, so the note only appears once
as many workers are read as Kingsmarch says you have. Scroll your list at Raulf's, at a
station or in the harbour with the mouse wheel and the notes move along, for every row read since your last click.
Check that the wage in the note is the one next to it; pressing the key again puts them right.
The bar in a note goes from cheap to dear: the line is this worker, ▼ your cheapest for
the same work, and from the red part on they are too dear. A new worker is measured against your cheapest: <i>saves 38/h, cost
back after 14 h</i> counts hours of work, and up to 24 the frame is green. A new
sailor or mapper is measured against the last of your six; with fewer than six
<i>crew has room</i>, unless your cheapest costs a third less per rank.
A <b>dark green</b> frame (👌) means: this one saves you nothing
worth waiting for, but is not clearly dearer than your own. Fine if you need one more.
A <b>red</b> frame (❌) means: in every job they have, one of yours is clearly
cheaper. A waste of gold, better roll again.
The tab lists Raulf's last offers with the same verdicts, best first. The bar is the
same as in the notes. The table below shows the lowest wage he has asked for
per job and rank; the rank that gives you most for your gold is green.
All your own workers read this way are listed in the tab <b>Your workers</b>,
with the same bar: ▼ is your cheapest for the same work.
To fill it, untick <i>Show Idle Only</i> in Raulf's window and press the key
once per page. PoE-VIEW2 compares the number the game shows above the list:
as soon as that many have been read within 15 minutes, the others count as gone.
After you release or hire someone, read the whole list once more.
The notes disappear with your
next click or when you press Esc. In Kingsmarch the key belongs to this window, everywhere else to
the Delve ring.</p>
<p>The tab <b>Shipping</b> is your own cheat sheet. Send your ships from port to
port: PoE-VIEW2 works out what each of the six trades for your goods and puts it
into one table. Everything in it comes from your own voyages, and the orders name
the ones still missing. Pick an order you have the goods for, load your ship in the harbour as it says, without dust, and send it
off. When the ship is back, press <i>Rewards taken</i>, take
everything into your inventory and leave Kingsmarch. The game reports your
inventory when you change the zone, so PoE-VIEW2 can compare it with the one
you came with and shows what is new: click away what did not come from the
ship and confirm. The quickest way is typing <i>/hideout</i> in the chat and
then <i>/kingsmarch</i>. If the ship brought more than you can carry, go
several times: every trip is added until you confirm. Take one ship after the
other, or their rewards mix. The rewards of a map device need a trip of their
own as well: press <i>Not from a ship</i> for those. What you take before a
ship can be back is left out by itself. For this
PoE-VIEW2 has to be running and logged in, with the Client.txt set; otherwise
<i>Add</i> lets you pick the kinds by hand.</p>
<p>PoE-VIEW2 can read your stock: open <i>Shipment</i> of a ship in the harbour
and press the same key as for the workers. From then on the orders prefer what
you have, name the amounts, and a note beside the game's window repeats them.
Each order has its own share, so you can load all three. If one good is not
enough for a ship, others fill it up.</p>
<p>Once your ships are at sea, press the key in the harbour again. PoE-VIEW2 reads
the port, the cargo and the remaining time of each ship and enters the voyages by
itself; press it as often as you like, each voyage is entered once. When a ship is
back, you hear a sound and see a note on top of the game, even with this window
closed, as long as PoE-VIEW2 is running. <i>Tell me when a ship is back or the maps are done</i>
switches that off. If a ship cannot be read, press <i>Sent</i> at its order; its
goods are then left out until you read your stock again, because nobody counted
what you loaded. While ships are waiting in the harbour, the note also says what
to load on them, from the stock you read last.</p>
<p>At a <b>map device</b> the key tells what a map costs. Press it once in the
workers window of the device, so that PoE-VIEW2 knows the wages. Then point at a
map in the device and press it again: the note shows the gold in wages for this
map, its completion and the risk of losing a worker. Swap workers and repeat, and
it says which crew was best for this tier: wages for a full map plus the risk, a
lost worker counted as 2,500 gold. If the game expects a range such as 31-94%, the
middle counts. Use the same map to compare, as
modifiers may matter. While a map is running, press the key without pointing at
anything, and you are told when the maps are done.</p>
<p>The tab <b>Maps</b> shows whether that is worth it. When maps are done, take
their rewards into your inventory and leave Kingsmarch, as with a ship. They then
show up in the tab, with the crew you read last and the number of maps filled in:
check both, click away what came from elsewhere, and confirm. If you had to go
twice, set the second trip to <i>more of the last ones</i>. The table puts wages
and rewards of each tier and crew side by side. Prices are from poe.ninja; what
has none is left out, so the rewards may be worth more.</p>
<p>Every port wants certain goods and pays a bonus on them. Point at a port in the
harbour and press the same key as for the workers: PoE-VIEW2 reads what it
wants, writes below it what you have found out about these goods, and marks
them with <b>⭐</b> and the bonus in the orders and on the map. It cannot see when
the game changes the wishes, so the time of reading is given with them.</p>
<p>The map below shows what you have found out. <b>?</b> is unknown, <b>❔</b>
was seen once, <b>✅</b> at least twice. <b>⚠</b> means the last two voyages
brought something else than before, perhaps because a patch changed it. The
last row collects what a port sends no matter what you load. Hover over a
field for the single finds. Ordinary shipments count as well: <i>I sent
something else</i>. A mixed cargo only counts as far as it can be told
apart. Under <i>I need</i> you can look up the way to a thing you have
already found. What you learn stays when a league ends; Ruthless keeps its
own logbook. <i>New chapter</i> empties the map, the old one stays in the
file.</p>
"""
