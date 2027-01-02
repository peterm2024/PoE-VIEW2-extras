# Architektur der Extras

Je Modul: was es tut und warum es so gebaut ist. Die Abschnitte stammen aus
`docs/ARCHITEKTUR.md` von PoE-VIEW2 und behalten ihre Nummern, damit die
Verweise im Code (§4.84) stimmen. Andere Nummern (§4.59, §4.87) und die
FALLSTRICKE stehen weiter dort, ebenso das gemessene Verhalten des Spiels
(`docs/api-notes/poe-verhalten.md`).

Lab und Delve waren bis v0.35.0 fest eingebaut und sind am 2026-12-27
umgezogen. In den FALLSTRICKEN heißen ihre Dateien noch wie damals:
`lab_runs` → `pvx_lab/runs`, `lab_board` → `board`; `delve_log` →
`pvx_delve/trips`, `delve_map` → `mine`, sonst fiel nur das `delve_` weg.

Die Module liegen in `src/pvx_<key>`. Pfade wie `services/atlas.py` und
`ui/image_export.py` meinen PoE-VIEW2; benutzt wird davon nur, was
`poe_view/extras/api.py` anbietet (§4.87 dort).

## 4.71 Labyrinth-Bestenliste und Stoppuhr (`pvx_lab`)

Peter, 2026-12-18, nach dem ersten Speedrun mit dem Häkchen (§4.59):
"wenn wir schon einen Speedrun machen, können wir uns ja auch eine
Tabelle mit den Top-Zeiten machen. Top 10 der letzten Läufe und eine
All-Time-TopTen oder TopThree … am Ende des Labs die Gesamt-Tabelle. Und
bitte mit gut sichtbarer Uhrzeit, weil die Zeit vergeht hier bei solchen
runs sehr schnell." Gemeint ist die echte Uhrzeit; "eine laufende
Stoppuhr ist eine gute Idee, evtl. optional".

**Der Run aus der Client.txt** (`runs.runs_from_stays`): Beginn =
Eintritt in die erste Kammer nach der Plaza, Ende = Izaros Todeszeile im
Endraum (`_end` in der Kennung). Die Schatzkammer danach zählt nicht.
Ohne Todeszeile ist der Run abgebrochen (ein Tod schickt in die Plaza)
und fehlt in jeder Liste. Die Lab-Stufe kommt aus dem Präfix der
Kammer-Kennung (`1_`/`2_`/`3_Labyrinth`, `EndGame_Labyrinth`), nicht aus
dem Level der Plaza (immer 33). Je Kammer ein Split (Name, Sekunden) —
gespeichert für die geplante Anzeige beim Kammerwechsel, noch nicht
angezeigt.

**Die Todeszeilen sind ausgezählt:** poewiki.net sperrt automatische
Abrufe (Anubis). In Peters Log: 52 Endräume, 48-mal der Kampfbeginn "An
aspirant can afford to be promising …", danach genau sieben verschiedene
Schlusszeilen mit zusammen 48 Treffern, keine je außerhalb eines
Endraums (`zone_watcher.DEATH_LINES`). Sie stehen beim Beobachter, weil
er sie live meldet (`izaro_defeated`); `runs` importiert sie von
dort, umgekehrt wäre es ein Ring-Import. An Peters Log: 54 Runs, 48
beendet (Merciless 35, Normal 5, Cruel 5, Eternal 3).

**Ablage** `lab-runs-<Konto>.json`, nur beendete Runs: Die Client.txt
gehört dem Spiel, wer sie leert, behält seine Zeiten. `refresh` legt
Gespeichertes und frisch Gelesenes zusammen (Schlüssel: Beginn + Stufe).
Gelesen wird die ganze Datei bei Izaros Tod: 0,1 s für 14 MB.

**Fenster** (`LabBoard`): gebaut wie die /kills-Erinnerung — ohne
Rahmen, oben, ohne Fokus, oben links auf dem Bildschirm des Spiels
(zuerst oben mittig; Peter: "das stört es momentan beim Loot
einsammeln" — die Beute liegt nach Izaros Tod in der Raummitte). Die
letzten zehn stehen nach Zeit sortiert, die schnellste oben. Ist die
Liste an, verschwindet die Stoppuhr bei Izaros Tod sofort (beide stehen
links, die Endzeit steht ohnehin groß in der Liste);
schließt nach 20 s, bei einem Klick oder mit "Close". Die Uhrzeit
dreifach groß oben rechts, darunter Zeit und Platz ("New best time!" /
"#4 of 35"), links die letzten zehn, rechts die besten drei, der Run in
beiden hervorgehoben. Rahmen gold bei neuer Bestzeit, sonst blau.
Gerechnet gegen den Grund #1e1e1e: Blau #5fb0ff 7,3:1, Gold #fbc02d
10,1:1. **Falle:** Beim zweiten Anzeigen lagen die alten Zeilen sichtbar
unter den neuen — `deleteLater` wirkt erst in der nächsten
Ereignisrunde; die alten Labels werden jetzt sofort versteckt und
abgehängt.

**Stoppuhr** (`LabStopwatch`, standardmäßig aus): startet beim Schritt
aus der Plaza in eine Kammer (`live.LabListener.zone_changed`; nicht bei
einem Programmstart mitten im Lab), steht links im oberen Drittel (oben
mittig liegt im Kampf Izaros Lebensleiste, oben links die Buffs, oben
rechts die Minikarte), hält bei Izaros Tod gold an und verschwindet nach
20 s oder beim Verlassen des Labs — mit eingeschalteter Liste sofort. **Falle
(Peter: "Die Stopwatch war nicht sichtbar"):** Er hatte PoE-VIEW2 in der
Plaza neu gestartet; der eigene Merker der vorigen Zone war leer, und
"aus der Plaza" galt nicht. Jetzt springt der Zonen-Verlauf ein, in den
`_seed_running_stay` die laufende Zone beim Start nachträgt. Die Bestenliste kommt trotzdem aus dem
Log, nicht aus der Stoppuhr. Einstellungen `lab/board` (an) und
`lab/stopwatch` (aus) im Reiter "Zone Refresh"; das normale Fenster
`LabBoardDialog` hinter "🧰 Extras → 🏆 Lab" startet auf der Stufe des
jüngsten Runs. Seit es sich an der Plaza von selbst öffnen kann (PoE-VIEW2,
§4.95), steht es den ganzen Run über da; bei Izaros Tod liest
`izaro_defeated` es deshalb neu, auch wenn die Liste über dem Spiel
abgeschaltet ist. Die Kammern gehören zum Gebiet (`ExtraArea.includes`).

**Kammer-Zeiten** (`ChamberSplit`, Einstellung `lab/splits`, an):
"Die Tabelle jeweils für die jeweilige Zone, beim wechsle kurz
einblenden". Beim Schritt von Kammer zu Kammer derselben Stufe (nicht aus
der Plaza) liest `_show_chamber_split` die Runs aus der Client.txt — der
Wechsel steht dort schon, die verlassene Kammer ist damit der letzte
Split des laufenden Runs (`runs.current_split`). Verglichen wird mit
`chamber_times`: alle Durchgänge dieser Kammer-KENNUNG auf dieser Stufe,
aus beendeten und abgebrochenen Runs, ohne Endräume (dort endet der
Split mit Izaros Tod). Die Kennung statt des Namens, weil "Estate Path"
in Peters Log zwei Kammern heißen (`OH_straight`,
`OH_straight_bottleneck`); `Split` trägt sie deshalb seit diesem Schritt
mit, Runs aus der ersten Fassung (nur Name, Sekunden) laden mit leerer
Kennung. Oben links, 253×111 Pixel nativ, endet damit über der Stoppuhr;
nach 6 s oder bei Klick weg, beim Erscheinen der Bestenliste sofort. An
Peters Log: 28 Durchgänge allein für `3_Labyrinth_OH_straight`. 15
Sabotagen, eine rutschte zunächst durch (Selbstschließen nur am
laufenden Timer geprüft).

**Falsche Türen** (Peters Log: sieben Kammern mit 2–5 s, als Bestzeit
unschlagbar; die Kammer davor zerfiel in zwei zu kurze Teile): Eine
Kammer-Instanz ist (Kennung, Seed) — der Seed bleibt bei der Rückkehr
gleich. Sie zählt als Split erst, wenn man aus ihr in eine noch nicht
besuchte Instanz weitergeht, mit der Summe aller Besuche; Reihenfolge
nach erstem Betreten. Das fängt auch das Hin und Her A → B → A → B ab.
`LabRun.last_split` ist die Instanz, die der jüngste Schritt verlassen
hat, und `None` nach einer Rückkehr — dann wird nichts eingeblendet.
Live bleibt eine Lücke: Beim Schritt IN die falsche Tür ist noch nicht
bekannt, dass man umkehrt; die Einblendung zeigt dann den ersten Teil
der Kammer davor. Die Gesamtzeit des Runs ist davon unberührt.

**Zusatz der Kennung** (`variant_of`, `chamber_label`): "bottleneck 1/2",
"bottleneck", "door" — im Spiel nicht zu sehen, aber vier verschiedene
"Sepulchre Halls" in Peters Log. Peter: "beschrifte die Kammern
zusätzlich noch mit dem Zusatz".

Gegenprobe: 22 Sabotagen, alle gefangen. Vier rutschten zunächst durch
(Hervorhebung nur in einer Liste, Vorwahl der Stufe, Start ohne Plaza,
Fenster trotz abgeschalteter Liste), eine weitere, weil der Test seine
Fälle aus der sabotierten Liste selbst ableitete; die Tests sind
nachgezogen.

## 4.73 Delve beobachten (`pvx_delve`)

Peter, 2026-12-20: "Kannst du dir nochmal den Delve-Bereich anschauen …
Momentan fühlt sich das irgendwie leer an", dann: "Wir könnten erstmal ein
Fenster mit den Rohdaten bauen und Delve beobachten. Also nicht über dem
Spiel als Hud sondern ein ganz normales Fenster. Meine Idee geht eher
Richtung Sulphite-Verbrauch und Delve-Geschwindigkeit mit Graph."

**Was die Quellen hergeben** (nachgesehen am 2026-12-20): Die Client.txt
kennt Laden, Monsterlevel, Tode, Verkäufe und `/kills`, die API den
XP-Zuwachs. Tiefe, Azurite, Sulphite, Biom und Knotentyp stehen nirgends;
Niko kommentiert einen Sulphite-Fund, nennt aber keine Menge. Ausrechnen
lässt sich der Verbrauch nicht, er hängt an Entfernung und Zieltiefe.
Deshalb trägt der Spieler Stände ein, nach dem Muster von `/kills`: Erst
zwei Ablesungen ergeben eine Aussage.

**Ausflug** = vom Betreten der Mine bis zur ersten anderen Zone, nur mit
mindestens einem Abschnitt außerhalb der Basis. Er endet außerdem, wenn das
Spiel geschlossen wird (letzte Logzeile davor), und nach mehr als einer
Stunde AFK: In Peters Log stand er über Nacht in der Mine, 1449 Minuten.
45 Ausflüge seit April, gelesen in 0,12 s. **Abschnitt** = Ladevorgang,
kein Knoten (poe-verhalten.md).

**XP** schreibt `live.DelveListener.xp_gained` mit, auch bei geschlossenem
Fenster, solange das Modul eingeschaltet ist. Nur Zuwächse, deren Kampfzeit zu mindestens 95 % Delve ist; eine
Map dazwischen ließe sich nicht abtrennen. Zuerst musste ALLES Delve sein,
da kosteten elf Sekunden Abstecher in eine Map zehn Minuten Mine (Peters
erster Ausflug mit dem Fenster, 2026-12-20). Anders als bei der Zonen-Tabelle
(§4.56) zählen Tode und Verluste mit, es sind Rohdaten.

**Knoten** (`nodes`): die Strecke von einer Ablesung zur nächsten
DESSELBEN Ausflugs (5 Minuten Spielraum davor und danach). Peter: "Wir
haben ja jetzt mit dem kills command auch den genauen Start des Delvens
und beim rausporten auch das Ende." Ein Klick ohne Knoten unter der Maus
ist nur ein Ende; fehlt das letzte, endet der Knoten mit dem Ausflug.
Sinkt der Stand nicht, wurde der Knoten nur angesehen. Steigt er, gilt der
Preis von der Karte, ohne ihn fällt die Strecke weg. Über Ausflüge hinweg
wird nie gerechnet: Dazwischen liegen Maps, und eine Auffüllung, die
kleiner ist als der Verbrauch, fiele nicht auf.

**XP je Knoten werden nach Kills verteilt.** GGG veröffentlicht XP erst
beim nächsten Laden, ein Zuwachs deckt oft mehrere Knoten und das
Herumstehen dazwischen. Zuerst wurde nach Zeit geteilt: Ein Knoten mit 356
von 655 Kills bekam 1,5 von 6,75 Mio., jetzt 3,7. Fehlt an einer Grenze
der Kill-Stand, gilt für den ganzen Zuwachs die Zeit; beides zu mischen
zählte doppelt. Ungenau bleibt es, ein Kill ist nicht immer gleich viel
wert, deshalb steht "≈" davor. Solange die XP fehlen, steht nichts da
statt 0.

**Bosse** (`bosses.py`): Der Name eines Knotens verrät bei
vielen den Boss, Tabelle und Tooltips nennen ihn. Quelle ist poewiki.net,
im Spiel nicht gegengeprüft.

**Symbole** (`node_kinds`, `NODE_SYMBOLS`; Peter: "mach die Kleinigkeiten:
… Symbole"): ♛ Stadtboss (die drei aus "Major Bosses"), ⚔ Boss, ◆ Azurite
(Cavity, Vault, Fissure), ✦ Fossilien (die Biom-Knoten mit "Contains
Fossils"), alle aus poewiki.net "Delve". Mehr verrät der Name nicht: Was ein
allgemeiner Knoten wie "Infested Warren" bringt, zeigt das Spiel nur am
Symbol auf der Karte, und das liest der Ring nicht. Von Peters 35 Knoten in
Covens (Stand 2026-12-21) bekamen 25 ◆, vier davon ⚔ (zwei Fissures, ein
Frigid Recess, ein Smuggler's Stash), acht kein Zeichen, vier davon ungelesen.

- Die Knotenspalte zeichnet mit "Segoe UI Symbol" als zweiter Schrift
  (`SYMBOL_FONT`). Nativ gemessen am 2026-12-21: Ohne sie holt Qt ⚔ aus
  "Segoe UI Emoji" (bunt, auf hellem Grund blass) und ♛ aus "MS UI Gothic"
  (bei 9 pt ein Klecks). Ein U+FE0E dahinter änderte nichts.
- Der Spaltenkopf erklärt die Zeichen (`NODE_LEGEND`). Qt behält die
  Kopfzellen beim Umbenennen samt Tooltip, unter "All events" wird er
  deshalb ausdrücklich geleert.
- Farbig (`SYMBOL_COLORS`, `SymbolDelegate`; Peter: "Kannst du Symbole
  farbig machen?"): Azurite blau wie im Spiel, Boss rot, Stadtboss gold,
  Fossilien orange, je Helligkeit ein Satz. Gegen die nativ gemalten
  Zeilen (dunkel #2d2d2d/#393939, hell #ffffff/#f6f6f6) mindestens 4,8
  bzw. 4,4 : 1; CIEDE2000 zwischen Gold, Rot und Blau 30–58, Orange zu Gold
  und Rot nur 15–18, dort trennt die Form. Eine Zelle kennt nur eine
  Schriftfarbe, deshalb malt ein Delegate die Zeichen einzeln. Eine
  gewählte Zeile malt weiter der Stil: Windows 11 hell schreibt dort
  schwarz, nicht in `HighlightedText`, der eigene Weg ergab in der Zeile
  weiß neben schwarz (nativ gesehen 2026-12-21).

**Eingabe von Hand** (`ReadingDialog`, Peter: "Eingabefelder ins Menü"):
Sulphite und Tiefe hinter "Add reading…" statt im Kopf, seit der Ring beides
liest. Nicht modal, damit das Spiel daneben bedienbar bleibt. Enter im Feld
trägt genau einmal ein; Unsinn lässt den Dialog offen, das Feld markiert.

**Die beste Tiefe** (`depth.py`). Peter: "In erster Linie
zählt momentan für mich die optimale Tiefe fürs Delven herauszufinden, d.h.
leichte Gegner (keine Tode und schneller Progress) bei vielen XP."

- Gerechnet wird XP je Monster nach der Level-Strafe, geteilt durch sein
  Leben. Das ergibt einen flachen Gipfel; als guter Bereich gilt alles ab
  97 % davon: Level 85 → Tiefe 69–89, 86 → 74–113, 88 → 101–145. Tiefer als
  145 nie, dort wächst nur noch das Leben. Grundwerte von poewiki.net.
- Graph "Depth, with the best range" (Peters Idee: "die aktuelle Tiefe mit
  Grenzlinien ober- und unterhalb"): ein Balken je Knoten, der Bereich als
  Band dahinter, Balken außerhalb grau. Jeder Knoten bekommt den Bereich
  seines damaligen Levels (`Node.character_level`, aus der XP-Meldung, die
  ihn abdeckt, sonst der nächsten innerhalb 30 Minuten; Peter: "da ich heute
  Nacht um 2:00 noch keine 87 war"). Die Bänder stoßen ohne Lücke
  aneinander, an der Achse stehen die Grenzen des jüngsten. Das Level von
  damals kommt zuerst aus den Aufstiegen der Client.txt ("… is now level
  88", `level_timeline`, für den Charakter, der laut Liga-Marken gerade
  spielte; Peter: "nimm das Level aus der Client.txt"), sonst aus den XP.
  An Peters 35 Knoten in Covens hatte damit jeder ein Level, vorher fehlte
  es dem ersten, und das heutige stand als Band daneben (101–145 für 88 an
  einem Knoten auf Level 84). Ist es unbekannt, gibt es kein Band, der
  Balken bleibt grau (`Bar.fallback`); nur der Vergleich nach Tiefe nimmt
  den heutigen. Die Balkenfarbe geht wie der Grund der
  Mini-Karte mit der dritten Potenz des erwarteten Anteils von Grau nach
  Grün (`BarChart.colour_of`, Peter: "mach die Balkenfarbe als Verlauf");
  Grau statt Schwarz, sonst verschwände ein Balken auf dem dunklen Grund.
  Die Achse beginnt knapp unter dem flachsten Balken oder Band, auf Zehn
  abgerundet ("die Achse ab 60"): Ab 0 sahen 70 und 80 gleich aus.
- Graph "XP per hour, by depth": die eigenen Ergebnisse dazu, je
  Monsterlevel und nur aus der Zeit IN den Knoten, immer über alle
  Ausflüge. Die Rechnung kennt weder Knotenart noch Boss noch den Schaden,
  den der Charakter aushält. Ältere Knoten tragen die Strafe ihres
  damaligen Levels, das ist nicht herausgerechnet.
- Ohne gelesene Tiefe gilt die Spanne des Monsterlevels im Abschnitt.

**Tabelle: eine Zeile je Knoten** (`node_rows`, Peter: "fang mit einer Zeile
je Knoten an"). Ein Klick ergab vorher drei Zeilen (Ablesung, Knoten,
`/kills`), dazu Laden und XP; was ein Knoten gebracht hat, stand im
Details-Text. Jetzt Spalten für Tiefe, Level, Dauer, Kills, XP, XP/h und
Sulphite, dazwischen nur Einstieg, Tod, Händler und Ausstieg. Die
Rohdaten bleiben unter "All events", der CSV-Export schreibt sie immer.

- Grundlage ist `nodes`, das einen Klick ohne Verbrauch überspringt. Das
  behebt nebenbei den aufgehaltenen Klick: Am 2026-12-20, 20:44 hielt der
  Ring wegen 2/3 Dynamit auf, nach dem Auffüllen stand derselbe Knoten
  zweimal in der Tabelle.
- Den Knoten, in dem man steckt, kennt `nodes` erst nach dem nächsten
  Klick; `running_node` zeigt ihn vorher als "running".
- Löschen entfernt beide Ablesungen des Klicks (Stand und Knoten).
- Spalte *Azurite* (Peter: "die gefarmten Azurite im jeweiligen Abschnitt"):
  Vorrat beim nächsten Klick minus der beim eigenen, aus dem Text der
  Ablesung (`azurite_in`). Sinkt er, wurde in der Basis aufgefüllt oder
  aufgerüstet, dann steht nichts da.

**Je Liga** (`of_league`). Peter fragte, ob die Mine charakterübergreifend
ist. poewiki.net (Delve): "Progress through the mine is shared among all a
player's characters in a league; different leagues will have different
Azurite Mines", ebenso Sulphite und die Tiefe des Schachts. "All 59 trips"
mischte aber alle Ligen seit April. Jetzt zählen nur Ausflüge der Liga, in
der gespielt wird (`_active_league`, wie die Mini-Karte), zugeordnet wie in
der Zonen-Tabelle (`_league_lookup`, rund 50 ms). An Peters Daten: 21 von
59 Ausflügen in Covens, alle aus dem Dezember dabei. Ein laufender Ausflug
gehört immer dazu. XP, Tode und der Level sind dagegen Sache des
Charakters; seit dem 2026-12-20 trägt jeder XP-Eintrag seinen Namen
(`XpGain.character`). Gefiltert wird danach noch nicht: In Covens spielt
bisher nur einer.

**Kacheln** (`tiles.py`, Peter: "ja, mach die Kopfzeile mit
Kacheln"): links der Ausflug (Zeit in der Mine, XP/h, Sulphite, Tode, beste
Tiefe), rechts der zuletzt gelesene Vorrat. Vorher zwei Textzeilen, in
denen 3/10 Flares untergingen. Flares und Dynamit werden gelb, sobald etwas
fehlt, rot unter der Hälfte; Tode rot ab einem. Die Schrift der Stufen ist
je Helligkeit gewählt und am gemalten Pixel gegen den Grund der Kachel
gemessen: dunkel 6,0 und 8,1 : 1, hell 6,5 und 6,4 : 1. Die Vorratskacheln
gibt es nur mit Lese-Knopf, ohne ihn liest niemand den Vorrat.

**Hinweis "nicht aufgefüllt" unter dem Ring** (`restock_html`, Peter,
2026-12-24: "nicht schnell erfassbar ... bring evtl etwas Farbe da
rein"). Vorher fünf gleich aussehende weiße Zeilen mit rotem Rahmen.
Jetzt gegliedert: groß und rot "NOT RESTOCKED", je Vorrat eine Zeile
(Symbol, Name, Zahl, ✓/✗) in den Stufen der Kacheln, klein und grau der
Ausweg, darunter das Gelesene mit farbigem ✓/✗. Nur dieser Hinweis ist
Rich Text; `Notice.text` behält die schlichte Fassung (Tests). Gemalt wird
sofort (`paint_now`), bis dahin ist er durchsichtig (FALLSTRICKE #132). Farben
gegen den Grund #14181d gerechnet: Rot #ff7b6b 7,0, Gelb #ffd166 12,4,
Grün #86d67a 10,1, Grau #aab3bd 8,4 : 1 (DASH_BAD als Schrift nur 4,1).

**Wie voll der Vorrat sein muss, nach der Strecke** (Peter, 2026-12-24:
"je mehr Sulphite verbraucht wird, desto mehr Abzweigungen sind
unterwegs, desto mehr Flares benötigen wir. Bei kleinen Strecken ist es
ja OK wenn ich 10/11 Flares habe"). Die Stufen standen
zuerst nach festen Sulphite-Grenzen (unter 250 zwei Flares, unter 400
einer). Das passte nicht: Peter, "da bei niedrigen Tiefen alle Strecken
unter 250 Sulphite sind und bei hohen Tiefen die kleinen Strecken auch
über 400". An seinen 44 Knoten gemessen: **Kosten = Grundpreis der Tiefe
(`depth.base_cost`) × 1,0, 1,9 oder 2,7** (30, 9 und 1 Knoten; dazu
wenige Ausreißer: flache Tiefen, 1,8× auf Tiefe 92, erkundete Wege für 2
und 17). Das Wiki bestätigt nur "depends on the distance between the two
nodes and the depth of the destination node". Der Faktor ist die Länge
der gestrichelten Linie: Das Spiel wählt selbst den Startpunkt, portet
dorthin, und die Linie von dort zum Ziel ist die Fahrt (Peter; zuerst
hatte ich ein Zwischenfeld mitgezählt). Genau auf ihr braucht man die
Flares. Regel (`_FAHRTEN`, `trip_kind`): unter 1,45× kurz (3 Flares,
2 Dynamit dürfen fehlen), unter 2,3× mittel (je 2), sonst lang (je 1).
Dynamit eine Stufe sparsamer als die Flares
(Peter: "Danymite wird in der Regel nur bei Mauern benötigt"). Bis zum
2026-12-29 war es je eins weniger; Peter: "großzügiger mit dem Restock ...,
so dass man auch bei langen Strecken sich nicht 100% sicher sein kann, alle
aufgefüllt zu haben". Anlass: GGG rät von Programmen ab, die einen Klick je
nach gelesenem Ergebnis sperren (Forum, Thread 3518296, 2024); der Ring soll
an einen fast leeren Vorrat erinnern, nicht das Nachsehen ersetzen. Nie darf
mehr als die Hälfte fehlen (`_frei`), sonst liefe mit kleinem Vorrat
jemand mit 1 von 3 Dynamit los. Ohne gelesene Kosten oder Tiefe gilt "lang". Gemessen
bisher nur 3 und 4 Flares für einen Knoten zu 323 (Tiefe 78) — der
Vorrat steht seit dem 2026-12-24 bei jeder Ablesung im Delve-Speicher,
die Stufen lassen sich also später nachrechnen. Den Vorrat liest
`_ring_geklickt` sofort, die Kosten erst der Hintergrund (0,7–0,9 s nach
dem Klick, an den Log-Zeitstempeln gemessen). Daher: Fehlt mehr, als
irgendeine Strecke erlaubt, warnt der Ring sofort; fehlt nur, was jede
erlaubt, wartet er nicht; dazwischen hält er
in seiner normalen Farbe (`CursorRing.wait`), und `_kosten_entscheiden`
lässt ihn nach dem Lesen los (`release`) oder färbt ihn rot
(`confirm_hold`). Hat der Nutzer inzwischen ein zweites Mal geklickt,
hat der Ring BEIDE Klicks genommen und das Spiel keinen; der Hinweis ist
dann rot — mit der Warnung, wenn es nicht reicht, sonst mit "click the
node again to start" (Peter, 2026-12-24: grün angezeigt, "obwohl der
Start durch fehlen von Explosives verhindert wurde"; zuerst war es hier
still geblieben).

**Graph** ohne Zeitachse: Zwischen Ausflügen liegen Tage, auf einer echten
Achse wäre jeder ein Strich. Ausflüge unter zwei Minuten bekommen keinen
Tempo-Balken (29 Sekunden mit einem Abschnitt ergaben 124 je Stunde).

**Ablage** `delve-<Konto>.json`: beendete Ausflüge (überleben eine geleerte
Client.txt), XP und Ablesungen. Das Fenster bekommt drei Funktionen statt
Log und Konto und ist damit ohne Hauptfenster prüfbar.

**Sulphite und Tiefe vom Bildschirm lesen** (`ocr.py`,
`ui/game_capture.py`). Peter: "Wir holen uns den Sulphite-Wert per
Screencapture direkt aus PoE, falls das erlaubt ist." Das ist es, und
GGG sagt auch wie: "Reading from the screen or clipboard may only be
performed once per manual key press", und der Nutzer muss wissen, was mit
den Daten geschieht (ggg-api.md, "GGGs Regeln für Programme neben dem
Spiel"). Deshalb:

- nur auf Knopf oder Ring (unten), ein Druck ist EIN Bild. **Laufend mitlesen
  scheidet damit aus** ("bzw. beobachten", Peters Idee), auch ausgelöst
  durch das Log oder einen Timer;
- der Tooltip des Knopfs sagt, was aufgenommen wird und was damit
  geschieht;
- das Bild wird nie verschickt. Gespeichert wird es nur, wenn etwas darauf
  nicht zu lesen war (`keep_image`, seit 2026-12-20, für die Fehlersuche):
  die letzten 20 in `logs/delve-unread`, der Tooltip sagt es. Darauf ist
  das ganze Spielfenster samt Chat, also nie ins Repo oder einen Bericht.
  Was fehlt, entscheidet seit 2026-12-21 das Fenster (`_aufheben`), nicht
  mehr das Lesen: Beim Heimweg fehlt der Knoten zu Recht (vorher 5 MB je
  Rückkehr), und bei einem Knoten zählt auch die Karte ("map"). Anlass:
  Peters erster Lauf mit der v0.32.0-.exe, ein Klick auf Tiefe 2 kam nicht
  in die Karte, ohne Warnung, und das Bild war weg, weil alle Zahlen
  gelesen waren. `merge` schreibt seither ins Log, warum ein Bild nicht
  passte. Ob ein Klick heim führt, prüft das Fenster dafür bei jedem
  Klick, nicht nur bei knappem Vorrat; außerhalb der Kachel kostet das
  nichts;
- das Gelesene löst nie eine Eingabe ans Spiel aus;
- seit v0.32.0 **auch in der .exe**, als "experimental" (Peter,
  2026-12-21), nach zwei Tagen im Alltag. Bis dahin hielten `available()`
  und `excludes` im Build-Rezept es heraus. Erprobt ist es nur an Peters
  Rechner (2560×1440, englischer Client); Hilfe und README sagen das. Im
  Quellcode-Betrieb nur mit `requirements-ocr.txt`.

Aufgenommen wird nur die Ecke oben rechts (Peter: "Es würde denke ich
ausreichen, nur diesen Bereich zu screenshoten"). Beim Klick auf den Ring
das ganze Fenster: Der Tooltip der Subterranean Chart steht überall
und nennt als einzige Stelle im Spiel die KOSTEN eines Knotens, dazu
Tiefe und Monsterlevel. Diese Tiefe ist nicht der Standort, sie bekommt
eine eigene Ereignisart und zählt nicht für die Tiefe pro Stunde.

Gelesen wird mit der in Windows eingebauten Erkennung, rund 0,2 s je Bild.
Sie irrt: An Peters Screenshots wurde aus 118 einmal 778 und, mit dem
Gold-Symbol daneben, 1183. Deshalb liegt das Symbol außerhalb des
Ausschnitts, jede Stelle wird mehrfach in verschiedenen Größen gelesen,
und eine Zahl gilt erst ab zwei Stimmen und mit Mehrheit. Gemessen an vier
Bildern in drei Auflösungen: alle Werte richtig, ein Truhenbild ergibt
nichts. Im Spiel bestätigt (2026-12-20): 5306, 5089 und 4872 gelesen,
dazwischen zwei Knoten zu je 217, beide Differenzen genau 217. Nicht
gemessen: eine volle Säule.

**Der Ring** (`ring.py`, Peters Idee): Solange `^` gehalten wird,
liegt ein Ring um den Mauszeiger. Der erste Klick trifft ihn und macht das
Bild, der zweite geht ans Spiel und startet die Delve. Genau dann stehen
Stand, Tiefe und Kosten zusammen auf dem Bildschirm; wer vor jedem Knoten
liest, bekommt den Verbrauch je Knoten statt nur je Ausflug. Die XP kommen
weiter nur beim Laden und werden auf die Knoten verteilt (oben).

- Der Ring ist ein eigenes Fenster ohne Fokus, kein abgefangener Klick
  (Maus-Hook): Sonst liefe jede Mausbewegung durch Python, und ein Hänger
  hier hielte die Maus im Kampf an. Im Spiel erprobt (Peter, 2026-12-20):
  Der Tooltip bleibt stehen, der erste Klick kommt im Spiel nicht an.
- Aufgenommen wird beim DRÜCKEN (32 ms), weg ist der Ring beim LOSLASSEN,
  sonst bekäme das Spiel einen halben Klick. Gelesen wird im Hintergrund,
  der zweite Klick wartet auf nichts.
- Ring und Rückmeldung fehlen auf der Aufnahme
  (`WDA_EXCLUDEFROMCAPTURE`, nativ geprüft: 408 Ringpixel gegen 0).
- Danach steht kurz unter dem Zeiger, was gelesen wurde und was fehlt.
  Unter, weil der Tooltip über dem Knoten steht. Klicks gehen hindurch.
- Die Taste (`RegisterHotKey`) gehört PoE-VIEW2 nur, solange das
  Delve-Fenster offen UND PoE im Vordergrund ist, sonst ließe sich in
  keinem Programm mehr ein "^" tippen. Windows gibt sie nicht ans Spiel
  weiter. Gemeint ist ihre Lage links neben der 1, auf englischen
  Tastaturen "`".
- Frei wählbar (Peter: "den Hotkey frei belegen lassen … Die F-Tasten würde
  ich da auch rausnehmen"): "Choose a key…" fragt nach der nächsten Taste
  samt Ctrl/Shift/Alt (`KeyDialog`) und merkt sie als
  `key:<Umschalttasten>:<Tastencode>:<Name>`. Abgelehnt sind Enter, Tab,
  Leertaste, Rücktaste und die Windows-Taste: Ohne sie ginge im Spiel nichts
  mehr. Früher gespeicherte F-Tasten gelten weiter, stehen aber nicht mehr
  zur Auswahl. Das "?" daneben erklärt den Ablauf Schritt für Schritt
  (`RING_HELP`, Peter: "einen expliziten Hilfetext für die Tastenprozedur").
  Nicht modal und über dem Spiel: Wer die Schritte beim Lesen ausprobiert,
  hat sie offen, und ein modales Fenster sperrte den Ring ("Da das aber
  modal ist funktioniert der Doppelklick nicht").
- Taste, "?" und `/kills` stehen in einem roten Rahmen (Peter: "Das ist
  wichtig sonst kapiert das niemand"). Farbe je Helligkeit, gegen den
  gemalten Fenstergrund gemessen: dunkel 4,6 : 1, hell 4,9 : 1.

**Das Bild beim Drücken der Taste** (2026-12-24, Peter: "Wir könnten den
Sulphite Check ausführen, sobald ich den Hotkey drücke und rechts neben
dem Ring das Ergebnis anzeigen ... Dadurch müssen wir nicht 1s nach dem
ersten Klick warten"). Zwei Wege standen zur Wahl: ein Bild beim Hotkey
und keins mehr beim Klick, oder je eins für Taste und Klick. Peter nahm
den ersten — er bleibt bei GGGs "only once per manual key press" ohne
Auslegung —, und er räumte den Einwand aus, die Maus könne nach dem
Drücken noch zu einem anderen Knoten wandern: "Sobald ich die Maus
bewege muss ich den Hotkey eh loslassen, da kein Tooltip erscheint, wenn
er gedrückt ist."

- `CursorRing.start` ruft `started` → `_taste_gedrueckt`: ein `_Druck`
  mit dem Bild (`read_from_game(whole=True)`), der Vorrat sofort, Knoten
  und Kosten im Hintergrund. Rechts neben dem Ring `SupplyBadge`
  (`supply_badge_html`): 🔥/🧨 mit ✓, ✗ oder … (Kosten noch offen).
  Reicht der Vorrat nicht, ist der Ring schon vor dem Klick rot
  (`set_blocked`).
- Der Klick (`_ring_geklickt`) nimmt kein Bild mehr und entscheidet mit
  dem des Drucks; nur wenn die Kosten noch nicht gelesen sind, wartet er
  wie zuvor (`wait`/`release`/`confirm_hold`).
- **Eingetragen wird erst mit dem Klick** (`_druck_eintragen`): Ein Knoten
  dauert von einem Klick bis zum nächsten, und wer die Taste ohne Klick
  loslässt, hat keinen gewählt. Jedes Bild reist mit seinem Druck durch
  den Hintergrund, ohne auf ihn zu zeigen (FALLSTRICKE #146); kommt das Ergebnis eines älteren Drucks, wird es nur
  eingetragen, wenn er angeklickt wurde — mit seinem eigenen Vorrat —
  und fasst den laufenden Druck nicht an. Ein Bild ohne Druck (direkter
  Aufruf) wird wie bisher sofort eingetragen.
- **Eintragen erst nach dem Loslassen des ersten Klicks**
  (`_nach_dem_klick`, FALLSTRICKE #125): Mitten im Klick baute das
  Eintragen das ganze Fenster neu, der Ring verschwand zu spät, und der
  zweite Klick traf ihn statt das Spiel ("Der Doppelklick funktioniert
  nicht mehr").

**Flares und Dynamit** (`read_supplies`, Peter: "können wir den Button
blockieren und eine Meldung anzeigen, wenn man sich versucht in die Mine zu
porten ohne aufgefüllte Flares und Explosives"). Der Vorrat und das Azurite
stehen auf der Karte, gelesen wird beim DRÜCKEN des ersten Klicks, rund
50 ms, fertig vor dem Loslassen. (Seit 2026-12-24 beim Drücken der
Taste, siehe unten, und jeder Versuch mit dunklem Rand: Ohne ihn blieben
auf Peters Bildern viermal die Flares und sein 4/4 Dynamit ungelesen,
FALLSTRICKE #126; 63 ms.) Ist nur eins von beiden gelesen, hebt der Ring
das Bild auf, und das Schild zeigt "?".

**Was im Gebiet gilt** (`area_mods.py`, Peter, 2027-01-02: "verschiedene
Modifikatoren, gute und schlechte, die könnten wir neben den Flares anzeigen").
Der Kasten unten links auf der Karte gehört zum Gebiet unter der Maus. Im
Schild stehen die Zeilen unter Flares und Dynamit: grün, was Beute bringt, sonst
orange. Nicht rot, das heißt am Ring "der Vorrat reicht nicht". Kein "+" und "-"
davor ("die könnten hier verwirren"), manche Zeile beginnt selbst mit einem "+".
Auf die Sperre haben sie keinen Einfluss.

- **Die Farbe entscheidet der Wortlaut** (`brings_loot`), keine Liste: Die müsste
  jede Season nachgezogen werden. Geprüft an allen 82 Zeilen, die es gibt (RePoE,
  nur zum Nachsehen, nicht im Modul).
- **Nur blaue Schrift zählt.** Der Name des Gebiets ist golden, ein Tooltip weiß.
  Fehlt am Anfang der letzten Zeile das Blau, wird nicht gelesen; auf 80 Bildern
  kein Treffer, wo keine Modifikatoren stehen. Sonst 36 ms.
- **Zwei Größen, bei Uneinigkeit eine dritte**, je Zeile die Mehrheit, eine mit Zahl
  geht vor. Echte Kästen gab es nur zwei, beide ganz gelesen. Die 82 Zeilen in
  der Schrift des Spiels nachgesetzt: keine fehlt, keine bekommt die falsche
  Farbe; ohne ihre Zahl blieben bei 1440 Zeilen ein bis zwei, bei 1080 drei bis vier.
- **Der Knoten behält sie** (`Reading.mods`, ein siebtes Feld, das ältere Fassungen
  überlesen), zu sehen in seinem Tooltip in Tabelle und Graph. So lässt sich später
  vergleichen, ob sich Pack size lohnt.
- Das Schild wird damit breit: Am rechten Rand des Bildschirms steht es links vom Ring.

**Wo die Karte liegt** (`chart_middle`, FALLSTRICKE #129): Bei offenem
Inventar schiebt das Spiel sie 443 Pixel nach links. Abgelesen wird das an
ihrer Überschrift, 7 ms je Bild; Vorrat, Kachel und Wege zählen ab dort.
Oben rechts liegt dann das Inventar, deshalb kommt das Sulphite von der
Säule auf der Karte selbst (`_read_chart_gauge`). Sie ist auch sonst bei
jedem Bild die Gegenprobe zur Zahl oben rechts (`_beide_saeulen`,
FALLSTRICKE #136). Unter dem
Tooltip oder bei zwei verschiedenen Lesungen gilt keine Zahl.

- Fehlt etwas, bleibt der Ring rot stehen und fängt auch den zweiten Klick
  ab; der nächste geht wieder ans Spiel. Weiterhin nur das eigene Fenster,
  kein abgefangener Klick und keine Eingabe ans Spiel.
- Überall, auch in der Mine. Anfangs nur im Lager, weil sich unterwegs
  nichts auffüllen lässt; dann lief Peter mit 3/9 Flares los ("Wir sollten
  den Ring-Button auch in der Mine blockieren"): Umkehren geht ja noch.
- Außer auf dem Heimweg: Steht die Maus auf der Kachel "Visit: Mine
  Encampment", bleibt der Klick frei (`leads_home`). Im Lager trägt dieselbe
  Kachel "Visit: The Mine", dort gilt die Sperre. Den langen Namen liest
  Windows oft nur in Teilen, "The" immer; entschieden wird danach.
- Einen leeren Vorrat schreibt das Spiel reinrot. In Grau fehlte "0/9", und
  der Ring hielt gerade dann nicht auf. Bleibt ein Feld leer, wird deshalb
  nach dem Rotanteil gelesen (`_nur_rot`). "0/9" ist an einem echten Bild
  geprüft, "0/3" beim Dynamit nur an umgefärbten.
- Den Schrägstrich liest Windows oft als 1 ("213" = 2/3); an sieben Bildern
  in drei Auflösungen nie falsch, dreimal fehlte eine Zahl.
- Stand an jeder Ablesung in der Tabelle ("Details"), der jüngste mit
  Uhrzeit fest oben rechts als Kacheln (`supply_tiles`; Peter: "Seh ich mein
  Azurite und Co im PV irgendwo?").

**Verlorene erste Ziffer:** "Cost: 217" kam in zwei von drei Größen als 17
an und gewann die Abstimmung. Ein Preis unter der Hälfte des Grundpreises
dieser Tiefe (`depth.base_cost`) zählt nicht mehr. Der Monsterlevel
folgt aus der Tiefe und wird nicht mehr gelesen.

**Die Mini-Karte** (`mine.py`, `minimap.py`, Peter:
"eine Art Mini-Map von unserer Mine […] Reines Eye-Candy", und: "Die
seitliche Lage der Knoten bekommen wir doch aus der Minenkarte"). Es wird
kein Verlauf erkannt, sondern Gelb übertragen: Die Karte ist ein Raster,
auf dem Schacht liegen die Knoten exakt 130 Pixel auseinander (bei 1440
Pixeln Höhe, herausgezoomt 65), und eine Reihe ist eine Tiefe. Die gelben
Pixel landen in einem Raster mit zehn Punkten je Tiefe ab Schachtmitte,
zwei Bilder passen dann unabhängig von Zoom und Ausschnitt aufeinander, und
Zusammensetzen heißt Vereinigen.

- *Schacht:* die senkrechte Linie, die in gleichen Abständen von Knoten
  unterbrochen ist. Die Länge der Lücke muss zum Abstand passen, das hält
  Tooltip-Kanten heraus.
- *Ohne Schacht* (Karte zur Seite geschoben; Peters letzter Klick eines
  Ausflugs, dessen Weg deshalb fehlte) bleibt das Bild erst ein `Fragment`
  in Pixeln. `place` legt es in beiden Richtungen an die bekannten Knoten und
  Wege an, für beide Zoomstufen. Bedingungen: mindestens 20 Punkte und 40 %
  des Bildes bekannt, kaum Widerspruch, eine einzige Stelle, nichts über
  Tiefe 0. Geprüft an echten Bildern mit künstlich weggeschobenem Schacht:
  elf wurden angelegt, alle neun nachprüfbaren Tiefen stimmten; im Zweifel
  wird nichts übernommen.
- *Tiefe:* aus dem Tooltip, sein Knoten liegt genau unter seiner Mitte. Auch
  ein besuchter Knoten hilft; er nennt keine Kosten (`Tooltip.no_cost`) und
  zählt nicht als neuer. Ebenso wenig nennt sie ein noch nicht erreichbarer.
  Was von beidem, sagt die Karte (`_verbunden`, FALLSTRICKE #130): Zum
  besuchten führt ein gelber Weg, oder er zeigt die goldene Spirale; ein
  Ring allein beweist nichts, den bekommt beim Zeigen jeder erreichbare.
  Um einen unerreichbaren liegt keiner; das zählt nur, wenn der Tooltip
  nicht verschoben sein kann. Nur ein besuchter wird zum Standort, zum
  anderen führt der Klick nicht. Ohne Tooltip entscheiden die bekannten Seitenwege:
  der größere Teil muss passen, und zwar nur an einer Stelle. Ein bekannter
  Weg, der im Bild fehlt, spricht dagegen, außer Tooltip oder Bedienung
  verdecken ihn. Widersprechen sich beide, wird das Bild verworfen.
- *Bedienung:* Kerze, Info-Knopf, Vorrat und Säule haben stellenweise
  dasselbe Gelb. Ihre festen Plätze (`_BEDIENUNG`) werden ausgespart.
- *Geprüft* (2026-12-20) an elf Bildern: Die Wege lagen deckungsgleich auf
  den Linien des Screenshots, und die Knoten auf 72, 74 und 75 dort, wo die
  Ablesungen sie nennen. 30 bis 60 ms je Bild, im Hintergrund. Im ersten
  Lauf füllte Peter die Karte mit 20 Klicks von Tiefe 0 bis 79.
- *Skala:* rechts die Tiefe (blaugrün), links der Monsterlevel (rotbraun, Peters
  Wunsch), in denselben Zeilen.
- *Grund:* ein Verlauf von Schwarz nach Grün statt eines Bandes (Peters
  Wunsch). Maßstab ist `depth.shares`, der errechnete Wert einer Tiefe
  im Verhältnis zur besten, nicht die gemessenen XP/h: Die gibt es nur für
  Tiefen, auf denen man schon war. Das Grün folgt der dritten Potenz, sonst
  wären 80 und 100 % kaum zu unterscheiden; die Zahl selbst steht im Tooltip.
  Es ist satt statt hell, damit die Schrift darauf 4,5 : 1 behält.
- *Level:* Ein Aufstieg aus der Client.txt zählt sofort
  (`_active_character_level`), auch für Zonen-Tabelle und Zonen-Anzeige. Aus
  dem Abruf allein kam er erst mit der nächsten Veröffentlichung.
  Nach einem Programmstart kennt das Hauptfenster gar keinen Level, bis GGG
  Erfahrung liefert; das Delve-Fenster nimmt bis dahin den aus den jüngsten
  Delve-XP (`DelveWindow._stufe`), sonst fehlten Grün und bester Bereich.
- *Ablage* `delve-map-<Konto>.json`, eine Karte je Liga: der Liga des
  Charakters, der gerade spielt (`_active_league`), nicht der angezeigten.
- Der graue Schacht reicht immer von 0 bis zum tiefsten Schachtknoten, auch
  wo nie ein Bild war. Unter der nötigen Fensterbreite verschwindet die
  Leiste; sie darf deshalb nicht in die Mindestgröße des Layouts eingehen.

**Verschluckte Buchstaben:** Von "Depth:" und "Cost:" kam einmal nur "D" und
"C" an, der Knoten war verloren. `_ganze_woerter` stellt beide über ihre
Lage zu "Level" und "Sulphite" wieder her, die immer lesbar waren. Gesucht
wird der Tooltip seither zuerst bei anderthalbfacher Größe: In Originalgröße
drehte Windows das Bild manchmal leicht und verlor ganze Wörter.

**Zahlen, die nicht sein können:** "Depth: 38" kam mehrheitlich als 8 an;
passt die Tiefe nicht zum gelesenen Monsterlevel, gilt sie als nicht gelesen.
Und aus 56 Sulphite wurde 567, weil der Ausschnitt zwei Pixel in das
Gold-Symbol ragte: 116 statt 118 Pixel Breite lasen alle 23 Bilder richtig.
Die Kehrseite: Eine kurze Zahl wie "99" steht rechtsbündig dicht am Rand und
kam nur in einer von acht Lesungen an. Fehlt die Zahl, folgt deshalb ein
zweiter Anlauf in Schwarz-Weiß (`_ZAHL_SW`); an den 28 bisher gelesenen
Bildern ergab er nie eine andere Zahl.

Umgekehrt das Level falsch (2026-12-21): "Monster Level: 77" kam als 97,
97, 77 und gar nicht an, "Depth: 74" viermal richtig — die Prüfung strich
die richtige Tiefe. Passt eine der Level-Lesungen zur Tiefe, gilt seither
die Tiefe.

**Zweitmeinung: eigener Ziffernvergleich** (`digits.py`,
2026-12-21). Peters Einwand: "Wie kann es passieren, dass eine so
eindeutige Zahl nicht richtig gelesen wird? Wir haben einen festen
Bereich, die Zahlen bestehen immer aus dem selben Font, die Position der
Zahlen zum Tooltip Ursprung ändert sich nicht." Die Windows-Erkennung ist
für Fließtext gebaut und rät aus dem Zusammenhang; eine allein stehende
"74" liest sie oft gar nicht. Ein Schwellwert vor der Windows-Erkennung
half nicht (gemessen: schlechter, er löschte auch die grauen Beschriftungen,
an denen der Leser die Zahlen zuordnet).

Was trägt:
- **Stelle:** fest zur "Depth:"-Zeile, in Vielfachen der Zeilenhöhe. Die
  kommt aus der Bildhöhe (18 px bei 1440), NICHT aus dem Wortkasten: Den
  maß Windows bei 1,5-facher Vergrößerung 20,7 px hoch, das Feld rutschte
  nach rechts, und von "68" blieb die "8". Seither macht ein am linken Rand
  angeschnittenes Zeichen die ganze Zahl ungültig.
- **Farbe:** Beschriftungen grau (≤127), Zahlen weiß (254), Kosten gold
  (231, 180, 119). Weiß heißt alle drei Kanäle über 150 — gelbe Kartenwege
  scheinen durch den Tooltip und haben kaum Blau.
- **Zeichen:** zusammenhängende Flecken, nicht Spalten; "7" und "4" teilen
  sich Spalten.
- **Vergleich:** auf Höhe 16, Seitenverhältnis bleibt, mittig, 3x3
  weichgezeichnet, mittlere Pixeldifferenz. Ohne die Mitte glich eine
  schmale "1" eher einer "3".
- **Vorlagen aus der Schrift:** Peter legte Fontin Regular bei; damit wurde
  keine einzige Spiel-"1" erkannt (langer Anstrich im Spiel). Fontin
  SmallCaps und Bold von exljbris: 101 von 102 Spielziffern, die eine war
  ein abgeschnittener Messausschnitt. `tools/make_digit_patterns.py`
  zeichnet daraus 300 Muster (12–26 px) nach `digit_patterns.py`.
  Die Schriftdateien liegen nur lokal in `temp/` (gitignored): Die Lizenz
  erlaubt die Nutzung in Programmen, nicht die Weitergabe der Schrift.

Zusammengeführt wird in `ocr._zweitmeinung`: Fehlt eine Zahl, gilt
die andere; widersprechen sie sich, gilt keine (Log-Zeile mit beiden);
die eigene Lesung muss dieselbe Probe bestehen (Level passt zur Tiefe).
An Peters 9 Tooltip-Bildern: vorher 4 fehlende Tiefen und ein falsches
Level, danach eine fehlende Tiefe (dort fand der Tooltip-Finder ein
"Depth" in Nikos Dialogtext) und nichts Falsches. Zeit: ~25 ms je Tooltip.
Erprobt nur bei 2560x1440.

Seit 2026-12-26 liest er auch Azurite, Flares und Dynamit auf der Karte mit
(`read_supply`), weil Windows "11/12" oft ausließ und der Ring dann "?"
zeigte. Dieselbe Regel: Lücke gefüllt, Widerspruch heißt keine Zahl
(FALLSTRICKE #137).

**`/kills` mit demselben Klick** (`ui/game_command.py`, Peter: "Dürfen wir
nach Betätigen des Ring Buttons auch ein /kills an PoE schicken?"). Ab Werk
aus, Häkchen "Also send /kills". Es ist das Einzige, was PoE-VIEW2 je ans
Spiel sendet; eine Funktion für beliebige Befehle gibt es bewusst nicht.
Die Tabelle zeigt den Unterschied zur vorigen Ablesung, also Kills je
Knoten.

- Reihenfolge: Bild beim Drücken, `/kills` beim Loslassen. So steht der
  Chat nicht auf dem Bild.
- Enter, Text, Enter in EINEM `SendInput`, damit sich kein echter
  Tastendruck dazwischenschiebt. Im Spiel: 9 von 9 beantwortet, nach 0,1 s.
- Nur mit PoE im Vordergrund und ohne gehaltene Umschalttaste.
- Durch das Tippen meldete Windows die noch gehaltene Taste als neuen
  Druck (trotz `MOD_NOREPEAT`), der Ring kam sofort wieder und fing auch
  den zweiten Klick ab. Er wartet jetzt, bis die Taste wirklich los war.
- Zählt der Ring selbst, erinnert das Kills-Fenster im Delve nicht mehr
  (`_kills_reminder_wanted`): weder in der Basis noch je Abschnitt.
- War der Chat schon offen, schickt das erste Enter den Text darin ab und
  der Rest landet als Tasten im Spiel (von Peter mit "asdf" erprobt).
  Erkennen lässt sich das vorher nicht: In der Client.txt steht der Text
  erst, wenn er weg ist. Kommt binnen fünf Sekunden keine Antwort, sagt es
  die Rückmeldung.

Gegenprobe: 14 Sabotagen, für das Lesen vom Bildschirm weitere 11, für den
Ring weitere 17, alle gefangen.

---

### Frühere Ligen, Bilder und eine Datei je Mine

**Delve: frühere Ligen und Bilder.** Gespeichert war schon alles
(`delve-<Konto>.json`, `delve-map-<Konto>.json`), das Fenster zeigte aber
nur die Liga, in der gespielt wird. Jetzt steht links eine Liga-Auswahl
(laufende oben, folgt ihr; dann jede frühere mit Ausflügen, jüngste
zuerst; versteckt bei nur einer; unbekannte als "Unknown league"). Die
Mini-Karte zeigt die Mine der gewählten Liga (`MapStore.load(league)`),
der Ring schreibt weiter in die laufende.

**Mini-Karte: fester Maßstab, verschiebbarer Ausschnitt.** Bis 2026-12-29
schrumpfte die Karte, bis alles hineinpasste; nach zwei langen Seitenwegen
(26 Knoten nach links, 12 nach rechts) war die Mine kaum noch zu erkennen.
Peter: "Wir sollten den Zoom-Level der Minikarte nicht ändern, aber den
sichtbaren Ausschnitt mit der Maus verschieben können", dann: "Evtl auch ein
Mausrad-Zoom, aber in maßen." Jetzt gelten `SCALE` = 8 Pixel je Tiefe, bis
jemand am Rad dreht (4 bis 16, um die Stelle unter der Maus). Ziehen
verschiebt, höchstens bis zum Ende der Mine; Doppelklick stellt Maßstab und
Ausschnitt auf den roten Knoten zurück. Von selbst springt der Ausschnitt
nur, wenn ein neuer Knoten angeklickt oder die Liga gewechselt wurde
(`_stand`), nicht bei jedem Neuzeichnen des Fensters. Pfeile neben den
Überschriften zeigen, auf welcher Seite noch Wege liegen, die man nicht
sieht. Ausschnitt und Maßstab werden nicht gespeichert.

**Mini-Karte: eine Datei je Liga, Leeren nur von Hand.** Bis 2026-12-25
standen alle Minen eines Kontos in `delve-map-<Konto>.json` (eine Zeile,
ein Abschnitt je Liga), und der Rechtsklick bot "Clear this map". Peter:
"Wir sollten das explizit über eine manuelle Handlung auslösen … Ich bin
kein Fan davon sowas direkt per Klick löschen zu können." Den Abschnitt
einer Liga aus einer einzeiligen JSON-Datei zu schneiden, geht leicht
schief (ein Komma, und alle Minen sind unlesbar); eine Datei zu löschen
nicht. Deshalb `mine.map_path(konto, liga)` →
`delve-map-<Konto>-<Liga>.json` (Liga wie das Konto auf `[A-Za-z0-9#_-]`
gebracht, der echte Name steht zusätzlich als `league` in der Datei), und
`MapStore.clear` gibt es nicht mehr. `split_shared_file` teilt die alte
Datei bei jedem Zugriff, solange sie noch da ist, auf: Eine schon
vorhandene Liga-Datei gewinnt, danach wandert die alte nach `backups`
(`…vor-aufteilung-<Datum>.json`, wie beim Zonen-Katalog vor den
Lab-Läufen); scheitert das Schreiben, bleibt sie liegen und der nächste
Zugriff versucht es neu. Eine unlesbare alte Datei wird ebenfalls
beiseitegelegt. Die Mine liest `load()` bei jedem Zeigen neu von der
Platte, und `add()` auch — wer die Datei bei laufendem Programm löscht,
sieht die alte Karte bis zum nächsten Auffrischen, der nächste Ring-Klick
beginnt aber schon eine neue.
Damit das über das Season-Ende hält, hat jeder Ausflug ein Feld `league`:
`trips.refresh(…, league_at)` trägt es beim ersten Sehen ein, nur
echte Namen (nicht `unknown`, nicht "… (earlier)"), und ein Ausflug, den
die Client.txt neu liefert, behält es. Ohne das hieße "Covens" nach dem
Ende "Standard (earlier)", und die Mine, gespeichert unter "Covens",
fände sich nicht mehr. Bei Peter am 2026-12-25: 23 Ausflüge in Covens,
16 als "SSF Ruthless (earlier)", dazu "Standard (earlier)" und
unbekannte — die älteren lassen sich nicht mehr genauer benennen. Graph und Mini-Karte speichern
per Rechtsklick ein PNG (`ui/image_export.save_widget_image`): Dateiname
mit Art, Liga und Datum, der Dialog beginnt in Dokumente\PoE-VIEW2 wie
bei den Prioritätenlisten, danach im zuletzt benutzten Ordner.

### Die Erinnerung an die Ring-Taste (`reminder.py`)

Peter, 2026-12-29: "Beim Betreten der Minenbasis sollten wir ein
Erinnerungsfenster öffnen bzgl. der Hotkey- und Ring-Mechanik." Seit der Ring
`/kills` selbst schickt, schweigt dort die Erinnerung von PoE-VIEW2, und
nichts sagte mehr etwas.

- **Keine Frist.** Am selben Abend lagen zwischen Ankunft (01:38) und erstem
  Knoten (01:47) neun Minuten; nach 30 s wie bei `/kills` wäre das Fenster
  längst weg gewesen. Es endet mit der Taste, einem Klick darauf oder dem
  Verlassen der Basis. Vor anderen Programmen ist es nicht zu sehen.
- **Wieder da, wenn der Ring nicht benutzt wurde.** Nach Taste oder "Got it"
  ist Ruhe, bis man woanders gekämpft hat (wie bei PoE-VIEW2 §4.95).
- **Delve-Fenster zu:** Dann wirkt die Taste nicht. Das Fenster sagt es und
  hat einen Knopf dafür; geöffnet wird wie von selbst, ohne Fokus.
- **Nicht ohne Ring:** keine Taste gewählt oder keine Texterkennung.
- Es fehlt auf Bildschirmfotos (`hide_from_capture`), sonst läge es auf dem
  Bild der Taste über der Karte.

## 4.76.1 Client.txt-Viewer (`pvx_client_log`)

Peter, 2026-12-23: "Ich wollte mir gerade die Ereignisse um einen
bestimmten Zeitpunkt in einer Map anschauen, was dort alles passiert
ist." Mein erster Vorschlag, eine Gliederung nach Zonen-Besuchen mit
einem Feld "Go to time", fiel durch: "Keine Gliederung, eine
durchgehende Liste/Tabelle wäre mir lieber. Das Feld 'Go to time'
benötigen wir nicht, dazu haben wir ja die freie Suche, welche dann zur
entsprechenden Zeile springt. Gefiltert wird lediglich durch die
Kästchen." Neue Zeilen stehen oben. Vor dem Einbau lief eine
eigenständige Demo an seiner echten Datei ("ok, sieht gut aus").

**Arten statt Rohzeilen.** Gezählt an Peters Client.txt (151.665 Zeilen):
gut 85 % sind technische Meldungen. `parse.classify` ordnet jede Zeile
einer von zwölf Arten zu (Zone, Death, Level up, /kills, Atlas point,
Trade, Identify, Whisper, Chat channel, NPC / chat, System, Technical);
"Technical" ist anfangs aus. Zwei Fallen, beide in der Demo gefunden:

- Zeilen der Form "Name: Text" sind meist NPC-Sätze, aber je 6.858
  "Tile hash:" und "Doodad hash:" und 447 Grafikkarten-Zeilen sehen
  genauso aus — sie sind technisch.
- "Successfully allocated passive skill … name: Shaping the Mountains"
  sieht ebenso aus, ist aber für "was ist passiert" interessant: direkt
  nach einem Atlas-Punkt steht, welcher Atlas-Knoten es wurde. Das und
  Verbindungsabbrüche zählen als "System".

**Suchen springt, filtert nicht.** Beim Tippen (150 ms nach dem letzten
Buchstaben) zum neuesten Treffer, in die Mitte der Ansicht; Enter zum
nächsten älteren, Shift+Enter zurück, am Ende von vorn; daneben
"3 of 17". Gesucht wird in Zeit, Art und Text, ohne Groß/klein.

**Kein Filtermodell.** Das Modell führt die Liste der sichtbaren Zeilen
selbst (`_visible`, neueste zuerst) und zu jeder Zeile einen
vorbereiteten Suchtext. Bei 150.000 Zeilen ist ein Kästchen eine
einfache Schleife und die Suche ein Durchlauf über Zeichenketten statt
über `index().data()` je Zelle. Die ganze Datei lädt in gut einer
Sekunde.

**Live, ohne dass die Ansicht wegspringt.** Alle zwei Sekunden liest
`LogTail` nur, was dazukam — ganze Zeilen; eine angefangene wartet, eine
kürzere Datei (frische Client.txt nach einem Update) beginnt von vorn.
Neue sichtbare Zeilen kommen oben hinein. Liest man weiter unten, rückt
die Bildlaufleiste um ebenso viele Zeilen weiter. Das setzt voraus, dass
sie in Zeilen zählt: `ScrollPerItem` ist deshalb ausdrücklich gesetzt
(nativ unter dem windows11-Stil geprüft).

**Farben gerechnet**, je für dunkles und helles Design (`parse.KINDS`):
auf beiden Zeilenstreifen mindestens 5:1, nativ gemalt gemessen
5,6–13,8:1. Zonen und Tode fett, aber nur in der Textspalte — fett in
der Zeitspalte schnitt die Uhrzeit ab, wie auch `ResizeToContents`, das
nur die beim ersten Zeichnen sichtbaren Zeilen misst. Die beiden ersten
Spalten haben deshalb feste Breiten nach der Schrift.

**Gemerkt** werden die Kästchen und die Fenstergröße
(`extras/client_log/…`). **Nichts gespeichert** wird vom Inhalt: Chat und
Whisper enthalten Namen anderer Spieler.

Tests in `tests/test_client_log.py` (48: Einordnung, Nachlesen, Tabelle,
Suche, Kästchen, Mitlaufen, Fenster öffnen/schließen, Modul an/aus,
Einstellungen, Menü). Gegenprobe 27 Sabotagen; eine (Shift+Enter springt
vorwärts) hielt zuerst, weil vor und zurück bei zwei Treffern auf
derselben Zeile landen — jetzt mit drei.

## 4.80 Atlas als Bild (`pvx_atlas`)

Peter, 2026-12-23: "danach als neues Modul den Atlas in einem eigenen
Release"; am 2026-12-25 zum Entwurf mit seinem echten Stand: "Entwurf
passt", die Sonderknoten "auch mitnhemen", "Ja, Seasons aufheben" und
"Bitte auch die Delve-Daten aufheben, die Delve-Grafik/Mine per
Rechtsklick als Grafik speicherbar machen".

**Die Lage** kommt aus der Atlas-Grafik von poedb.tw, derselben Seite wie
`atlas.MAPS`/`TIERS` (§4.75). Die Seite zeichnet den Atlas als SVG: je
Knoten ein `<text x= y=>` mit Namen und einer Klasse, je Verbindung ein
`<line>` (doppelt, einmal mit `class='green'`). `tools/make_atlas_layout.py`
liest das und schreibt je Season ein Modul `layout_<season>.py` (Name, x,
y, Art; Kanten als Namenspaare). Für Covens (3.30): 185 Knoten — die 100
Karten, 23 Unique-Karten, 12 Sonderkarten (Guardians, Citadels, Vaal
Temple …), 25 Bosse/Begegnungen, 21 Liga-Gebiete ohne Linien, 4
Watchstone-Plätze — und 226 Verbindungen, 150 davon zwischen den 100
Karten; jede Karte hat mindestens eine. Das Werkzeug bricht ab, wenn eine
Karte aus `MAPS` fehlt oder ohne Linie bleibt. Die Klasse an der Schrift
ist bei poedb nur die Farbstufe, nicht die Kartenstufe (Cage steht als
`tier1`, ist aber Stufe 5) — die Stufe kommt weiter aus `TIERS`. Das
Hintergrundbild der Seite ist GGGs Grafik und wird nicht übernommen.
Zwei Namen kommen mehrfach vor (Forgotten Shrine ×3, Syndicate Hideout
×4), beide ohne Linien, also unschädlich.

**`layouts.LAYOUTS`** hält jede Season mit Lage, eine alte bleibt
stehen: Frühere Ligen zeichnen ihren eigenen Atlas. Schlüssel ist die
Season-Kennung aus `season_log` ("Coven"). Für die Seasons davor gibt es
keine Lage — poedb zeigt nur den laufenden Atlas —, sie tauchen in der
Auswahl nicht auf.

**Stand je Knoten** (`model.states`, ohne Qt):

- Karte: `done` mit Atlas-Punkt in dieser Liga und Season, `entered`
  betreten ohne Punkt, sonst `open`.
- Sonderknoten: `entered` oder `open`; sie geben keinen Punkt. Erkannt am
  Zonennamen in der Client.txt — an Peters Log am 2026-12-25 nicht
  nachprüfbar, er hatte noch keinen betreten (80 Namen, 0 Treffer).
  Heißt eine Zone im Spiel anders als bei poedb, bleibt ihr Knoten hohl.
- Watchstone-Plätze: kein Stand, nur Wegpunkt der Linien.

"Betreten" heißt in DIESER Season: `last_seen` der Zonen-Zeile zwischen
Beginn dieser und der nächsten Season. Die permanenten Ligen laufen über
Seasons hinweg; eine Grotte der Vorsaison ist im neuen Atlas nicht
betreten. Platzhalter-Zeilen der Zonen-Tabelle zählen nie.

**Das Fenster** (`window.AtlasWindow`): Liga-Auswahl (laufende Liga
oben, dann jede mit Punkten, jüngste zuerst, "Covens — 3.30"), Zähler
"Atlas 64/100 · 15 entered without a point", Legende, ⟳ Refresh. Das Bild
(`AtlasView`) zeichnet in den Koordinaten der Lage mal 1,6 und passt sie
ins Fenster ein; Mausrad zoomt um die Maus (1- bis 8-fach), Ziehen
verschiebt, Doppelklick zeigt alles. Tooltip: Stufe, Stand mit Zeit des Punkts, Besuche, Tode,
Durchschnittszeit, XP/h (`zone_table.xp_per_hour_text`, dieselbe Rechnung
wie die Spalte) und letzter Besuch. Rechtsklick speichert das Bild
(§ui/image_export).

**Suche, laufende Karte, Goldrand** (Peter, 2026-12-29). Was die Suche nicht
meint, wird mit 18 % Deckkraft gezeichnet, Treffer bekommen einen weißen Ring.
Der rote Ring steht frei um die laufende Karte (`model.CurrentMap`): Hideout,
Städte und Nebengebiete (`Map…`) lassen ihn stehen, jedes andere Gebiet nimmt
ihn weg. Startet PoE-VIEW2 mitten in einer Karte, nennt die Gebietskennung sie.
Nur bei der laufenden Liga. Der Goldrand (ΔE 33 zum Grün) steht an jeder
fertigen Karte: Den Atlas-Punkt gibt es für das Bonusziel, "fertig" und "Bonus
frei" sind dasselbe. Nach einem Zonenwechsel lädt das offene Fenster 400 ms
später neu, weil der Punkt erst nach der Zone im Log steht. Ringe schieben den
Namen ihres Knotens ein Stück weg. Die Legende steht unter dem Bild, neben
Suche und Stand wäre die Kopfzeile breiter als das Fenster.

**Was in der Karte ist** (`content_coven.py`, `Layout.contents`; Peter,
2026-12-29: "analog zum Ingame Atlas machen, da kann ich auch nach „Sulphite“
oder ähnlichem suchen"). Seit 3.30 enthalten bestimmte Karten IMMER Sulphite,
einen Smuggler's Cache oder vielleicht einen Forbidden Tome; dazu die Bosse fürs
Pantheon. Das Spiel zeigt es als Symbol am Knoten, die API kennt es nicht. Weil
es fest zur Karte gehört (Peter: "Die Symbole sind afaik fest"), steht es als
Liste je Season im Modul, ein Bild vom Bildschirm braucht es nicht. Abgelesen
aus Peters Bild vom 2026-12-29, Lage mal 2,56 traf alle 73 erkannten Goldringe
auf 2 Pixel; 34 Karten stimmen mit poewiki.net überein. Sanctuary und Fortress
lagen außerhalb des Bildes und stehen nur im Wiki.

Je Art eine Farbe wie im Spiel und eine eigene Form, dunkel umrandet, rechts
oben am Knoten; die Namen weichen ihnen aus. Die Suche kennt dafür eigene
Wörter ("sulphite", "heist", "solaris"), nicht den Tooltip-Text: "for" fände
sonst jeden Boss.

**Von selbst öffnen** (Peter, 2026-12-29: "beim Mappen automatisch öffnen
lassen"): bei der ersten Karte (`MapWorlds…`), ab Werk aus. Nicht im Hideout,
dort ist man auch zum Handeln. Selbst geschlossen bleibt es zu, bis man
woanders gekämpft hat; Nebengebiete einer Karte zählen nicht als woanders.

**Die Namen** (`labels.place`, ohne Qt; Peter, 2026-12-25: "Teilweise ist
die Beschriftung auch überlappend"). Zuerst stand jeder Name stur unter
seinem Knoten in einem 120 breiten Kasten: Nachbarn überdeckten sich,
"Absence of Patience and Wisdom" war an beiden Enden abgeschnitten. Jetzt
hat jeder Name 12 Plätze am Knoten und 36 abseits mit Strich, ein- oder
zweizeilig, und nimmt den billigsten: fremde Namen und Knoten sind teuer
(1000/600), Linien billig (0,25 je Pixel), unter dem Knoten kostet
nichts. Danach zieht reihum jeder um, bis keiner mehr gewinnt. Ein Strich
darf durch keinen fremden Knoten laufen — im ersten Versuch zeigte der von
"Twisted Distant Memory" auf "Augmented". Nebeneinander halten zwei Namen
9 Abstand, sonst lasen sich "Dungeon" und "Sepulchre" als einer.
Gleichnamige Nachbarn teilen sich einen ("Syndicate Hideout ×4"). Gemessen
mit Segoe UI: keine Überdeckung, ein Strich, 0,2 s, und das nur beim ersten
Zeigen einer Lage (die Plätze hängen nicht am Stand). Der Rahmen des Bilds
schließt die Namen ein. Schrift ohne Hinting: Es rundet jeden Buchstaben
vor dem Skalieren auf ganze Pixel, die Abstände wurden ungleich.

**Die Auflösung gespeicherter Bilder** (Peter: "Bitte die exportierten
Images in optimaler Auflösung exportieren"). `QWidget.grab` lieferte die
Größe des Fensters, die Mini-Karte also 164 Pixel breit. Jetzt zeichnet
`image_export.render_widget` neu mit `LONG_SIDE` = 4000 Pixeln an der
langen Seite; der Atlas (`AtlasView.image`) dabei immer ganz, gleich wohin
gezoomt ist — ein Ausschnitt lässt sich aus 4000 Pixeln schneiden. Ebenso
die Mini-Karte: `MineMapView.image` zeichnet eine eigene, so breit, wie die
Mine es braucht. Größe
der Dateien: Atlas 1,2 MB, Mini-Karte 85 KB, Graph 31 KB.

Farben gerechnet gegen den Grund #1b1f24: Schrift 13,3:1, erledigte
Namen 6,5:1, Sonderknoten 7,1–12,1:1. Offene Karten sind hohl mit grauem
Rand und heller Stufe: gefüllt grau hatte die dunkle Zahl nur 3,5:1.

Getestet: Lage (alle Karten, alle verbunden, Arten), Werkzeug (Namen,
doppelte Linien, Slot-Namen, Abbruch bei fehlender/unverbundener Karte,
erzeugtes Modul), Stand (done/entered/open, andere Liga, andere Season,
permanente Liga, Platzhalter, Slot), Auswahl (laufende oben, ohne Lage
weg, unbekannte Liga weg), Aufheben (Liga fest, unbekannt nachgetragen,
kein Schreiben ohne Neues, kaputte Datei), Fenster (Zähler, Wechsel,
Wahl bleibt beim Neuladen, Tooltips, Zoom um die Maus und Grenzen),
Modul (Reihenfolge des Ladens, Hinweis), Hauptfenster (Punkt übersteht
gekürzte Client.txt, Hinweis je Fall); Delve (Liga-Auswahl, Karte und
Leeren je Liga, Dateiname, Ordner, Endung). Gegenproben 16 + 10, alle
fallen. Nativ angesehen mit Peters echtem Stand (auf einer Kopie des
Datenordners): 64/100, 15 gelb, wie im Spiel.

## 4.82 Kingsmarch (`pvx_kingsmarch`)

Peter, 2026-12-26: "fang mit dem Dust-Wert an. Lass uns Kingsmarch
gemeinsam erforschen". Die Rekrutierung steht in
§4.84. Vorgeschlagen, nicht gebaut: Uhr und Lieferplaner — alle drei
brauchen den Bildschirm, denn die Client.txt nennt nur das Betreten von Kingsmarch, und
die API liefert keine Arbeiter, Erze oder Schiffe.

**Nur Uniques im Fenster.** Den Dust magischer und seltener Items zeigt,
soweit er feststeht, die Spalte der Item-Liste (§4.83).

**Fenster statt nur einer Spalte in der Item-Liste:** Die Summe der Auswahl (Dust, Preis, Felder von 120) braucht einen
eigenen Platz. Sortiert ist nach Dust je Chaos, sonst stünde Headhunter
oben. "(legacy)" steht am Namen, weil Zerlegen nicht rückgängig zu machen
ist und der Preis nur für die heutige Fassung gilt. Der Filter vergleicht
Zahlen, nicht die Anzeige ("40,180" läse `first_number` als 40,18).

**Liga-Auswahl** wie in Delve und Atlas (Peter, 2026-12-27): Voreingestellt
ist die **gespielte** Liga (`_active_league`), nicht die im Hauptfenster
gezeigte; dieser Eintrag geht beim Ligawechsel mit. Darunter stehen alle
Ligen mit geladenen Items. `ExtraContext` bekam dafür `leagues`,
`league_items(liga)` (`ItemPlace`), `price_index(liga)` und `is_legacy`.
Preise lädt das Hauptfenster sonst nur für die gezeigte Liga,
`_price_index_of` holt fehlende einmal nach. Das Fenster sieht alle zwei
Sekunden nach, ob sich gespielte Liga oder Preise geändert haben, und liest
nur dann neu. Ohne Preise ist nach Dust sortiert, bis welche da sind; eine
selbst gewählte Sortierung bleibt.

Die Rechnung selbst (Formel, Tabelle, verdorbene Implicits) gehört zu
PoE-VIEW2 (dort §4.82), weil auch die Spalte der Item-Liste sie braucht.

## 4.84 Raulfs Arbeiter (`recruits.py`, `recruit_log.py`, `recruit_panel.py`)

Peter, 2026-12-21: "für Kingsmarch benötige ich unbedingt ein Tool". Ein
Tastendruck liest die Liste der Arbeiter, und neben jeder Zeile steht, wofür
sich der Arbeiter lohnt. Regeln wie beim Delve-Ring (§4.73): ein Druck, ein
Bild, nichts verlässt den Rechner, nichts geht ans Spiel.

**Ohne Windows-Texterkennung.** Das Fenster hängt immer an derselben Stelle,
also reichen feste Kästen: Kosten und Lohn liest der Ziffernvergleich aus
dem Delve (`delve_digits`), Berufe und Ränge gleichen kleine Raster ab
(`worker_patterns.py`, erzeugt von `tools/make_worker_patterns.py` aus
Peters Bildern). Berufe zählen nach Tinte je Feld, Ränge nach Korrelation,
weil es hinter den hohen Rängen golden leuchtet. Die Lage in der Waagerechten sagt der
Strich vor den Kosten; der linke Rand taugt nicht, er leuchtet unter der Maus.
Namen werden nicht gelesen, das Ergebnis steht ja neben der Zeile.

An sieben Bildern in 2560×1440 (46 Zeilen) stimmt alles; die
Vorlagen stammen allerdings aus denselben Bildern. Andere Auflösungen: §4.104.

**Die Schranke für Berufe war zu eng.** Im ersten Versuch im Spiel
(2026-12-27) blieben Schiff IV, Schaufel IV und Spitzhacke V unerkannt: Das
Leuchten verändert den Umriss, und die Vorlagen kannten von den hohen Rängen
nur Hammer IV. Bis 0,20 weicht ein Symbol von den Vorlagen aus anderen Rängen
ab, erlaubt waren 0,12, jetzt sind es 0,25. Verwechselt wird auch so keins:
Auf 64 Bildern, je dreimal in verschiedenen Auflösungen, lag der falsche nie
vorn. Am knappsten ist es zwischen Spitzhacke und Hammer; eine Spitzhacke IV
blieb ungelesen, weil 0,0003 zum verlangten Vorsprung von 0,05 fehlten. Er
beträgt jetzt 0,02. Nur im hellsten Farbkanal zu messen, brachte nichts.

**Rang V verrät der Ring, nicht die Zahl.** Ein Schiff V wurde als IV gelesen:
Das "V" steht je Beruf an einer anderen Stelle, und der Schiffsrumpf daneben
sah aus wie das "I". Der goldene Ring um das Symbol trennt sauber: Von 21
Punkten darauf sind bei Rang V mindestens 12 golden, sonst höchstens 7.
Gemessen ist das erst an drei Symbolen (Spitzhacke, Schiff, seit dem
2026-12-29 Mapping), deshalb hebt das
Programm Bilder von Angeboten mit Rang V auf wie die, auf denen etwas fehlte
(`delve-unread`, Vorsilbe `recruits`).

**Zahlen brauchen zwei gleiche Ablesungen** bei verschiedenen Schwellen (§4.104).
Hängt die letzte Ziffer am Schrägstrich, gilt die Zahl nicht (aus 581 wurde 58), ebenso
Kosten, die nicht bis zum Gold reichen, oder nur aus einer Ziffer bestehen.

**Die eigenen Arbeiter** stehen rechts im selben Fenster, 756 Pixel weiter,
mit denselben Zeilenmaßen; statt der Kosten zeigt das Spiel, was sie gerade
tun. Gesucht wird der kürzere Strich vor dem Lohn, auch wenn Raulf niemanden
mehr anbietet. Sie bekommen dasselbe Schild, nur schmaler. Gemerkt werden sie nicht, sie standen ja schon in Raulfs
Liste, und verglichen wird ohne die Kosten, sonst träfe jeder auf sich selbst.

**Das Workers-Fenster einer Station** (`workers.py`; Peter, 2026-12-27: "Im
'Workers'-Screen bräuchten wir dann auch ein Overlay") liest dieselbe Taste.
Symbole und Ziffern sind dieselben, stehen aber in Karten und mittig: Ihre
Zahl ergibt sich daraus, bei welcher Lage alle erkannt werden und daneben
nichts mehr steht. In der linken Liste
sitzen sie knapp einen Pixel weiter links; beim ersten Versuch im Spiel blieb
dort jeder Rang III ungelesen. Sucht man die Zahl nur einen Pixel weit, wird aus
einem verschobenen III sogar eine II, deren Striche sich mit zweien davon
decken. Drei Pixel weit gesucht gewinnt immer III, dafür knapper; die
gerechnete Lage darf dann um 1,5 Pixel nach beiden Seiten falsch sein, ohne
dass sich auf den Bildern etwas ändert. Den Ring sucht das Programm weiter nur
eng, der Schein von IV sieht verschoben aus wie der Ring von V. Welcher Beruf gefragt ist, sagt das erste Wort des
Titels ("Smelting Verisium", "Map Device 1"), verglichen als Raster. Schiffe
haben Eigennamen; ein fremder Titel gilt als Schiff, wenn alle an Bord und der
erste der Liste Shipping können (das Spiel sortiert passende nach oben).
**Grün heißt hier: soll an dieser Station arbeiten** (§4.86). Bei den übrigen
steht dabei, was sie besser können.
Die Schilder stehen neben dem Fenster, in den Karten ist kein Platz. An zehn
Bildern in 2560×1440 (61 Karten) stimmt alles, ebenso an zehn, die das
Programm beim ersten Versuch im Spiel selbst aufgehoben hat.

**Im Harbour** (Peter, 2026-12-27: "Und im Harbour sollten wir die Info-Anzeige
auch aktivieren") zeigt das Spiel dieselben Karten, 584 Pixel weiter links und 42
höher, vier statt sechs auf einmal; von der fünften ist nur der Kopf zu sehen, sie
bleibt weg. Gesucht wird dort erst, wenn kein Workers-Fenster da ist, der Beruf
ist immer Shipping. Wer schon an Bord ist, steht links in der Karte des
Schiffs und wird nicht gelesen. Wer nicht segeln kann, bekommt "no rank in
Shipping" statt "cannot do": Peter hat eine Farmerin an Bord geschickt, das Spiel
lässt es zu.

**Was es bringt** (`output.py`; Peter, 2026-12-27: "ob sich das rentiert mit
diesem Arbeiter oder ob der Arbeiter lieber idlen soll"). Der gemeinsame
Maßstab ist der Shipment Value, denn verschickt wird am Ende alles; beim
Schmelzen zählt nur, was der Barren mehr wert ist als das Erz. Geteilt durch
den Lohn ergibt das eine Zahl, die quer über Schürfen, Schmelzen und Ernten
gilt: Gute Arbeiter bringen um die 30 je Gold, Fehlbesetzte 2 bis 11. Anschaulicher
ist, was 1.000 Barren an Lohn kosten; das steht auf den Schildern ("gold/1k"),
beides steht in den Tabellen. Wer arbeiten soll, entscheidet keine feste
Grenze, sondern der Vergleich unter den eigenen (§4.86). Fürs Segeln,
Kartenlaufen und Entzaubern gibt es keine solche Zahl. Der gelesene Lohn steht auf
jedem Schild als Beleg, dass richtig gelesen wurde.

Die Menge hängt am Erz: 1.470 Crimson Iron, aber 367 Verisium je Stunde. Über
die Karte geöffnet, gilt für alle das Erz im Titel; beim Schmied in der Stadt
hat jede Karte ein eigenes Auswahlfeld. Ist es aufgebraucht, nimmt das Spiel
das wertvollste, das noch da ist, deshalb liest das Programm auch den Vorrat,
auf der Karte am linken Rand, in der Stadt an den Ziffern, die hinter dem
Fenster hervorschauen (die erste genügt: 0 oder nicht). **Amber und Bismuth
kennt es als Wort noch nicht.** Führt der Vorrat trotzdem auf ein einziges
Erz, gilt das; sonst steht statt einer Menge "about 23,000 value/h", und das
Bild wird für die nächste Vorlage aufgehoben.

**Eine 1 ist höchstens 12 Zeilen hoch.** Von einer blassen 3 blieb umgerechnet
nur der senkrechte Teil, 319 wurde 119. Die 3 reicht unter die Zeile und ist
deshalb höher.

**Der Hammer ist Smelting, das runde Symbol Mapping.** Zuerst war es
umgekehrt eingetragen. Aufgeklärt hat es Peters Bild vom Schmelzofen
(2026-12-27): Dort arbeitet jemand mit Hammer IV.

**Maßstab.** Eine Tabelle üblicher Löhne gibt es weder auf poewiki.net noch
auf poedb.tw noch in den Anleitungen. Verglichen wird deshalb mit den
Arbeitern, die man selbst schon gelesen hat (`kingsmarch-recruits.jsonl`, je
Liga, jeder einmal, für alle Konten gemeinsam: der Lohn hängt nicht am Konto), und zwar der Lohn für gleich viel Arbeit: geteilt durch
1 / 1,5 / 2,05 / 2,72 / 3,5 je Rang (poewiki.net, dort für Farmer und
Disenchanter belegt; beim Schmelzen passt Rang IV), bei Shipping und Mapping
durch den Rang selbst (§4.86). Unter fünf anderen gibt es
kein Urteil, grün ist das billigste Viertel, solange man selbst noch niemanden
mit dem Beruf hat (sonst gilt §4.86). Jeder Arbeiter tut immer nur
eins, also zählt sein bester Beruf.

**Der Reiter zeigt nur, was beim Anheuern hilft** (Peter, 2026-12-29: "Ich komme
mit dem Recruits-Tab nicht so richtig klar, was seh ich da und was hilft es
mir?"): Raulfs letzte Angebote, das Urteil vorn, das beste oben, daneben der
eigene Billigste. Die eigenen haben den Reiter "Your workers"; wird eine Station
gelesen, bleiben die Angebote stehen. Mindestrang je Beruf und "Leave idle if
another is" sind weg ("benötigen wir eigentlich nicht, oder? Wir wollen ja so
hoch und günstig wie möglich"): Verglichen wird ohnehin der Preis je Rang, und
die 15 % stehen fest (`HIRE_BELOW`). Statt "best −13%" steht dort ein
Balken (`price_bar.py`; Peter: "mit links billig und rechts teuer"): von halb bis
viermal so teuer wie der eigene Billigste, logarithmisch, der Farbwechsel an der
Grenze des Urteils (`advice.limit`), ein Dreieck über dem eigenen Billigsten.
Derselbe Balken steht unten in den Schildern im Spiel (Peter, 2026-12-30: "Bau
doch auch die Balken ein"), die Prozentzahlen dort sind dafür weg. Ein Schild
nennt den Rang des Billigeren, wenn es ein anderer ist: "129/h is cheaper"
bei einem für 111/h war nicht zu verstehen. Darunter je Beruf und Rang der günstigste
verlangte Lohn, fett der Rang mit dem meisten fürs Gold. Die Mitte steht nur
im Tooltip: Bei 63 gelesenen Angeboten sind es je Feld höchstens 13, oft eins
bis drei, und die meisten können mehrere Berufe. Willems 907/h sind der Preis
fürs Mapping, nicht für Farming I.

**Eine Farbe heißt überall dasselbe** (`look.py`; Peter, 2026-12-27: "Bring auch
noch ein bisschen Farbe und Symbole in den Kingsmarch-Bereich"): grün mit ✅
anheuern oder arbeiten lassen, gelb mit ⚠️ hier zu teuer, rot mit 🚪
entlassen, im Fenster wie auf den Schildern. Das Symbol steht immer dabei, die
Farbe sagt also nie allein etwas. Die Schilder sind schmal: Mit Symbol passte
"leave idle, 1,789/h is 23% cheaper" nicht mehr, die Zahl steht deshalb im Balken.

**Die Schilder verschwinden beim ersten Klick und mit ESC** (Peter, 2026-12-30:
"Ich verlasse meistens die verschiedenen Stationen mit 'ESC'"), spätestens nach
30 Sekunden. Windows merkt sich einen Tastendruck bis zur nächsten Frage, ein ESC
von vorher wird deshalb beim Zeigen einmal abgeholt. Der Grund: Neu würfeln und anheuern ändern die Liste, und nachsehen darf das
Programm nicht von selbst.

**Die Listen der eigenen Arbeiter darf man scrollen** (`follow.py`; Peter, 2026-12-29:
"während des Mausrad-Scrollens die Infos mitwandern lassen"). Ein weiteres Bild
gibt es dafür nicht. Der Scrollbalken auf dem gelesenen Bild sagt, wie lang die
Liste ist (bei Raulf hat der Griff 4.450 Pixel geteilt durch die Zeilen, minus 2: 157 bei 28, 276 bei
16) und welche Zeile oben steht; sie rastet immer auf ganzen Zeilen ein, unten
bleibt eine leer. Danach zählt nur das Mausrad über der Liste, eine Zeile je
Rasten (Peter), an beiden Enden ist Schluss. Mit jeder gelesenen Seite kennt das
Programm mehr Zeilen; ungelesene haben kein Schild. Nach einem Klick kann die
Liste anders sein, dann fängt die Reihenfolge neu an, ebenso wenn Länge oder
Arbeiter nicht zusammenpassen. Ist der Balken nicht eindeutig, bleiben die
Schilder stehen wie früher. Über 40 Zeilen macht ein Pixel eine Zeile aus,
dort braucht es die gelesene Gesamtzahl ("28/90").

An den Stationen und im Harbour geht es genauso, "eine Karte pro Rasten" (Peter,
2026-12-30). Jede Liste hat ihre Maße (`Track`): Ganz unten zeigt Raulf sechs,
eine Station fünf, der Harbour vier. An einer Station wandert nur die Liste unter
der Maus. Nachgemessen an 15 Bildern von Peter, auch auf 1080, 1200 und 2160
Zeilen umgerechnet. Im Harbour ist die fünfte Karte angeschnitten, sie bekommt
kein Schild: Es stünde unter dem Fenster.

Das Mausrad kommt über Raw Input (`RIDEV_INPUTSINK`), nur solange Schilder
dastehen: Windows schreibt mit, das Spiel merkt nichts davon. Ein Haken
(`WH_MOUSE_LL`) hielte bei jeder Bewegung die Maus auf, wenn PoE-VIEW2 gerade
beschäftigt ist.

**Eine Taste für zwei Fenster.** Delve-Ring und Arbeiterliste haben beide
"^" voreingestellt. In Kingsmarch (Gebietskennung
`KalguuranSettlersLeague`) gehört sie der Liste, solange deren Fenster offen
ist, sonst dem Ring (`DelveWindow.key_free`). Ohne bekanntes Gebiet bekommt
sie, wer zuerst da ist; der andere sagt es in der Zeile neben der Auswahl.

## 4.85 Die eigenen Arbeiter als Tabelle (`crew.py`, `crew_panel.py`)

Peter, 2026-12-27: "Wir sollten in PV auch eine Tabelle mit unseren aktuell
rekrutierten Arbeitern anzeigen". Die API kennt sie nicht. Die Liste wächst
deshalb aus denselben Tastendrücken wie die Schilder (§4.84), je Liga, in
einer Datei je Konto (`kingsmarch-workers-<Konto>.json`): Raulfs rechte Liste und die Workers-Fenster der
Stationen zeigen sechs bis sieben auf einmal.

**Der Name ist ein Bild.** Er steht in Handschrift da, und gelesen wird sie
nicht; aufgehoben wird der Ausschnitt (rund 3 KB je Arbeiter).
Wiedererkannt wird ein Arbeiter an Berufen, Rängen und Lohn. Stehen auf einem
Bild zwei gleiche, sind es zwei; stehen sie auf verschiedenen, hält das
Programm sie für denselben.

**Das Namensbild fängt Lesefehler.** Am 2026-12-27 war bei einem Arbeiter
Shipping IV einmal als V gelesen, und er stand zweimal da: 21 statt 20 Leute,
also kein Rat zum Entlassen mehr. Stimmt der Lohn oder stimmen die Berufe samt
Rängen, werden jetzt die Namen verglichen (`same_name`), und bei gleichem
ersetzt die neue Ablesung die alte. Verglichen wird die schwarze Tinte, ein paar
Pixel gegeneinander verschoben, denn in Raulfs Liste sitzt der Name anders als
auf den Karten. An 67 Bildern deckten sich gleiche Namen zu 100 %, verschiedene
höchstens zu 84 %. Sehr lange Namen staucht das Spiel auf den Karten, dort bleibt
der Vergleich ohne Ergebnis und alles wie zuvor. Wer auf demselben Bild steht, bleibt immer zwei.

**Wer entlassen ist, zeigt sich nur an der Gesamtzahl.** Dass jemand auf einem
Bild fehlt, sagt nichts. Über der Liste steht aber "18/90": Sind so viele
innerhalb von 15 Minuten gelesen, gelten die übrigen als gegangen. Gezählt wird
erst ab dem Bild, auf dem sich die Zahl geändert hat oder ein Unbekannter
auftauchte (`since`). Ohne das traf es am 2026-12-27 den Falschen: Peter
entließ einen Kartenläufer Sekunden, nachdem er gelesen war, ausgetragen wurde
der billigste Schürfer, der am längsten nicht auf einem Bild stand. Nach jeder
Änderung muss die Liste also einmal ganz gelesen werden, bis dahin rät das
Programm nicht zum Entlassen. Ausgetragene bleiben
in der Datei (`gone`) und kommen zurück, sobald sie wieder auf einem Bild
stehen. In Raulfs Fenster ist diese Zahl größer gesetzt als die Löhne und wird
vor dem Vergleich auf deren Größe verkleinert. Ist sie nicht zu lesen, gilt die
letzte.

**Wo jemand arbeitet**, wissen nur die Workers-Fenster: Wer der Station
zugeteilt ist, steht rechts, und bei den anderen verrät die Breite der grauen
Schrift, ob dort "Idling" steht. In Raulfs Liste ist dieselbe Schrift zu blass
dafür, dort bleibt der letzte bekannte Ort stehen. Deshalb heißt die Spalte
"Last seen at".

**Eine Liga-Auswahl für alle Reiter** (Peter, 2026-12-27). Sie steht über
den Reitern und nennt auch Ligen, in denen nur Arbeiter gelesen wurden. Die
Taste liest immer für die gespielte Liga und schaltet dorthin zurück; die
zuletzt gelesene Liste steht nur bei ihrer Liga, sonst würde sie mit den
Arbeitern einer anderen verglichen.

**Derselbe Balken wie bei Raulfs Angeboten** (§4.84; Peter, 2026-12-29: "auch
bei den eigenen Arbeitern"). Die Spalte "Use" nennt deshalb nur noch den Rat, die
Zahlen und wo der Billigere arbeitet stehen im Tooltip.

Menge und Wert rechnen mit dem wertvollsten Erz (Verisium); welches gerade
dran ist, steht nur auf den Schildern. Eine unlesbare Datei wird nicht
überschrieben. An zehn Bildern kamen genau die 18 Arbeiter heraus, die das
Spiel nannte.

## 4.86 Wer arbeiten soll (`advice.py`)

Peter, 2026-12-27: "Für mich ist nur von Interesse, so wenig Gold wie möglich
auszugeben um den maximalen Ertrag zu bekommen, zumal die Arbeiter mehr Idle
sind als arbeiten". Aus einem Erz wird immer ein Barren, ein höherer Rang ist
nur schneller fertig, und wer nichts tut, kostet nichts. Also soll der
arbeiten, bei dem dieselbe Arbeit am wenigsten kostet. Eine feste Grenze ("ab
15 Shipment Value je Gold") gab es nur einen Abend lang: Sie sagte nichts
darüber, ob ein billigerer danebensteht.

**Die eigenen** bekommen eine Reihenfolge je Beruf ("use first", "use 2nd,
581/h is 2% cheaper"). Ist der Billigste um ein Drittel billiger, heißt es "too
costly", in jedem Beruf. Bis 2026-12-30 stand ab 15 % "leave idle" da. Peter: "warum
sollte ich die Arbeiter idlen lassen ... Ich könnte sie trotzdem noch einsetzen,
solange ich keine anderen Arbeiter habe, was würde mich das kosten?" An seinem Bild
(688 Crimson Iron, 313 Orichalcum) rund 170 Gold mit dem Billigsten, 201 oder 207
mit denen, die untätig bleiben sollten, dafür ein Drittel der Zeit. Statt des Namens steht der Lohn des Billigeren da, Namen liest das
Programm nicht.

**Auf dem Schiff und beim Kartenlaufen zählt der Lohn je Rang** (Peter, 2026-12-27: "Emelie Hutt
kostet viel zu viel im Verhältnis zu David Calmesnil, auch wenn er der einzige
5er ist sollten wir ihn nicht benutzen sondern eher nach neuen Arbeitern
Ausschau halten", danach fürs Kartenlaufen: "Bitte stelle alles so um").
Vorher zählte dort der Lohn selbst, nur gegen Arbeiter mit mindestens demselben
Rang, und der einzige Rang V war mit 957 je Stunde immer "use first". Das Risiko
hängt aber von der Summe der Ränge aller ab, die zusammen losziehen
(poewiki.net, Kingsmarch): Rang V für
957 sind 191 je Rang, Rang IV für 284 sind 71. Grün sind die sechs billigsten
je Rang, eine volle Mannschaft; wer danach kommt, ist "spare" (bis 2026-12-30 "only
for a second ship", Peter: "Was meinst du mit ...?"); ist der billigste um ein Drittel billiger, heißt es "too
costly", auch wenn an Bord Platz wäre (`_TOO_COSTLY`, bis zum 2026-12-29 die Hälfte).
Ein Angebot bei Raulf misst sich am Letzten der sechs.

**Zu lange Hinweise** bekommen eine kleinere Schrift, bis sie passen; auf Peters
Foto stand "254/h is 12% cheape".

**Raulfs Angebote** messen sich am billigsten eigenen: Was spart jede Stunde,
die der Neue statt seiner arbeitet, für dieselbe Menge, und nach wie vielen
Arbeitsstunden sind die Kosten wieder drin? Grün wird es bis 24 Stunden. Der
Reroll (2.000 oder 16.000 Gold) steckt nicht darin, der ist beim Lesen schon
bezahlt. Ein billigerer Seemann oder Kartenläufer mit niedrigerem Rang wird
nicht grün ("saves 120/h, but more risk"). Solange die Sechs nicht voll sind,
entscheiden die üblichen Preise (§4.84).

**Dunkelgrün 👌: taugt, falls man noch jemanden braucht** (`fair`; Peter,
2026-12-29: "einen dunkelgrünen Rahmen für die Worker benutzen, die OK sind").
Er spart nichts, worauf man warten möchte, nach dem Einstellen dürfte er aber
arbeiten: Der billigste eigene liegt nicht um die eingestellte Schwelle
darunter, bei Seeleuten und Kartenläufern nicht um ein Drittel
(`_TOO_COSTLY`). Bis zum 2026-12-29 galt dort die Hälfte;
Peter zu Mapping V für 3.807/h, 761 je Rang gegen eigene 447: "eher viel zu teuer im
Vergleich zum günstigsten". Die 22 bis dahin notierten Kartenläufer verlangten
447 bis 1.094 je Rang, die Mitte lag bei 718. Wer Gold spart, bleibt grün. Kann es
noch keiner der eigenen, zählt, ob er billiger ist als die Hälfte der bisher
gelesenen Angebote. Rahmen #1f7a2e: 3,3 : 1 zum Schild, ΔE 20 zum hellen Grün.

**Rot ❌: nicht anheuern** (`overpriced`; Peter, 2026-12-29: "mit rotem Rand. ...
Die beiden wären Geldverschwendung. Lieber noch weitere Male neu rollen"). Bis
dahin waren sie nur grau. Rot wird, wer im genannten Beruf nicht taugt und in
JEDEM gesuchten Beruf mindestens um die eingestellte Schwelle teurer ist als der
billigste eigene. Kann einen der Berufe noch kein eigener oder war einer nicht
zu lesen, bleibt es grau. Hält er in einem anderen Beruf mit, wird dieser
genannt; "Platz in der Mannschaft" reicht dafür nicht, sonst wäre der Seemann
für 838/h als Kartenläufer mit Rang I "OK". An Peters 57 gelesenen Angeboten:
9 grün, 32 dunkelgrün, 16 rot.

**Auch ohne Erz wird verglichen** (Peter, 2026-12-27: "Emelie Hutt ist doch viel
zu teuer, oder?", "Unser Tool zeigt mir aber einen grünen Rahmen an"). Bis
dahin war jeder grün, sobald nichts mehr abzubauen war ("no ore left, costs
nothing"). Das stimmte für den Moment, aber wer zugeteilt bleibt, arbeitet mit
dem nächsten Erz wieder. Dass gerade niemand kostet, steht jetzt nur in der
Statuszeile; an seinem Bild sind es statt sechs grünen einer, Adam mit 366/h.

**Genannt wird der Beruf, in dem jemand gebraucht wird** (`needed_for`). Vorher
stand immer der übliche da, und ein guter Seemann hieß "leave idle", weil er
auch schmelzen kann und andere das billiger tun. Seit dort die weitere Grenze gilt,
passen oft mehrere Berufe; genannt wird der, in dem er dem Billigsten am nächsten ist. Ist er in keinem Beruf
günstig, wird auch keiner empfohlen.

**Entlassen** (`dispensable`; Peter, 2026-12-27: "Infos zum Releasen der Worker
(Warnung: zu teuer)"). Rot wird nur, wer in JEDEM seiner Berufe zu teuer ist:
Ein anderer eigener ist um ein Drittel billiger, in allen Berufen dieselbe
Grenze. Der Billigste je Beruf ist es also nie, und man kann allen Hinweisen auf
einmal folgen. Bis 2026-12-30 genügten außerhalb von Segeln und Kartenlaufen
die 15 % von "leave idle". Das traf bei Peter sechs von sieben Untätigen, darunter
Mining I für 102/h neben dem billigsten für 86 je Arbeitsstunde ("Bin mir nicht
sicher..."). Untätige kosten nichts (seine 4.290/h waren genau die Löhne der elf,
die an Mine, Schmelze und Entzauberung arbeiteten), ein neuer kostet wieder
Anwerbegold. Mit einem Drittel trifft es von ihnen keinen. Entlassen ist endgültig, deshalb
schweigt das Programm, bis so viele Arbeiter gelesen sind, wie das Spiel nennt:
Sonst wäre der "billigere andere" womöglich schon auf See geblieben. Ob das Spiel
beim Entlassen etwas verlangt oder erstattet, steht in keiner Quelle.

Verglichen wird mit allen, die einmal gelesen wurden (§4.85). Ob der
Billigere gerade woanders arbeitet, sagt nur die Tabelle, soweit bekannt
("now Farming").

## 4.94 Forschungsfahrten (`shipping.py`, `visit.py`, `shipping_panel.py`)

Peter, 2026-12-27: "Ich möchte ungern fertiges Wissen aus dem Wiki hier
einsetzen. ... Dadurch könnten wir hier sozusagen ein 'Minigame' unterbringen:
Du als Auftraggeber gibts vor, was der Spieler in welcher Menge wohin liefern
soll ... Aber das Wissen muss der Spieler sich erarbeiten." Welche Ware in
welchem Hafen was bringt, steht deshalb nirgends in diesem Repo, auch nicht
in Tests oder Kommentaren; deren Ergebnisse sind erfunden.

**Aufträge** (`orders`). Drei stehen zur Wahl, in verschiedenen Häfen und mit
verschiedenen Waren. Ohne gelesenes Lager nennt der Auftrag nur den Shipment
Value, den das Spiel beim Beladen zeigt, mit Lager auch die Mengen (§4.98). Ist von einer Ware
in diesem Hafen schon etwas bekannt, fährt sie neben einer unbekannten mit;
das spart die eigene Fahrt für den zweiten Beweis (60 Felder in unter 100
statt 120 Fahrten, mit einer erfundenen Welt durchgespielt). Dust bleibt weg.

**Wissen** (`knowledge`). Eine Fahrt ergibt eine Vermutung, zwei einen
Beweis. Allein an Bord zählt immer; bei gemischter Ladung gehört, was keine
bekannte Ware erklärt, der einzigen unbekannten, sonst bleibt es eine offene
Frage. Kommt etwas mit einer Frucht und mit einem Metall, liegt es am Hafen
selbst (letzte Zeile der Karte). Nichts bekommen zählt nie als "gibt es
nicht": Bei kleinen Ladungen ist vieles Zufall. Uniques zählen nicht, sie
belohnen erfüllte Wünsche des Hafens. Widersprechen die letzten beiden Fahrten
allem davor, warnt das Feld; umgeschrieben wird nichts.

**Ohne Tippen** (`visit.py`). GGG zeigt das Inventar erst beim Zonenwechsel.
Verglichen wird also der Stand nach der Ankunft in Kingsmarch mit dem ersten
neuen nach dem Verlassen. Der darf kommen, bis eine Zone mit Beute wieder
verlassen wird; Städte und Hideout zählen nicht. Mit `/hideout` und
`/kingsmarch` (Peters Weg) ist man oft schon zurück, bevor er da ist, dann wird
noch gegen den Anfang des vorigen Besuchs verglichen. Jeder Besuch ergibt einen
eigenen Eintrag. **Ein Schiff kann mehrere Gänge brauchen** (Peter: "dass man
nicht nur einmal zum Identifizieren ins Hideout portet"): Solange es offen
ist, bekommt es jeden weiteren; "Last trip was another ship" gibt den letzten
zurück. Im Hideout wird dazwischen eingelagert, deshalb ist der Stand von dort
nur ein vorläufiger Anfang, bis in Kingsmarch ein frischer kommt. Was vorher in einem Fach lag, zählt nicht, Stapel zählen
nach Menge. Kurz nach der Ankunft kommt manchmal noch der Stand von davor,
deshalb gilt bis 60 s der jeweils letzte als Anfang. Er kann auch den ganzen
Besuch über veraltet bleiben: Am 2026-12-30 zeigte er noch die vorige Ladung,
die schon in der Truhe lag, und von 29 neuen Stück blieben 4 übrig, weil die
alten derselben Sorten abgezogen wurden. Abgezogen wird deshalb nur ein Stapel,
dessen Kennung danach noch im Inventar ist. Der Preis: Wer zwei alte Stapel zu
einem zusammenlegt, sieht einen davon als neu und klickt ihn weg. Bestätigt wird von Hand:
Zwei in EINEM Besuch geleerte Schiffe lassen sich nicht trennen. Der
Vergleich läuft auch ohne offenes Fenster (`live.py`). Bei Peters
erster Fahrt (2026-12-28) war der neue Stand zwei Sekunden nach dem Verlassen
da, und alle 13 Stapel aus dem Belohnungsfenster stimmten.

**Nicht alles Neue kommt vom Schiff** (Peter, 2026-12-28: "Das Reenter in
Kingsmarch hat den Shipping-Event getriggert, ist aber Map-Belohnung"). Jeder
Eintrag merkt sich, wann Kingsmarch verlassen wurde. Zu einer Fahrt passt er
erst ab ihrer Rückkehr (`may_be_from`, 3 Minuten Spielraum), ohne gelesene
Restzeit ab der Abfahrt. Sonst stünde die Beute der Karten nicht nur zu früh
da, sie ginge später auch mit an das Schiff. Ist schon eines zurück, lässt sich
beides nicht unterscheiden: Dafür gibt es "Not from a ship". Der Eintrag bleibt
dann für den Reiter "Maps" stehen (§4.101).

**Das Logbuch** gilt über Ligen hinweg, für Ruthless ein eigenes. "New
chapter" leert die Karte, nicht die Datei (Regel: verworfen wird nur von Hand);
Schiffe auf See kommen mit. Ist die Datei unlesbar, wird nie geschrieben.

## 4.97 Was ein Hafen sich wünscht (`ports.py`)

Peter, 2026-12-27: "Und auch die Boni der einzelnen Häfen beim Mouse-Over
erfassen". Steht die Maus im Harbour auf einem Hafen, nennt das Spiel bis zu
drei Waren, die gelieferte und die gewünschte Menge und den Bonus. Dieselbe
Taste wie für die Arbeiter liest das: ein Druck, ein Bild. Liegt das Fenster
über der Liste der Crew, gewinnt es, denn dorthin zeigt die Maus.

**Wörter von Windows, Zahlen selbst.** Das Fenster steht je Hafen woanders,
ein fester Kasten reicht also nicht; Ausgangspunkt ist das Wort "Favoured".
Windows' Texterkennung liest die Namen auch von Waren, zu denen es noch kein
Bild gibt, macht aber aus "+80%" ein "+800/6". Zahlen liest deshalb der
Ziffernvergleich (§4.104) im roten Farbkanal: Dort ist
das Grün des Bonus so dunkel wie das Schwarz. Jede der drei Zahlen einigt sich für
sich. Fehlt auf dem ganzen Bild ein Wort,
wird der Ausschnitt noch einmal gelesen. Ohne die Texterkennung geht es nicht,
dann bleibt es bei der Liste.

An Peters sechs Bildern in 2560×1440 stimmen alle 54 Felder, ebenso alle sechs
Häfen beim ersten Versuch im Spiel (2026-12-27). **Alle gelieferten Mengen waren noch 0.** Wie das Spiel Platz für eine
größere Zahl schafft, ist nicht bekannt; was bis an den Rand des Feldes
reicht, gilt als abgeschnitten, und ein Bonus ohne Prozentzeichen gilt nicht.
Unvollständige Bilder hebt das Programm auf (`delve-unread`, Vorsilbe `port`).

**Gemerkt** wird je Konto, Liga und Hafen der letzte Stand
(`kingsmarch-ports-<Konto>.json`). Die Wünsche lassen sich im Spiel neu
würfeln, deshalb steht überall dabei, wann gelesen wurde.

**Gezeigt** wird er am Auftrag, in der Karte und auf dem Schild unter dem
Fenster, dort zusammen mit dem, was der Spieler selbst schon herausgefunden
hat. Unter gleich guten Forschungsfragen gewinnt die mit dem höheren Bonus;
mehr wiegt er nicht, die Aufträge sollen die Karte füllen (§4.94).

**Das Risiko einer Fahrt** wird noch nicht gelesen, ist aber lesbar: Der
Balken neben jedem Schiff ist bei 1440 Zeilen 286 Pixel hoch und füllt sich von
unten rot. An Peters Bild sind es 100 Pixel, der Tooltip des Spiels nennt dazu
35 %. Laut diesem Tooltip ändert das Risiko nichts daran, ob Crew verloren geht oder
das Schiff gekapert wird. Dieselbe Ladung (Wert 6.064) hatte ohne Crew 100 %
(Peter), mit einer Farmerin ohne Shipping 35 % und mit einem Seemann IV 0 %.
Jeder an Bord senkt es also, auch ein Fachfremder; alle müssen trotzdem nicht
mit: Jeder kostet die ganze Fahrt lang Lohn. Auch bei der Ladung eines
Auftrags (Wert 50.000) reichte ein einziger Seemann IV, der Balken blieb auf
allen drei Schiffen leer.

## 4.98 Das Lager und Mengen in den Aufträgen (`stock.py`, `shipping.orders`)

Peter, 2026-12-27: "Ja bitte, bau das Lesen des Lagers ein". Ist im Harbour
"Prepare Shipment" offen, liest die Taste die rechte Spalte: fünf Erze, fünf
Barren, fünf Früchte, Dust. Auch was fehlt, steht dort mit 0, die Zeile sagt
also, welche Ware es ist. Geladenes ist mitgezählt. Steht zugleich die Maus auf
einem Hafen, wird beides gelesen.

**Das Papier wird nach rechts unten halb so hell** (135 auf 67), feste Schwellen
lasen dort nichts mehr. Gemessen wird deshalb der Anteil an der Helligkeit des
Papiers in derselben Spalte. An beiden Bildern in 2560×1440 stimmen alle 32
Zahlen (andere Auflösungen: §4.104). Eine leere gilt nicht als 0, sondern als nicht lesbar, und das Bild
wird aufgehoben (Vorsilbe `stock`). Gemerkt wird je Konto und Liga der letzte
Stand (`kingsmarch-stock-<Konto>.json`); die Datei teilt sich den Code mit
den Hafenwünschen (`shared/league_file`).

**Was geht, geht vor.** Die Werte je Stück zeigt das Spiel selbst (379
Crimson-Barren = 6.064). Zuerst kommen Aufträge, für die das Lager reicht und
die eine Antwort geben: eine Ware allein, oder aufgefüllt mit solchen, von denen
aus diesem Hafen schon etwas bekannt ist. Danach zwei unbekannte zusammen, die
klären sich erst mit einer späteren Fahrt. Reicht auch das nicht, steht am
Auftrag, wie viel da ist. Von jeder Ware müssen mindestens 10.000 Wert an Bord,
mit ein paar Stück sagt die Fahrt nichts. Gerechnet wird genau auf die 50.000,
die ein Hafen mindestens nimmt, Barren vor Erz, und jeder Auftrag bekommt seinen
eigenen Teil: Alle drei lassen sich zugleich laden.

**Nach dem Ablegen** wird abgezogen, was das Schiff laut seiner Karte mitnahm
(§4.99). Wurde die nicht gelesen, weiß niemand, wie viel es war: Dann zählen
seine Waren erst wieder, wenn das Lager neu gelesen ist. Die übrigen Aufträge
bleiben stehen, solange sie sich laden lassen. Neben dem Fenster steht nach dem
Tastendruck, was wohin soll.

**Das Schild kommt auch ohne offenes Lager**, sobald ein Schiff im Harbour
liegt (Peter, 2026-12-28: "Solange noch ein Schiff unterwegs ist, habe ich keine
neuen Info Boxen im Harbour"): mit dem zuletzt gelesenen Stand abzüglich des
Verschifften und mit der Uhrzeit. Reicht die Ware nicht für alle Schiffe im Hafen,
steht das dabei. Liegt keins da, bleibt es weg.

## 4.99 Schiffe auf See und die Uhr (`ships.py`, `clock.py`)

Peter, 2026-12-27: "Ja bitte, bau das so, Bild vom Harbour anbei". Im Harbour
stehen links drei Karten, je Schiff Hafen, Ladung und Restzeit. Die Taste liest
sie mit, auch zusammen mit Lager, Hafenfenster oder Crew-Liste, und trägt die
Fahrten ein. "Sent" bleibt für alle, bei denen das Lesen nicht geht.

**Lesen.** Zustand und Hafen liest Windows' Texterkennung, Mengen und Restzeit
der Ziffernleser des Lagers (`paper.py`). Eine Ware verrät ihr Symbol: Rot minus
Grün und Grün minus Blau in 7 × 7 Feldern; Papier ist grau und zählt so nichts,
egal wie hell. Die Vorlagen erzeugt `tools/make_goods_patterns.py` aus "Prepare
Shipment", wo die Zeile sagt, welche Ware es ist. An Peters Bild wich die
richtige um höchstens 3,5 ab, die nächste um mindestens 5,6. **Bisher nur an
fünf Barrensorten auf drei Schiffen gesehen**, Erz und Früchte noch nicht, und
auch nicht, wo eine dritte Ware steht: Zeilen werden deshalb gesucht statt
gerechnet.

**Nicht raten.** Fehlt Zustand, Hafen oder eine Ware, wird das Schiff nicht
eingetragen, nur gemeldet und das Bild aufgehoben (Vorsilbe `ship`). Fehlt nur
Restzeit oder Menge, zählt die Fahrt ohne sie. Ein zurückgekehrtes, noch
volles Schiff heißt "Returned", darüber liegt ein Pergament mit dem Hafen und
dem Knopf "Rewards"; es ist nicht mehr auf See und wird übergangen.

**Dieselbe Fahrt** (`shipping.note_ships`) ist es bei gleicher Liga, gleichem
Hafen, gleichen Waren und gleichem Schiff, solange die gemerkte Rückkehr nicht
vorbei ist; sonst ist es wieder ausgelaufen. Eine neue gilt als kurz vor dem
Lesen abgefahren: Einem Lager vom selben Tastendruck fehlt ihre Ladung schon.

**Die Uhr** sieht alle 20 s im Logbuch nach, nie auf dem Bildschirm (GGG: ein
Tastendruck, ein Bild). Sie läuft ab dem ersten Zonenwechsel oder dem Öffnen des
Fensters, auch wenn es danach zu ist, bis das Modul abgeschaltet wird. Ist ein
Schiff da: einmal Gong, Statusleiste und, wenn das Spiel vorn ist, 10 s ein
Schild, das ein Klick nicht verschwinden lässt. Ist es länger als 10 min da,
etwa beim Programmstart, nur die Statusleiste. "Gemeldet" steht im Logbuch,
nach einem Neustart kommt es also nicht noch einmal.

**Erste Rückkehr (2026-12-28, 01:33).** Die Zeit stimmte auf wenige Sekunden,
der Gong kam. Das Schild fehlte: `game_screen` ohne Argument aufgerufen, und der
Test stellte es mit derselben falschen Form nach. Jetzt läuft dort das echte.

## 4.100 Was eine Karte kostet (`maps.py`)

Peter schickte am 2026-12-28 Bilder vom Mapping-Fenster und nahm den Vorschlag
an, "keine Ahnung ob das was bringt". Vier Arbeiter ohne Mapping schafften eine
Karte der Stufe 1 zu 100 % in 22:32, bei 770 Gold je Stunde also für rund 290.
Ob weniger Leute billiger sind, soll der Vergleich zeigen.

**Der Tooltip** nennt Erfolg, Dauer und Todesrisiko; der Lohn fehlt. Den kennt
PoE-VIEW2 aus dem Workers-Fenster des Map-Devices, wenn die Taste dort gedrückt
wurde. Zeigt das Mapping-Fenster eine andere Zahl Arbeiter ("4/6"), gilt er
nicht. Diese Zahl liest der Ziffernleser, Windows übersieht "1/6" und "2/6"
(unter 1440 Zeilen nur Windows, sonst wurde aus einer 3 eine 5). Bleibt sie
offen, rechnet das Schild kein Gold aus. Zwei Devices mit gleich vielen Leuten lassen sich so nicht unterscheiden,
deshalb steht in der Statuszeile, von wann der Lohn ist. Gelesen wird zweimal,
einmal nur der Tooltip; was nicht übereinstimmt, bleibt offen. Fehlt die Zeile
mit dem Risiko ganz, gilt 0 %. Das ist eine Annahme, so ein Bild gab es nicht.

**Der Erfolg ist oft eine Spanne.** Peters Reihe vom 2026-12-28, dieselbe Karte
der Stufe 2 mit einem bis sechs Leuten: 13–40 % (30:39, 28 % Risiko), 31–94 %
(27:41, 11 %), 51–100 % (25:14, 1 %), 72–100 % (23:12, 1 %), 94–100 % (21:27, 1 %),
100 % (19:58, 1 %). Oben steht das Dreifache von unten, bis 100. Gerechnet wird mit
der Mitte; ob das Spiel gleichmäßig würfelt, ist nicht gemessen.

**Verglichen** wird je Stufe, was eine ganze Karte kostet: Lohn plus Risiko ×
2.500 Gold (`WORKER`: ein Reroll zu 2.000 und ein billiger Neuer), geteilt durch
den Erfolg. Ohne das Risiko gewänne die kleinste Mannschaft, die am ehesten
jemanden verliert. Zwei zu 228/h kosten je ganze Karte 168 Gold Lohn, mit einem
Dritten zu 254/h 268; mit Risiko sind es 608 gegen 302, und das bleibt so,
solange ein Verlust mehr als rund 600 Gold kostet.
Je Mannschaft zählt die letzte Ablesung (`kingsmarch-maps-<Konto>.json`). Was die Mods einer Karte
ausmachen, ist nicht bekannt: Ein fairer Vergleich braucht dieselbe Karte.

**Die Uhr** (§4.99) liest die Restzeit auf der laufenden Karte, weiße Ziffern
mit dem Ziffernleser, und zählt die belegten Fächer dahinter. Für die wartenden
gilt die Dauer, die dieselbe Mannschaft zuletzt im Tooltip hatte; ohne sie meldet
sich die Uhr nach der ersten. **Gesehen ist bisher nur EINE laufende Karte in
2560×1440**; in anderen Auflösungen bleibt die Restzeit leer (der Tooltip geht).

## 4.101 Was die Karten bringen (`map_loot.py`, `maps_panel.py`)

Peter, 2026-12-28: "Kartenbeute bitte mitschreiben". Was eine Karte kostet, sagt
§4.100; ob sie sich lohnt, erst der Ertrag. Der Reiter "Maps" stellt beides je
Stufe und Mannschaft nebeneinander, am Ende steht Chaos je 1.000 Gold.

**Woher.** Derselbe Vergleich wie bei den Schiffen (§4.94), derselbe Eintrag je
Besuch. Beide Reiter bieten ihn an, wenn er passt; wer ihn bestätigt, nimmt ihn
dem anderen weg. Für Karten passt er, wenn seit dem Ablesen einer Karte
(§4.100) deren Dauer vergangen ist und das nicht länger als drei Tage her ist.
Ohne abgelesene Karte wird nichts angeboten, es fehlten die Kosten. Was man
wegklickt, bleibt für das Schiff übrig. Ein 📦 am Reiter sagt, dass etwas wartet.

**Vorausgefüllt** sind die zuletzt abgelesene passende Mannschaft und die Zahl
der Karten: von der Uhr, wenn sie seit der letzten Eintragung abgelaufen ist,
sonst eine. Konnte seit der letzten Eintragung keine fertig werden, ist es der
zweite Gang derselben Karten: "more of the last ones", ohne neuen Lohn.
**Das Programm sieht nicht, wie viele Karten wirklich drin waren**, deshalb steht
die Zahl zum Ändern da.

**Der Wert** kommt von poe.ninja im Moment des Abholens und ist eine Untergrenze:
Was keinen Preis hat, zählt nicht mit, und kennt die Liga gar keine Preise,
steht dort ein Strich statt null. Der Lohn wird mit eingetragen, spätere
Ablesungen derselben Mannschaft ändern Altes nicht. Angehängt wird an die Liste in
`kingsmarch-maps-<Konto>.json`, ohne das Vorhandene zu deuten.

## 4.102 Was das Erz noch kostet (`work_cost.py`)

Peter, 2026-12-30: "Ich könnte sie trotzdem noch einsetzen, solange ich keine anderen
Arbeiter habe, was würde mich das kosten? ... Wir könnten so eine Kostenrechnung
auch im Spiel einführen." An Mine und Schmelze steht deshalb unter der Liste ein
Hinweis: Gold und Dauer für alles, was dort liegt, mit denen, die da sind, und
mit den günstigen Untätigen dazu.

**Die Rechnung:** Menge durch Rate je Erz (`output.ORES`) sind Arbeitsstunden mit
Rang I, geteilt durch die Summe der `WORK`-Werte aller, die dort sind, ist die Dauer,
mal der Summe der Löhne das Gold. An Peters Schmelze (378, 1.462, 1.862 und 490
Erze, einer mit Rang IV) kamen 4:10 heraus, das Spiel zeigte 4:08:07. Dort
kosteten vier Untätige mehr 3.510 statt 3.490 Gold, bei 55 Minuten. Erz, das
unterdessen dazukommt, fehlt; dann drückt man noch einmal.

**Gelesen** werden die Mengen unter "Town Resources", also nur auf der Karte von
Kingsmarch: In der Stadt schaut hinter dem Fenster nur die erste Ziffer hervor.
Dazu die Plätze unter dem Titel ("2/12"), auf einem Papier, das links dunkler ist,
deshalb gegen die hellste Stelle jeder Spalte gemessen. An sechs Bildern in 1440
und 2160 Zeilen alles richtig (1080: §4.104).

**Lieber nichts als etwas Falsches:** Ist nicht jeder gelesen, der dort arbeitet
(mehr als sechs, noch nicht gescrollt), steht nichts da. Untätig ist nur, bei wem
das auf einer gelesenen Seite stand; die gespeicherte Angabe kann veraltet sein.
Dazu kommen höchstens so viele, wie Plätze frei sind, die günstigsten zuerst und
nur solche mit ✅ (§4.86).

## 4.103 Gold über die Season (`src/pvx_gold`)

Peter, 2026-12-30: "Den Goldtracker machen wir wirklich am einfachsten übers
Inventar ... ohn Erinnerung oder sonstwas. ... Je öfter man den Stand holt, desto
genauer wird der Graph." Und nach dem ersten Versuch mit "^": "Können wir das nicht
abfangen? Beim Inventar öffnen einen Screen-Capture machen?" Die API von GGG nennt
den Goldstand nicht, und laufend mitlesen darf ein Programm nicht. Also ein Druck auf
die Inventartaste, ein Bild, ein Punkt.

**Lesen** (`reading.py`): Der Kasten hängt 820 Pixel vom rechten Rand (bei 1440
Zeilen), auch neben Kartengerät und Belohnungen. Gezählt wird nur Goldschrift auf fast
schwarzem Grund, die rechts an der richtigen Stelle endet und so viele
Trennzeichen hat, wie zu den Ziffern gehören; zwei Helligkeitsschwellen müssen
dasselbe ergeben. Ob der Kasten auch neben der offenen Truhe steht, ist nicht gesehen.

*Andere Auflösungen* (Peter, 2026-12-31: "wie können wir das Problem mit der Auflösung
beheben?"). In 1080 Zeilen stehen die Ziffern an derselben Stelle, ihre Striche sind aber
dünner und damit blasser: Die festen Schwellen von 1440 zerschnitten sie, es blieb stumm.
Jetzt gilt:

- Jedes Feld wird auf das Doppelte von 1440 gebracht (`FEIN`), auch ein kleineres.
- Die Schwellen sind Anteile zwischen dem Grund und der kräftigsten Stelle der Schrift.
  Gold auf Schwarz braucht höhere als Tinte auf Papier, darum zwei Reihen.
- Was sich berührt ("00", "56"), wird an der dünnsten Stelle getrennt, und nur, wenn
  danach jeder Teil für sich eine Ziffer ist (`shared/number_reading`, §4.104).

An Peters echten Bildern in 1920×1080 sind alle vier Werte richtig, in 800×600 (Ziffern
sieben Pixel hoch) kommt nichts. Seine 19 übrigen Bilder mit Gold oder Kasse, auf 1050 bis
2160 Zeilen umgerechnet: richtig, bis auf wenige stumme bei künstlich verschobenem Bild.
Dazu 5760 zufällige Werte, in Fontin gezeichnet: in 1080 Zeilen 95 bis 99 % gelesen, ab
1440 alle. **Falsch war nirgends einer.** Diese Probe fand, was die Bilder nicht zeigten:
In 720 Zeilen klebte "/h" aneinander, die 8 davor galt als Strich, und aus 12.518 wurde
1.251. Der Strich muss deshalb das höchste Zeichen sein.

**Die Inventartaste** (`game_keys.py`) steht in `production_Config.ini` des Spiels als
Tastencode von Windows, bei Peter `open_inventory_panel=6`, Maus 5. Nur diese eine
Zeile wird gelesen, und neu nur, wenn sich die Datei geändert hat. Umschalttasten
dahinter zählen nicht: Ein Bild zu viel findet nichts und schadet nicht.

**Mithören** (`live.py`): Solange das Spiel vorn ist, wird Windows alle 30 ms gefragt, ob
die Taste unten ist (`GetAsyncKeyState`), auch ohne offenes Fenster. Angemeldet wie bei
Delve und Kingsmarch wird sie nicht: Dann bekäme das Spiel sie nicht mehr, und mit
Maustasten geht es gar nicht. Raw Input wie beim Mausrad (§4.84) ginge, aber ein
Programm kann sich je Gerät nur einmal anmelden, Gold und Kingsmarch nähmen es
einander weg. Eine halbe Sekunde nach dem Druck entsteht das Bild, dann steht das
Inventar. Beim Schließen steht nichts da, und es passiert nichts. Eine Maustaste
zählt schon, wenn der Zeiger über dem Spiel steht: Das Spiel öffnet das Inventar dann
auch, ohne das aktive Fenster zu sein (Peter, 2026-12-30). Eine Taste der Tastatur
bekommt nur das aktive Fenster.

GGG erlaubt das Lesen "only once per manual key press". So ist es hier, bestätigt hat
GGG diesen Fall aber nicht. Darum das Häkchen im Fenster, dessen Tooltip sagt, was
geschieht. Öffnet das Spiel das Inventar selbst (Truhe), merkt es niemand; dafür die
eigene Taste, ab Werk keine. Nach "^" fragt Gold nicht mehr.

**Die Kasse von Kingsmarch** (Peter, 2026-12-31: "Wir könnten das Gold in Kingsmarch
auch noch im Gold-Modul berücksichtigen"). Eingezahltes Gold sah sonst aus wie
ausgegeben; weg ist es erst mit den Löhnen. Inventar und Karte gehen nicht zugleich auf,
deshalb löst die Taste der Karte ("v", `generic_league_key`) ein eigenes Bild aus, 0,8 s
nach dem Druck. Zahl und Münzen stehen dort zusammen mittig; stimmt die Mitte nicht,
fehlt eine Ziffer, und es gilt nichts. An Peters drei Bildern (1, 99.999, 100.000) richtig, auf 69
weiteren Vollbildern keine Kasse gefunden, wo keine ist. Im Spiel stimmten auch 96.724, 234.566 und 566.897.

*ADD und REMOVE:* Meist öffnet man die Karte, um einzuzahlen. Der eben gelesene Stand
wäre dann gleich falsch, und mit dem nächsten Blick ins Inventar fehlte das Gold im
Graphen. Ist die Karte gelesen, zählt deshalb ein Klick auf diese Knöpfe wie eine Taste,
ein Klick, ein Bild, die Summe bleibt. **Der Klick allein reichte nicht:** Beim ersten Versuch
im Spiel (2026-12-31) kam ein Einzahlen ohne gesehenen Klick, und 333.318 Gold zählten
doppelt. Von selbst wird die Kasse aber nur leerer. Ist sie voller, kam es aus dem Inventar;
das rechnet `_staende` beim Laden aus, in der Datei bleibt, was gelesen wurde. Hat das
Inventar seit der letzten Kasse schon abgenommen, ist das der Teil, der bereits fehlt.
Abheben sieht aus wie Löhne, das erkennt nur der Klick (Peter: "das geht alles über den
Klick auf die Remove Taste", Enter geht nicht). Es sind zwei: Der erste rechts auf "REMOVE" öffnet den
Regler, dann steht "REMOVE" links zum Bestätigen und rechts "CANCEL". Umgebucht
(`gold_log.moved`) wird nur beim Klick links nach einem rechts. Mit ESC geschlossen, bemerkt das der nächste
solche Klick: ein Bild ohne Karte, danach keins mehr.

*Der Verbrauch* (Peter, 2026-12-31: "den momentanen Verbrauch irgendwie berücksichtigen und
einzeichnen sowie auch das 'All work complete in:'"): Unter der Kasse stehen Lohn je Stunde und
Restzeit, sie kommen aus demselben Bild (`read_wage`, `read_left`). An den fünf echten Karten richtig, auf
69 weiteren Vollbildern nichts gefunden, wo nichts ist. Der Lohn gilt aber nur im Moment, wer fertig ist, kostet nichts mehr. Peters fünftes Bild (2026-12-31) zeigte
es: 10.007 Gold, 5.610/h und trotzdem "Treasury empty in: 08:37:30" statt 1:47. Eine gerade Linie zöge
über Nacht das Sechsfache ab. `gold_log.town_at` rechnet deshalb mit einer Kurve, die mit dem gelesenen Lohn
beginnt und immer flacher wird. Geht das Gold aus, kennt man auch die Menge und trifft Anfang und Ende
genau. Wird die Arbeit fertig, sagt das Spiel nicht, was sie noch kostet; angenommen wird, dass der Lohn
gleichmäßig auf null sinkt. **Das ist geraten.** Eine Minute vor jenem Bild reichte die Kasse 13:02
Stunden, dafür rechnet die Kurve rund 36.600; für die ersten 8:37 davon waren es laut Spiel 10.007, also ein
Drittel. Ein einzelner Arbeiter kostet dagegen bis zum Schluss gleich viel. Jeder Blick auf die Karte
korrigiert es, und die Datei hebt alle auf: Mit mehr davon lässt sich besser schätzen.

Welche Überschrift dasteht, sagt die erste Lücke zwischen zwei Wörtern: bei 46 % der Breite
("Treasury") oder bei 11 % ("All"). Die Breite selbst hängt an der Auflösung, "All work
complete in:" ist in 600 Zeilen so breit wie "Treasury empty in:" in 1440.
Solche Kacheln tragen ein "≈", und der Graph geht gepunktet weiter. Steht ein "-" oder eine Zeit in
unbekannter Form da, fehlt das Ende, und der Lohn gilt weiter.

*Zwischen zwei Blicken* fließt die Kasse gleichmäßig ab (`_mit_loehnen`). Beim ersten Einsatz lag das
Inventar zwei Sekunden vor der Karte und bekam noch die Kasse von vor 26 Minuten: erst waagerecht,
dann ein Absturz um 2.309 Gold (Peter: "Schaut komisch aus, stimmt das?"). Ist beim nächsten Blick weniger da,
ohne dass abgehoben wurde, verteilt sich genau das; ist der Lohn bekannt, in dieser Kurve. Nach dem letzten
Blick zählt der Lohn. In der Datei bleibt, was gelesen wurde, `guess` sagt es dem Fenster. Gemessen
wurden 5.363/h bei angezeigten 5.610/h, die Schätzung liegt also knapp darunter.

*Zoom:* Rad, Ziehen, Doppelklick wie beim Atlas. 13 Stunden Arbeit sind über die ganze Season
fünf Pixel, erst gezoomt sieht man sie. Gezoomt wird nur die Zeit. Bis 1.2 folgte auch die Höhe: Die Achse
sprang von 0–1M auf 750K–900K, die Flächen fielen weg, und ein Minus von 1.492 Gold in 38 Stunden
sah nach großem Auf und Ab aus (Peter, 2027-01-01: "nur horizontal zoomen und vertikal gleich
bleiben?"). Der Preis dafür: 5.000 Gold bei 900.000 sind nur ein paar Pixel, die Zahl nennt der Tooltip.
Ein eigener Höhenzoom (Strg + Rad) ist vorgeschlagen, aber erst, wenn er fehlt.

*In der Datei steht nur Gelesenes.* Kachel und Tooltip sagen, wann. Ist die Kasse bekannt, hat auch
das Inventar eine eigene Kachel mit eigener Zeit (Peter, 2026-12-31). Wie viel vor der ersten Ablesung in der Kasse lag, weiß
niemand: Sobald die Kasse bekannt ist, vergleichen die Kacheln nur Stände, die sie auch
kennen (`change`).

**Aufheben** (`gold_log.py`): je Konto eine Datei, je Liga eine Liste.
Gold teilen sich alle Charaktere einer Liga. Wer sein Inventar hundertmal am Tag öffnet,
soll keine Tausende Punkte bekommen: Sind drei Stände gleich oder liegen drei Ablesungen
in fünf Minuten, ersetzt die neue die letzte. Der neueste Stand steht so immer da. Nicht
ersetzt wird, was für die Rechnung nötig ist: Fiele die Kasse vor dem Einzahlen weg, zählte
das Eingezahlte doppelt. Ist die Datei nicht lesbar, wird
nicht geschrieben. Eine falsche Zeile entfernt man von Hand.

**Die Zeitachse** reicht vom Beginn der Season bis zum Beginn der nächsten. Das Ende
der laufenden nennt niemand: angenommen wird die Länge der vorigen, ohne sie 16
Wochen, und das Fenster sagt "end is a guess". Ablesungen in Standard fallen in die
Season, die gerade lief, und bekommen je Season einen eigenen Eintrag in der Liste.

## 4.104 Kleinere Auflösungen (`paper.py`, `pvx_delve/digits.py`)

Peter, 2026-12-31: "mit Delve und Kingsmarch bei 1080p anfangen". Auf 1080 Zeilen
umgerechnet blieben von Peters Bildern in Kingsmarch 141 Felder leer, vor allem Löhne,
"18/90", Vorräte und Restzeiten der Schiffe. Die Ursache war dieselbe wie beim Gold
(§4.103): Die Tinte ist blasser, Nachbarn berühren sich, die Schwellen waren fest.

- **Eine Lesart für alle Zahlen auf Papier** (`paper.py`): Gemessen wird, wie viel dunkler
  ein Pixel ist als das Papier daneben, aus dem Bild, wie das Spiel es gezeichnet hat.
  Trennen und Einigen stehen in `shared/number_reading`, Gold benutzt dieselben.
- **Eine blasse erste Ziffer darf nicht verschwinden:** Aus 310 wurde beim Bau eine 10.
  Steht bei der weichsten Schwelle links noch etwas Hohes, gilt die Zahl nicht.
- **Eine Ziffer am Schrägstrich wird nicht abgetrennt.** Versucht: Ein Rest vom Strich
  machte aus 0 eine 9 und aus 2 eine 7. Das Feld bleibt leer.
- **Ränge:** Hochgerechnet lag III nur noch 0,02 bis 0,04 vor II. Verglichen wird dann mit
  weichgezeichneten Vorlagen, der Vorsprung ist mindestens 0,08.
- **Titel** (Station, Erz) brauchen eine weichere Schwelle, die Symbole der Berufe nicht:
  Dort verschlechterte sie alles.
- **Delve** las auch in 1080 Zeilen fast alles, das Sulphite aber nur Windows. Ein eigener
  Leser prüft es oben rechts nach (`digits.read_gauge`), wie die Zahlen im Tooltip. In 2160
  Zeilen verhindert er eine 17.303, wo 7.303 stand. Auf der Karte gilt er nicht, dort
  verlas er sich viermal. Steht dort mehr als eine Zahl, hört er auf: Bei geschlossener
  Mine sind es Hunderte Flecken, alle zu vergleichen dauerte bis zu 14 s (v0.37.0).

Gemessen an 80 Bildern von Peter in 2560×1440, umgerechnet (2026-12-31):

| Zeilen | Kingsmarch | Delve |
|---|---|---|
| 1440 | wie vorher | wie vorher |
| 1200 | 1 Feld leer | keins leer |
| 1080 | 4 Felder leer von 1.975 | 2 leer von 281 |

**Falsch war keins**, auch nicht unter 8.400 gezeichneten Löhnen in fünf Auflösungen (in
1080 Zeilen 88 % gelesen, ab 1200 fast alle). In 900 Zeilen bleibt vieles leer. **Echte
Bilder von Delve und den Listen in 1080 Zeilen fehlen noch**, die Hilfe nennt deshalb
weiter nur 2560×1440.

## 4.105 Bucket list: Ziele als Baum (`src/pvx_bucket_list`)

Peter, 2027-01-01: "die Idee einer Bucket-List: Eine Liste mit Dingen die man sich
vornimmt ... Ich glaube das lässt sich evtl mit einem TreeView ganz gut verwirklichen."
Bisher stand das in einem Notizblock, mit "o" und "x" vor jeder Zeile. Gebaut ist
Schritt 1 von dreien; 2 (selbst abhaken) und 3 (Challenges vom Bildschirm) sind offen.

- **Die Ziele sind die Wahrheit, nicht die Zeilen** (`goals.py`, ohne Oberfläche). Auch beim
  Ziehen meldet der Baum nur, wohin. Die Antwort an Qt ist `IgnoreAction`: Bei `MoveAction`
  entfernt Qt die gezogene Zeile selbst, und `CopyAction` nimmt es hier nicht an, es
  bleibt dann stillschweigend bei `MoveAction`.
- **Gezählt wird nur ganz unten.** Ein Ziel mit Unterzielen ist fertig, wenn sie es sind;
  eines ohne Kästchen (Überschrift, Notiz) zählt nicht.
- **Häkchen tauschen keine Zeilen aus**, sie malen sie neu (`repaint_goals`): Qt benutzt die
  angeklickte Zeile danach noch.
- **Entferntes bleibt in der Datei** und unter "Removed" (Peter will keine Löschklicks).
  Strg+Z nimmt bis zu 100 Änderungen zurück, eine getippte Notiz zählt als eine.
- **Text einfügen:** Hat irgendeine Zeile ein Zeichen zum Abhaken, werden die ohne zu
  Überschriften, sonst sind alle Zeilen Ziele.
- **Je Liga eine Liste.** In einer leeren lässt sich eine andere übernehmen, alles offen.
- **Gespeichert wird sofort**, eine Notiz 0,6 s nach dem letzten Buchstaben und beim
  Verstecken des Fensters: Beenden von PoE-VIEW2 schließt es ohne `finished`.

Farben je (dunkles Windows?) auf beiden Zeilenfarben gerechnet: dunkel mindestens 4,9 : 1,
hell 5,0 : 1.

**Für Schritt 2, schon gemessen:** Die Challenges gibt es nicht über die API, sie nennt
höchstens die Gesamtzahl; die Profilseite sperrt Programme aus (403) und ist keine
dokumentierte Schnittstelle. Bosse: PoE-VIEW2 `docs/api-notes/poe-verhalten.md`, "A boss
kill has no line of its own".

## 4.106 Was mehrere Module brauchen (`src/shared`)

Peter, 2027-01-01: "Wir müssen versuchen, so wenig wie möglich neue PV2 zu veröffentlichen
und uns nur auf die PVX konzentrieren." Bis dahin kam gemeinsamer Code nach PoE-VIEW2, damit
ihn niemand doppelt pflegt. Jeder solche Baustein verlangte aber eine neue .exe: An vier
kleinen Stücken hing, dass Gold, Delve, Kingsmarch und Bucket list mit v0.37.0 nicht
mehr liefen. Jetzt liegen sie hier.

- **`league_file`:** eine Datei je Konto, darin je Liga ein Satz Einträge. `put` ersetzt
  nur die genannten. Ist die Datei nicht lesbar, wird nie darübergeschrieben, und
  `leagues` sagt `None` statt "keine".
- **`league_choice`:** oben die Liga, in der gespielt wird, darunter die übrigen. Wer oben
  stehen lässt, geht beim Ligawechsel mit; eine selbst gewählte bleibt. Mit nur einer ist
  die Auswahl samt Beschriftung weg. Atlas und Gold wählen Seasons und haben ihre eigene.
- **`number_reading`:** trennt Ziffern, die sich berühren, und liest mit mehreren Schwellen
  (§4.104; PoE-VIEW2 FALLSTRICKE #145).

**In der `.pvx` heißt es `pvx_<key>.shared`.** Ein gemeinsamer Name für alle ginge schief:
Python lädt ihn nur einmal, und ein neues Modul bekäme die alte Fassung eines anderen.
`tools/build.py` sucht die Importe am Quelltext und packt nur, was benutzt wird; die Dateien
in `shared` benutzen sich deshalb nicht gegenseitig. Im Quelltext gibt es diese Pakete
nicht, `tools/_pfade.py` leitet den Namen auf `src/shared` um.

**Zwei Prüfungen gegen das zuletzt veröffentlichte PoE-VIEW2** (jüngster Tag, aus dessen Git
geholt): Jedes Modul lädt und öffnet sich dort, auch nach jedem `tools/build.py`, und jeder
benutzte Name steht in dessen `api.py`. Das Öffnen allein fände nicht, was erst beim
Lesen eines Bilds gebraucht wird.

Gemessen mit v0.37.0 statt der neuen Fassung (2027-01-01, 80 Bilder in 1440 und 1080
Zeilen): alle 7.274 Felder gleich. Der erste Blick dauert meist 0,1 bis 0,5 s länger, am
Fenster eines Hafens bis zu 1,8 s, denn der schnellere Ziffernvergleich steckt erst in
der nächsten .exe. Der Vorrat am Delve-Ring kostet 5 ms mehr.
