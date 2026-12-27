# Changelog

Je Modul eine eigene Version (`src/pvx_<key>/extra.json`).

## Atlas 1.0 - unveröffentlicht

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
  und Linien stammen von poedb.tw, fest im Programm, je Season eine.
  Abschaltbar unter Settings → Extras.

## Client log 1.0 - unveröffentlicht

- Unverändert aus PoE-VIEW2 v0.35.0, wo er noch eingebaut war.

## Kingsmarch 1.0 - unveröffentlicht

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
  soll idlen. Bei Raulf steht, was ein Neuer gegenüber dem billigsten
  eigenen spart und wann seine Kosten wieder drin sind.
