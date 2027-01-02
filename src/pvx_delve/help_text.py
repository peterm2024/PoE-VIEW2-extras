"""Das Kapitel im Hilfe-Fenster (englisch)."""

HELP = """<h3>⛏ Delve</h3>
<p><b>Extras → ⛏ Delve</b> in the toolbar opens your trips
into the Azurite Mine in the league you are playing, newest first (every
league has its own mine; earlier leagues stay selectable under
<i>League</i>): one line per node with its depth, monster level,
time, kills, the Azurite it brought, XP and Sulphite, the node you are in
marked "running". A symbol in front of a node says what its name gives
away: ♛ city boss, ⚔ boss, ◆ Azurite node, ✦ fossil node; hover over it for
the boss. Tick <b>All events</b> for the raw data: every area the game
loaded with its monster level and time, deaths, vendor stops,
<code>/kills</code> and XP. Earlier trips come from the game log; XP is recorded
while PoE-VIEW2 is running. An area is a loading screen, not a node:
neighbouring nodes do not load again. The game tells no program how much
<b>Sulphite</b> you have or how <b>deep</b> you are; the ring reads both,
or type them in under <b>Add reading…</b>, once at the start of a trip and
again later. Two readings in the
same trip give the Sulphite spent and the XP it brought; if the amount
went up in between, that pair is ignored. If you type <code>/kills</code>
at the same moments, the XP is shared out by kills instead of by time, so
standing around gets nothing. Right-click a reading to remove it. The graph
can show the depth of each node together with the range that paid best at
your level back then (XP per monster after the level penalty, against its life; it
does not know your build), XP per hour by depth, XP per hour, XP per Sulphite, kills and minutes between two
readings, areas per hour, minutes per area and depth per hour; hover over a
bar for the details. Right-click the graph or the mini map to save it as a
picture. Drag the mini map to move the view, use the mouse wheel to zoom,
double-click to return to the red node; the arrows at its top show where
more paths are out of view. To start a league's mini map over, close PoE-VIEW2 and delete
<i>delve-map-&lt;account&gt;-&lt;league&gt;.json</i> in the data folder.</p>
<h4>The ring (experimental)</h4>
<p>It reads the game's screen once per click,
as GGG's rules allow, with the text recognition built into Windows. The
picture never leaves your computer. So far it has been tried at 2560×1440
with the English game client only; other sizes and languages may read
less. Keep the Delve window open
and open the Subterranean Chart. Move the mouse onto the next node and
<b>wait until the game shows its tooltip</b>; without it the node's depth
and cost are missing. Only then hold the <b>ring key</b> — <code>^</code>,
the key left of 1, unless you chose another under <i>Ring key</i> — and a
ring appears around the mouse. The key takes one picture and reads your
Sulphite, Azurite, flares and dynamite, the node and the paths for the
mini map; right of the ring a tick or a cross shows whether your flares
and dynamite are enough for this node. Below them are the modifiers of the
area, if it has any: <b>green</b> ones bring loot, <b>orange</b> ones make it
harder. They never hold you back, and the node's tooltip in the table keeps
them. <b>Double-click the node</b>: the
first click records it (the game does not get it), the second starts
the delve; letting go without a click records nothing. Then let go of the key. A red ring
means your flares or dynamite are short for this trip and the second
click is held back: click once more to go anyway, or restock first
(never on <i>Visit: Mine Encampment</i>). How much may be missing depends
on how long the trip is — the node's cost against the base cost of its
depth: short trips allow three flares and two dynamite to be missing,
medium ones two of each, long ones one of each, and never more than half. So
a ring that is not red does not mean you are full. <b>Going back to the camp works the same way</b>:
point at <i>Visit: Mine Encampment</i>, hold the ring key and
double-click. That click ends or pauses the delve; without it the last
node has no end. The <b>?</b> next to the key explains it step by step.</p>
<p>When you enter the mine's camp, a small window on top of the game reminds
you of the ring key. It stays until you press the key, click it away or leave
the camp, and comes back next time if you set off without the ring. Switch it
off under <i>Settings → Extras</i>.</p>
"""
