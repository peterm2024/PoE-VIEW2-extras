# Architektur der Extras

Je Modul: was es tut und warum es so gebaut ist. Die Abschnitte stammen aus
`docs/ARCHITEKTUR.md` von PoE-VIEW2 und behalten ihre Nummern, damit die
Verweise im Code (§4.84) stimmen. Andere Nummern (§4.73, §4.87) und die
FALLSTRICKE stehen weiter dort, ebenso das gemessene Verhalten des Spiels
(`docs/api-notes/poe-verhalten.md`).

Die Module liegen in `src/pvx_<key>`. Pfade wie `services/atlas.py` und
`ui/image_export.py` meinen PoE-VIEW2; benutzt wird davon nur, was
`poe_view/extras/api.py` anbietet (§4.87 dort).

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
gezoomt ist — ein Ausschnitt lässt sich aus 4000 Pixeln schneiden. Größe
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
Vorlagen stammen allerdings aus denselben Bildern. Auf 1080, 1200 und 1600
Zeilen umgerechnet bleiben einzelne Zahlen leer, falsch war keine.

**Die Schranke für Berufe war zu eng.** Im ersten Versuch im Spiel
(2026-12-27) blieben Schiff IV, Schaufel IV und Spitzhacke V unerkannt: Das
Leuchten verändert den Umriss, und die Vorlagen kannten von den hohen Rängen
nur Hammer IV. Bis 0,20 weicht ein Symbol von den Vorlagen aus anderen Rängen
ab, erlaubt waren 0,12, jetzt sind es 0,25. Verwechselt wird auch so keins:
Der nächste falsche Beruf liegt mindestens 0,09 dahinter. Nur im hellsten
Farbkanal zu messen, brachte nichts.

**Rang V verrät der Ring, nicht die Zahl.** Ein Schiff V wurde als IV gelesen:
Das "V" steht je Beruf an einer anderen Stelle, und der Schiffsrumpf daneben
sah aus wie das "I". Der goldene Ring um das Symbol trennt sauber: Von 21
Punkten darauf sind bei Rang V mindestens 12 golden, sonst höchstens 7.
Gemessen ist das erst an zwei Symbolen (Spitzhacke, Schiff), deshalb hebt das
Programm Bilder von Angeboten mit Rang V auf wie die, auf denen etwas fehlte
(`delve-unread`, Vorsilbe `recruits`).

**Zahlen brauchen zwei gleiche Ablesungen.** Jede wird mit zwei
Helligkeitsschwellen gelesen; widersprechen sie sich, bleibt das Feld leer.
Umgerechnet auf 1080 Zeilen wurde sonst aus 319 eine 119. Und hängt die
letzte Ziffer am Schrägstrich, gilt die Zahl nicht (aus 581 wurde 58).

**Die eigenen Arbeiter** stehen rechts im selben Fenster, 756 Pixel weiter,
mit denselben Zeilenmaßen; statt der Kosten zeigt das Spiel, was sie gerade
tun. Gesucht wird der kürzere Strich vor dem Lohn, auch wenn Raulf niemanden
mehr anbietet. Sie bekommen dasselbe Schild, nur schmaler. Der Mindestrang
gilt für sie nicht, er ist fürs Anheuern da; ein Beruf auf "not needed" zählt
auch hier nicht. Gemerkt werden sie nicht, sie standen ja schon in Raulfs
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
Liga, jeder einmal), und zwar der Lohn für gleich viel Arbeit: geteilt durch
1 / 1,5 / 2,05 / 2,72 / 3,5 je Rang (poewiki.net, dort für Farmer und
Disenchanter belegt; beim Schmelzen passt Rang IV). Unter fünf anderen gibt es
kein Urteil, grün ist das billigste Viertel, solange man selbst noch niemanden
mit dem Beruf hat (sonst gilt §4.86). Jeder Arbeiter tut immer nur
eins, also zählt sein bester gesuchter Beruf. Bei Shipping und Mapping senkt
der Rang das Risiko, dafür gibt es den Mindestrang je Beruf.

**Die Schilder verschwinden beim ersten Klick**, spätestens nach 30
Sekunden: Neu würfeln und anheuern ändern die Liste, und nachsehen darf das
Programm nicht von selbst.

**Eine Taste für zwei Fenster.** Delve-Ring und Arbeiterliste haben beide
"^" voreingestellt. In Kingsmarch (Gebietskennung
`KalguuranSettlersLeague`) gehört sie der Liste, solange deren Fenster offen
ist, sonst dem Ring (`DelveWindow.key_free`). Ohne bekanntes Gebiet bekommt
sie, wer zuerst da ist; der andere sagt es in der Zeile neben der Auswahl.

## 4.85 Die eigenen Arbeiter als Tabelle (`crew.py`, `crew_panel.py`)

Peter, 2026-12-27: "Wir sollten in PV auch eine Tabelle mit unseren aktuell
rekrutierten Arbeitern anzeigen". Die API kennt sie nicht. Die Liste wächst
deshalb aus denselben Tastendrücken wie die Schilder (§4.84), je Liga in
`kingsmarch-workers.json`: Raulfs rechte Liste und die Workers-Fenster der
Stationen zeigen sechs bis sieben auf einmal.

**Der Name ist ein Bild.** Er steht in Handschrift da, und gelesen wird sie
nicht; aufgehoben wird der Ausschnitt (rund 3 KB je Arbeiter).
Wiedererkannt wird ein Arbeiter an Berufen, Rängen und Lohn. Stehen auf einem
Bild zwei gleiche, sind es zwei; stehen sie auf verschiedenen, hält das
Programm sie für denselben.

**Wer entlassen ist, zeigt sich nur an der Gesamtzahl.** Dass jemand auf einem
Bild fehlt, sagt nichts. Über der Liste steht aber "18/90": Sind so viele
innerhalb von 15 Minuten gelesen, gelten die übrigen als gegangen. Sie bleiben
in der Datei (`gone`) und kommen zurück, sobald sie wieder auf einem Bild
stehen. In Raulfs Fenster ist diese Zahl größer gesetzt als die Löhne und wird
vor dem Vergleich auf deren Größe verkleinert. Ist sie nicht zu lesen, gilt die
letzte.

**Wo jemand arbeitet**, wissen nur die Workers-Fenster: Wer der Station
zugeteilt ist, steht rechts, und bei den anderen verrät die Breite der grauen
Schrift, ob dort "Idling" steht. In Raulfs Liste ist dieselbe Schrift zu blass
dafür, dort bleibt der letzte bekannte Ort stehen. Deshalb heißt die Spalte
"Last seen at".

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
581/h is 2% cheaper"). Ab 15 % Unterschied, einstellbar, heißt es "leave
idle". Statt des Namens steht der Lohn des Billigeren da, Namen liest das
Programm nicht. Beim Segeln und Kartenlaufen senkt der Rang das Risiko, nicht
die Dauer: Dort zählt der Lohn selbst, und nur gegen Arbeiter mit mindestens
demselben Rang. Auf Schiffe braucht man mehrere, deshalb sagt das Programm
dort nie "leave idle".

**Raulfs Angebote** messen sich am billigsten eigenen: Was spart jede Stunde,
die der Neue statt seiner arbeitet, für dieselbe Menge, und nach wie vielen
Arbeitsstunden sind die Kosten wieder drin? Grün wird es bis 24 Stunden. Der
Reroll (2.000 oder 16.000 Gold) steckt nicht darin, der ist beim Lesen schon
bezahlt. Ein billigerer Kartenläufer mit niedrigerem Rang wird nicht grün
("saves 479/h, but more risk").

Verglichen wird mit allen, die einmal gelesen wurden (§4.85). Ob der
Billigere gerade woanders arbeitet, sagt nur die Tabelle, soweit bekannt
("now Farming").
