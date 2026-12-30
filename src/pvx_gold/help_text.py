"""Das Kapitel im Hilfe-Fenster (englisch)."""

HELP = """<h3>🪙 Gold</h3>
<p>Your gold from the first to the last day of the season. Just open your inventory in
the game as always: PoE-VIEW2 reads the number beside your flasks and adds it to the
graph. The more often you do it, the more exact the graph.</p>
<p>Playing with <b>Kingsmarch</b>? Open its map with your key for it, and the gold in its
treasury is read as well. The line is all your gold together, the blue part of the area is
what lies in Kingsmarch.</p>
<ul>
<li>It works while PoE-VIEW2 is running, the <b>Gold</b> window can stay closed.
Nothing appears in the game; the window says what was read last.</li>
<li>Both keys come from the game's own settings, there is nothing to set up.
If you change them in the game, PoE-VIEW2 follows.</li>
<li>Click <b>ADD</b> or <b>REMOVE</b> after you opened the map with its key, and the gold
moves from one part to the other. Your total stays the same until wages are paid.</li>
<li>The wages keep running, so what lies in Kingsmarch may be less by now. The window says when it
was read.</li>
<li>An inventory that opens by itself, for example together with your stash, is not
noticed. For that you can choose an <b>extra key</b> in the window.</li>
<li>All characters of a league share their gold, so there is one graph per league.
The list at the top shows earlier leagues.</li>
<li>Nobody announces how long a season will be. While it runs, the graph
assumes it lasts as long as the one before, or 16 weeks.</li>
<li>So far this has been tried at 2560×1440. At 1920×1080 it usually finds no number.</li>
<li>Hover the graph for a single reading. Right-click saves it as a picture.</li>
</ul>
<p>One press or one click takes one picture of the game, less than a second later. Only the
gold is read from it, on your PC. The picture is never kept or sent anywhere. The box
in the window switches this off. The readings are in
<code>gold-&lt;account&gt;.json</code> in PoE-VIEW2's data folder. To remove a wrong
one, close PoE-VIEW2 and delete its entry there.</p>
"""
