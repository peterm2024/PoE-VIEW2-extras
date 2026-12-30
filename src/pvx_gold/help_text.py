"""Das Kapitel im Hilfe-Fenster (englisch)."""

HELP = """<h3>🪙 Gold</h3>
<p>Your gold from the first to the last day of the season. Just open your inventory in
the game as always: PoE-VIEW2 reads the number beside your flasks and adds it to the
graph. The more often you do it, the more exact the graph.</p>
<ul>
<li>It works while PoE-VIEW2 is running, the <b>Gold</b> window can stay closed.
Nothing appears in the game; the window says what was read last.</li>
<li>Your inventory key comes from the game's own settings, there is nothing to set up.
If you change it in the game, PoE-VIEW2 follows.</li>
<li>An inventory that opens by itself, for example together with your stash, is not
noticed. For that you can choose an <b>extra key</b> in the window.</li>
<li>All characters of a league share their gold, so there is one graph per league.
The list at the top shows earlier leagues.</li>
<li>Nobody announces how long a season will be. While it runs, the graph
assumes it lasts as long as the one before, or 16 weeks.</li>
<li>So far this has been tried at 2560×1440. At 1920×1080 it usually finds no number.</li>
<li>Hover the graph for a single reading. Right-click saves it as a picture.</li>
</ul>
<p>One press of the key takes one picture of the game, half a second later. Only the
gold is read from it, on your PC. The picture is never kept or sent anywhere. The box
in the window switches this off. The readings are in
<code>gold-&lt;account&gt;.json</code> in PoE-VIEW2's data folder. To remove a wrong
one, close PoE-VIEW2 and delete its entry there.</p>
"""
