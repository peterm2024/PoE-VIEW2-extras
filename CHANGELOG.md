# Changelog

Je Modul eine eigene Version (`src/pvx_<key>/extra.json`).

Bucket list, Delve, Gold und Kingsmarch brauchen PoE-VIEW2 v0.37.0 (Schnittstelle
1.1), Atlas, Client log und Lab laufen ab v0.36.0. Was mehrere Module brauchen, bringt
seit dem 2027-01-01 jedes selbst mit (`src/shared`). Atlas, Delve, Kingsmarch und Lab öffnen ihr
Fenster auf Wunsch von selbst, wenn man ihr Gebiet betritt (Peter:
"automatisch öffnen, falls gewünscht"); das Häkchen steht unter Settings →
Extras, ab Werk aus.

## Unveröffentlicht

### Delve

- **Was im Gebiet gilt, steht neben dem Ring** (Peter: "die könnten wir neben den
  Flares anzeigen"): unter Flares und Dynamit die Modifikatoren des Gebiets unter der
  Maus, grün, was Beute bringt, orange, was es schwerer macht. Aufgehalten wird
  deswegen niemand. Der Knoten behält sie in seinem Tooltip.
- **Das Schild neben dem Ring bleibt auf dem Bildschirm**, am rechten Rand steht es links.
- **Der Ring verbraucht keinen Speicher mehr:** Bisher blieb nach jedem Druck das Bild
  des Spiels liegen, 15 MB bei 2560×1440 (Peter: 1,7 GB nach einer Stunde).

## Gold 1.3 - 2027-01-01

- **Zoomen ändert nur noch die Zeit** (Peter: "nur horizontal zoomen und vertikal
  gleich bleiben?"). Die Skala links springt nicht mehr, und die Flächen bleiben.
- **Die Inventartaste wird auch gefunden**, wenn das Spiel seine Einstellungen gerade
  schreibt, während sie gelesen werden.

## Kingsmarch 1.2 - 2027-01-01

- **Liest auch in 1920×1080** (Peter: "mit Delve und Kingsmarch bei 1080p anfangen"):
  Löhne, Kosten, Zahl der Arbeiter, Vorräte, Restzeiten und Wünsche der Häfen. Vorher
  blieb dort jedes zwölfte Feld leer. Bisher nur an umgerechneten Bildern geprüft.
- **Die Hilfe sagt**, dass das Modul die Löhne erst mit jedem Lesen kennenlernt.

## Delve 1.2 - 2027-01-01

- **Das Sulphite wird nachgeprüft:** Liest der eigene Ziffernvergleich etwas anderes als
  Windows, gilt keins von beiden; liest Windows nichts, gilt der eigene.

## Bucket list 1.0 - 2027-01-01

Neues Modul (Peter: "die Idee einer Bucket-List").

- **Ziele als Baum:** abhaken, Unterziele, mit der Maus umsortieren, Farben, eine Notiz
  je Ziel. Ein Ziel mit Unterzielen zählt sie mit ("3/5"). Alles auf- und zuklappen mit
  einem Klick.
- **Listen als Text einfügen**, "o" und "x" am Zeilenanfang werden zu Häkchen.
- **Je Liga eine Liste**; eine neue kann mit einer alten anfangen, alles wieder offen.
- **Nichts geht verloren:** Entferntes lässt sich zurückholen, Strg+Z nimmt Änderungen zurück.

## Gold 1.2 - 2026-12-31

- **Liest auch in 1920×1080** (Peter: "wie können wir das Problem mit der Auflösung
  beheben?"): Gold im Inventar, Kasse, Lohn und Restzeit. Vorher fand es dort meist
  keine Zahl. Bei Fenstern unter etwa 1000 Zeilen bleibt es oft stumm. Läuft das Spiel
  im Fenster mit Titelleiste, braucht es dazu das nächste PoE-VIEW2.

## Gold 1.1 - 2026-12-31

- **Das Gold in Kingsmarch zählt mit** (Peter: "Wir könnten das Gold in Kingsmarch auch
  noch im Gold-Modul berücksichtigen", "beim Drücken der Kingsmarch-Karten-Taste ('v') kurz
  danach die Werte lesen"): Wer die Karte mit ihrer Taste öffnet, dessen Kasse wird
  mitgelesen, danach auch nach einem Klick auf ADD oder REMOVE. Die Linie zeigt alles
  zusammen, der blaue Teil der Fläche liegt in Kingsmarch. Inventar und Kingsmarch haben
  eigene Kacheln.
- **Löhne und Restzeit** (Peter: "den momentanen Verbrauch irgendwie berücksichtigen und
  einzeichnen sowie auch das 'All work complete in:'"): aus demselben Bild. Eine gepunktete
  Linie zeigt, wie das Gold bis zum Ende der Arbeit oder bis zur leeren Kasse abnimmt.
- **Zoom** mit dem Mausrad, Ziehen verschiebt, Doppelklick zeigt wieder die ganze Season.

## Atlas 1.1 - 2026-12-31

- **Was in der Karte ist** (Peter: "analog zum Ingame Atlas machen, da kann ich
  auch nach „Sulphite“ oder ähnlichem suchen"): kleine Zeichen für Sulphite,
  Smuggler's Cache, Forbidden Tome und Pantheon-Boss. Die Suche findet sie, auch
  über den Namen des Gottes ("solaris"), der Tooltip nennt sie.

## Delve 1.1 - 2026-12-31

- **Roter Ring erst bei größerem Mangel** (Peter: "großzügiger mit dem
  Restock"): Auf jeder Strecke darf eine Flare und ein Dynamit mehr fehlen als
  bisher, also auf kurzer 3 und 2, auf mittlerer je 2, auf langer je 1, aber nie
  mehr als die Hälfte. Fehlt höchstens je eins, wartet der Ring auch nicht mehr
  auf die Kosten der Strecke.

## Gold 1.0 - 2026-12-31

- **Neu** (Peter: "Beim Inventar öffnen einen Screen-Capture machen", "ohn
  Erinnerung oder sonstwas"): der Goldstand vom Beginn bis zum Ende der Season als
  Graph, je Liga, mit der Veränderung seit der letzten Ablesung und über die letzte
  Woche. Gelesen wird er, wenn man das Inventar öffnet. Braucht die Schnittstelle
  1.1, also PoE-VIEW2 v0.37.0.

## Kingsmarch 1.1 - 2026-12-31

- **Roter Rahmen bei Raulf** (Peter: "mit rotem Rand. ... Die beiden wären
  Geldverschwendung. Lieber noch weitere Male neu rollen"): ❌ für jeden, der in
  allen gesuchten Berufen viel teurer ist als die eigenen. Wer nur in einem
  anderen Beruf mithält, wird jetzt mit diesem genannt.
- **Kartenläufer und Seeleute strenger beurteilt** (Peter: "eher viel zu teuer im
  Vergleich zum günstigsten"): ❌ schon, wenn der billigste eigene je Rang ein
  Drittel weniger kostet, bisher die Hälfte. Bei einem freien Platz steht der
  Abstand jetzt dabei: "crew has room, best −30%".
- **Auch die eigenen Kartenläufer und Seeleute** (Peter: "Wenn die zu teuer sind,
  werden die entlassen", "überall ein Drittel"): dieselbe Grenze für "too
  costly", und 🚪 release auch dann, wenn die Mannschaft danach nicht voll ist.
- **Release erst ab einem Drittel** (Peter: "Die rechte Seite soll ich zum Großteil
  releasen. stimmt das?"): in jedem Beruf, bisher genügten sonst 15 %. Untätige
  kosten nichts, das Anwerben eines neuen schon.
- **Kein "leave idle" mehr** (Peter: "warum sollte ich die Arbeiter idlen
  lassen"): Wer weniger als ein Drittel teurer ist als der Billigste, steht mit
  seinem Platz in der Reihe da, sonst ⚠️ "too costly". Aus "only for a second
  ship" wurde "spare, six are cheaper".
- **Kostenrechnung an Mine und Schmelze** (Peter: "Wir könnten so eine
  Kostenrechnung auch im Spiel einführen"): Unter der Liste steht, was alles Erz dort
  noch an Lohn kostet und wie lange es dauert, auch mit den günstigen Untätigen dazu.
- **Zahlen öfter gelesen** (Peter: "The Wage could not be read"): Ein Lohn wie
  3.807/h blieb leer, weil die Erkennung mal die 3, mal die 0 nicht las. Jetzt
  ergänzen sich ihre Durchgänge.
- **Reiter "Recruits" aufgeräumt** (Peter: "was seh ich da und was hilft es
  mir?"): nur noch Raulfs Angebote, das Urteil vorn, das beste oben, daneben
  ein Balken von billig bis teuer mit ▼ beim eigenen Billigsten. Darunter je Beruf und Rang der günstigste Lohn bisher.
  "Looking for" und "Leave idle if another is" sind weg.
- **Hinweise wandern beim Scrollen mit** (Peter: "während des
  Mausrad-Scrollens die Infos mitwandern lassen"): in der eigenen Liste bei Raulf,
  an den Stationen und im Harbour, für jede Zeile, die seit dem letzten Klick gelesen wurde.
- **Derselbe Balken im Reiter "Your workers"** (Peter: "auch bei den eigenen
  Arbeitern"); die Prozentzahlen stehen dort im Tooltip.
- **Und in den Hinweisen im Spiel** (Peter: "Bau doch auch die Balken ein"),
  statt der Prozentzahlen.
- **ESC schließt die Hinweise** (Peter: "Ich verlasse meistens die verschiedenen
  Stationen mit 'ESC'"), wie bisher schon ein Klick.
- **Belohnungen vollständig gezählt** (Peter: "Bis auf die Town Portal Scrolls
  kommt alles aus dem Schiff"): Wer zwei Schiffe kurz nacheinander leerte und
  dazwischen einlagerte, sah beim zweiten nur, was mehr war als beim ersten.
- Hilfe zum Reiter "Shipping" freundlicher (Peter: "Baue deinen eigenen
  Spickzettel, indem du die einzelnen Häfen abfährst").

## Atlas 1.0 - 2026-12-29

- **Atlas als Bild** (Peter, 2026-12-23: "danach als neues Modul den
  Atlas in einem eigenen Release"; zum Entwurf: "Entwurf passt"). Unter
  Extras → 🧭 Atlas jede Karte an ihrer Stelle, mit Linien und Stufe:
  grün mit Atlas-Punkt, gelb betreten ohne Punkt, hohl offen, oben der
  Stand („Atlas 64/100 · 15 entered without a point“). Dazu die
  Sonderknoten (Peter: "auch mitnhemen") — Unique-Karten, Guardians,
  Bosse, Liga-Gebiete — als Rauten, gefüllt, wenn in dieser Season
  betreten. Tooltip mit Besuchen, Toden, Durchschnittszeit und XP/h;
  Mausrad zoomt, Ziehen verschiebt, Rechtsklick speichert das Bild
  (immer der ganze Atlas, 4000 Pixel breit). Kein Name überdeckt einen
  anderen oder einen Knoten (Peter: "Teilweise ist die Beschriftung auch
  überlappend"); gleichnamige Nachbarn teilen sich einen. Lage
  und Linien stammen von poedb.tw, fest im Modul, je Season eine.
  Abschaltbar unter Settings → Extras. Das Fenster merkt sich Größe, Lage
  und Vollbild.

- **Suche, laufende Karte, Goldrand** (Peter: "eine Suche einfügen, welche die
  gesuchte(n) Maps hervorhebt und die anderen abschwächt. Und einen roten Ring
  um die Map, die wir gerade laufen"). Eine Zahl sucht die Stufe ("12"), mehrere trennt ein Komma. Der Ring
  bleibt im Hideout stehen und wandert von selbst mit. Karten mit
  freigespieltem Bonus haben einen goldenen Rand.

## Client log 1.0 - 2026-12-29

- Unverändert aus PoE-VIEW2 v0.35.0, wo er noch eingebaut war.

## Delve 1.0 - 2026-12-29

- Bis PoE-VIEW2 v0.35.0 war es dort eingebaut. Gesammelte Ausflüge,
  Mini-Karten und Einstellungen gelten weiter. Der XP-Zuwachs in der Mine
  wird mitgeschrieben, solange das Modul geladen und eingeschaltet ist.

Gegenüber v0.35.0 hat sich geändert:

- **Delve: frühere Ligen und Bilder** (Peter: "Bitte auch die
  Delve-Daten aufheben, die Delve-Grafik/Mine per Rechtsklick als Grafik
  speicherbar machen"). Das Delve-Fenster hat eine Liga-Auswahl — die
  Daten waren immer gespeichert, gezeigt wurde nur die laufende Liga —,
  die Mini-Karte folgt ihr. Jeder Ausflug hält seine Liga fest, damit
  er nach dem Season-Ende nicht unter „Standard (earlier)“ verschwindet. Graph und Mini-Karte speichern per
  Rechtsklick ein PNG, vorgeschlagen in Dokumente\PoE-VIEW2 — neu
  gezeichnet mit 4000 Pixeln an der langen Seite statt als Abzug des
  Fensters (Peter: "in optimaler Auflösung").

- **Delve: Mini-Karte je Liga in einer eigenen Datei, kein „Clear this
  map“ mehr** (Peter: "Ich bin kein Fan davon sowas direkt per Klick
  löschen zu können"). Wer eine Mine neu anfangen will, schließt
  PoE-VIEW2 und löscht `delve-map-<Konto>-<Liga>.json` im Datenordner;
  andere Ligen bleiben unberührt. Die bisherige gemeinsame Datei wird
  beim ersten Öffnen einmal aufgeteilt und danach unter `backups`
  aufgehoben.

- **Das Fenster merkt sich Größe, Lage, Vollbild und den Trennbalken**
  (Peter: "Atlas, Delve und Passiv-Tree merken sich die Fensterwerte
  nicht"). Ein zweiter Klick auf „Delve“ nimmt ihm das Vollbild nicht mehr.

- **Delve-Ring: roter Rahmen trotz vollem Vorrat** (Peter: "kurz einen
  roten Rahmen bekommen, obwohl ich restocked bin"). Bei offenem Inventar
  liegt die Karte weiter links, und Sulphite, Flares und Dynamit blieben
  ungelesen; der Ring hätte dann auch bei leerem Vorrat nicht gewarnt.
  Jetzt richtet sich das Lesen nach der Überschrift der Karte. Auch bei
  geschlossenem Inventar wurde das Sulphite vor hellem Gestein manchmal
  nicht gelesen; dann gilt jetzt die Zahl an der Säule auf der Karte.

- **Delve: falsches Sulphite, 20.323 für einen Knoten** (Peter: "was es
  mit den 20.323 und 20,000 Sulphite auf sich hat"). Oben rechts scheint
  die Spielwelt durch die Zahl, ein blauer Kristall machte aus 9.702 die
  Zahl 29.702. Jetzt wird immer auch dieselbe Zahl auf der Karte gelesen;
  widersprechen sich beide, gilt die klar häufiger gelesene, sonst keine.

- **Delve-Ring: "I" vor dem Vorrat** (Peter: "Gerade gesehen, das kann
  auch schief gehen"). Durch die Leiste mit Azurite, Flares und Dynamit
  scheinen Knoten mit "I", "II" oder "III", und aus 2.504 konnte 12.504
  werden. Was vor der ersten weißen Ziffer steht, wird jetzt abgedeckt.

- **Delve-Ring: "?" statt der Flares** (Peter: "gehe dann das
  Sulphite-Problem mit dem '?' an"). Die Texterkennung von Windows ließ
  "11/12" und "11/14" oft ganz aus. Jetzt liest der eigene
  Ziffernvergleich Azurite, Flares und Dynamit mit; widersprechen sich
  beide, gilt weiter keine Zahl.

- **Delve: Sulphite bei offenem Inventar ohne Karte.** Die Säule rückt
  dann nach links, gesucht wurde sie weiter ganz rechts.

- **Delve-Ring: Taste ohne Wirkung** (Peter: "gerade funktioniert der
  Hotkey nicht"). Kam der zweite Klick auf den roten Ring erst an, als
  die Taste schon losgelassen war, erschien der Ring nicht mehr, bis das
  Delve-Fenster geschlossen und wieder geöffnet wurde.

- **Delve-Ring: unerreichbare Knoten hießen "already visited"** (Peter:
  "Wenn ich einen Node anklicke, der nicht direkt erreichbar ist"). Beide
  nennen keine Kosten. Jetzt entscheidet, ob ein gelber Weg zum Knoten
  führt: "already visited" oder "no path to this node yet". Die Mini-Karte
  setzt den Standort nicht mehr auf einen unerreichbaren Knoten.

- **Delve-Ring: Knotennamen im Biom "Abyssal Depths" vollständig.** Aus
  "Haunted Remains, Abyssal Depths" wurde "Remains", und das
  Azurite-Symbol fehlte. Ältere Einträge behalten den kurzen Namen.

- **Delve-Ring: Der Hinweis zeigt sofort den neuen Text** (Peter: "wird
  zuerst noch der alte dargestellt"). Vorher stand kurz der vorige da.
  Er bleibt jetzt 5,5 statt 2,5 Sekunden stehen.

- **Delve-Ring: "no node under the mouse" trotz Knoten.** Kam der Tooltip
  nur in Bruchstücken an, fehlte der Knoten in der Liste. Steht
  "Sulphite" im Bild, sieht der Ring jetzt noch einmal größer nach.

- **Delve: Mini-Karte mit festem Maßstab** (Peter: "Wir sollten den
  Zoom-Level der Minikarte nicht ändern, aber den sichtbaren Ausschnitt
  mit der Maus verschieben können"). Lange Seitenwege drückten die ganze
  Mine zusammen. Jetzt verschiebt Ziehen den Ausschnitt, das Mausrad
  zoomt (halb bis doppelt so groß), ein Doppelklick kehrt zum roten Knoten
  zurück, und Pfeile oben zeigen, auf welcher Seite es weitergeht. Als
  Bild gespeichert wird weiter die ganze Mine.

- **Delve: Dauer des laufenden Ausflugs** (Peter: "irgendwas stimmt
  glaub ich nicht"). In der ersten Kachel stand "–", bis man die Mine
  verließ; jetzt "1:01:02 in the mine so far".

- **Delve-Ring: "node not read" trotz Tooltip.** Las die Texterkennung
  "BEPTH" statt "DEPTH", fehlte der Knoten. Und "Necromancer's Excavation"
  heißt nicht mehr "Necromancer'S", auch in älteren Einträgen.

- **Delve-Ring: Erinnerung in der Minen-Basis** (Peter: "Ich hatte das
  schon wieder total übersehen und bin einfach losgelaufen"). Ein kleines
  Fenster über dem Spiel nennt die Taste und die drei Schritte. Es bleibt,
  bis die Taste gedrückt, das Fenster weggeklickt oder die Basis verlassen
  ist, und kommt wieder, wenn man ohne Ring losgelaufen ist. Häkchen unter
  Settings → Extras, ab Werk an.

## Kingsmarch 1.0 - 2026-12-29

- **Kingsmarch: Dust-Wert der Uniques** (Peter: "fang mit dem Dust-Wert
  an. Lass uns Kingsmarch gemeinsam erforschen"). Unter Extras → ⚓
  Kingsmarch steht jedes Unique der gespielten Liga (andere sind wählbar)
  mit dem Thaumaturgic Dust, den Rog dafür gibt, dazu Preis, Dust je Chaos
  und je Feld, Zahl der Exemplare und Fundort. Oben steht der günstigste
  Dust, jede Spalte filtert, und die markierten Zeilen werden
  zusammengezählt (Rogs Fenster hat 120 Felder). Legacy-Fassungen sind
  gekennzeichnet, Getragenes fehlt. Item-Level, Qualität, Einflüsse und
  verdorbene Implicits zählen mit. Abschaltbar unter Settings → Extras.
- **Kingsmarch: Welcher Arbeiter ist seinen Lohn wert?** (Peter: "für
  Kingsmarch benötige ich unbedingt ein Tool"). Neuer Reiter "Recruits".
  Raulfs Liste öffnen, Taste drücken (Vorgabe "^", wie beim Delve-Ring): PoE-VIEW2
  liest ein Bild und schreibt neben jeden Arbeiter, wofür er sich am
  ehesten lohnt und was gleich viel Arbeit bei ihm kostet. Je Beruf lässt
  sich ein Mindestrang wählen. Jeder gelesene Arbeiter wird je Liga
  gemerkt; ab fünf anderen mit demselben Beruf steht da, wie viele teurer
  waren, und günstige bekommen einen grünen Rahmen. Der nächste Klick
  nimmt die Schilder weg. In Kingsmarch gehört die Taste diesem Fenster,
  überall sonst dem Delve-Ring. Auch die eigenen Arbeiter rechts im selben
  Fenster bekommen ein Schild (Peter: "Da könntest du ja auch ein Overlay
  für schreiben"). Und im Workers-Fenster einer Station zeigt Grün, wer
  dorthin gehört; bei den anderen steht, was sie besser können. Erprobt in
  2560×1440.
- **Kingsmarch: Tabelle der eigenen Arbeiter** (Peter: "eine Tabelle mit
  unseren aktuell rekrutierten Arbeitern"). Neuer Reiter "Your workers",
  gefüllt aus Raulfs rechter Liste und den Workers-Fenstern, je Liga: Name
  (als Bild), Berufe, Lohn, wo zuletzt gesehen, wofür am besten, Menge je
  Stunde, Gold je 1.000 Barren und wer zuerst arbeiten soll. Entlassene
  verschwinden, sobald alle übrigen einmal neu gelesen sind.
- **Kingsmarch: Wer arbeiten und wer lieber idlen soll** (Peter: "so wenig
  Gold wie möglich auszugeben um den maximalen Ertrag zu bekommen"). Jedes
  Schild zeigt den gelesenen Lohn, die Menge je Stunde und was 1.000 Barren
  an Lohn kosten. Die eigenen Arbeiter bekommen je Beruf eine Reihenfolge;
  wer deutlich teurer ist als der billigste (einstellbar, Vorgabe 15 %),
  soll idlen. Auf dem Schiff und beim Kartenlaufen zählt der Lohn je Rang,
  denn die Ränge aller zählen zusammen (Peter: "auch wenn er der einzige 5er ist
  sollten wir ihn nicht benutzen"). Bei Raulf steht, was ein Neuer gegenüber dem billigsten
  eigenen spart und wann seine Kosten wieder drin sind.
- **Kingsmarch: Wen man entlassen kann** (Peter: "Infos zum Releasen der
  Worker (Warnung: zu teuer)"). "🚪 release: too costly" steht bei Arbeitern,
  die in jedem ihrer Berufe ein deutlich billigerer eigener ersetzt (beim
  Segeln und Kartenlaufen sechs, eine volle Mannschaft), und erst, wenn alle Arbeiter gelesen
  sind. Wer in einem anderen seiner Berufe gebraucht wird, bekommt diesen
  genannt statt "leave idle".
- **Kingsmarch: Aufträge für die Schiffe** (Peter: "Du als Auftraggeber
  gibts vor, was der Spieler in welcher Menge wohin liefern soll ... das
  Wissen muss der Spieler sich erarbeiten"). Neuer Reiter "Shipping": drei
  Aufträge zur Wahl, die Schiffe auf See und eine Karte aus 6 Häfen und 10
  Waren, die sich mit jeder Fahrt füllt. PoE-VIEW2 verrät nicht, was die Häfen
  geben. Was ein Schiff brachte, liest es aus dem Inventar vor und nach dem
  Besuch (kurz `/hideout` und `/kingsmarch` genügt, bei viel Beute mehrmals),
  eingetippt wird nichts. Dazu Titel vom Landlubber aufwärts und
  neue Kapitel, bei denen das alte in der Datei bleibt.
- **Kingsmarch: Harbour und Wünsche der Häfen** (Peter: "im Harbour sollten
  wir die Info-Anzeige auch aktivieren", "die Boni der einzelnen Häfen beim
  Mouse-Over erfassen"). Die Taste liest auch die Liste der Crew im Harbour. Steht
  die Maus auf einem Hafen, liest sie dessen Wünsche samt Bonus; sie stehen
  dann mit ⭐ an den Aufträgen und in der Karte.
- **Kingsmarch: Aufträge aus dem eigenen Lager** (Peter: "bau das Lesen des
  Lagers ein"). Ist im Harbour "Prepare Shipment" offen, liest die Taste, was da
  ist. Die Aufträge nennen dann Mengen für genau 50.000 Wert, passen
  zusammen ins Lager und stehen auch neben dem Fenster des Spiels.
- **Kingsmarch: Schiffe auf See und eine Uhr** (Peter: "Ja bitte, bau das so,
  Bild vom Harbour anbei"). Sind die Schiffe unterwegs, liest die Taste im Harbour
  Hafen, Ladung und Restzeit und trägt die Fahrten selbst ein, "Sent" braucht
  es nur noch, wenn das nicht geht. Was sie mitnahmen, zieht PoE-VIEW2 vom Lager ab.
  Ist ein Schiff zurück, kommen ein Ton und ein Schild im Spiel, auch bei
  geschlossenem Fenster; abschaltbar im Reiter "Shipping". Was du abholst, bevor
  ein Schiff zurück sein kann, gilt nicht als seine Beute (Peter: "ist aber
  Map-Belohnung"); danach sortiert "Not from a ship" sie aus.
- **Kingsmarch: Was kostet eine Karte?** (Peter: "Ja bitte, bau das so"). Im
  Mapping-Fenster auf eine Karte zeigen und die Taste drücken: Das Schild nennt
  den Lohn für diese Karte, Erfolg und Todesrisiko und vergleicht mit anderen
  Mannschaften derselben Stufe, ein verlorener Arbeiter zählt 2.500 Gold. Läuft schon eine, meldet die Uhr, wann die Karten
  fertig sind.
- **Kingsmarch: Arbeiter werden auch am Namen erkannt** (Peter: "bau das
  Wiedererkennen am Namensbild"). Ein verlesener Rang oder Lohn ergibt
  keinen zweiten Eintrag mehr, schon vorhandene doppelte verschwinden beim
  nächsten Lesen.
- **Kingsmarch: Was bringen die Karten?** (Peter: "Kartenbeute bitte
  mitschreiben"). Der Reiter "Maps" schlägt neue Beute aus dem Map-Device selbst
  vor, ein Klick trägt sie ein. Je Stufe und Mannschaft stehen dann Lohn und
  Ertrag nebeneinander, bis hin zu Chaos je 1.000 Gold.
- **Kingsmarch: eine Liga-Auswahl für alle Reiter**, dazu Kacheln,
  Farben und Symbole: Grün ✅ anheuern oder arbeiten lassen, Dunkelgrün 👌
  in Ordnung, falls man noch jemanden braucht, Gelb 💤 stehen
  lassen, Rot 🚪 entlassen, im Fenster wie auf den Schildern.

## Lab 1.0 - 2026-12-29

- Aus PoE-VIEW2 v0.35.0, wo es noch eingebaut war. Die eigenen
  Bestzeiten gelten weiter. Die drei Häkchen (Bestenliste, Kammer-Zeiten,
  Stoppuhr) stehen jetzt unter Settings → Extras beim Modul.

- **Das Listenfenster bleibt aktuell:** Ist es bei Izaros Tod offen, steht der
  Run gleich darin. Es merkt sich seinen Platz und hat einen eigenen Knopf in
  der Taskleiste.
