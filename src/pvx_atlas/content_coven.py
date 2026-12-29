"""Was in den Karten der Season Coven (3.30) immer zu finden ist (§4.80).

Das Spiel zeigt es selbst, als kleines Symbol an der Karte im Atlas. Von Hand
abgelesen aus Peters Bild vom 2026-12-29 und mit poewiki.net verglichen: Alle
34 Karten stimmen überein. Sanctuary und Fortress waren auf dem Bild nicht zu
sehen und stammen nur aus dem Wiki, ebenso die Götter zu den Bossen (im Spiel
geprüft: Caldera).
"""

SULPHITE = ("Crystal Ore", "Excavation", "Geode", "Grotto", "Sulphur Vents")
CACHES = ("Cage", "Fortress", "Pen", "Silo")
TOMES = ("Academy", "Basilica", "Defiled Cathedral", "Mausoleum", "Museum", "Sanctuary",
         "Scriptorium")
# Karte → wessen Seele ihr Boss hergibt.
SOULS = {
    "Caldera": "Solaris", "Temple": "Solaris", "Volcano": "Solaris",
    "Iceberg": "Lunaris", "Mineral Pools": "Lunaris", "Moon Temple": "Lunaris",
    "Spider Forest": "Arakaali", "Spider Lair": "Arakaali", "Sunken City": "Arakaali",
    "Reef": "the Brine King", "Shore": "the Brine King", "Underground Sea": "the Brine King",
    "Cemetery": "Gruthkul", "Desert Spring": "Shakari", "Dig": "Garukhan",
    "Fields": "Ralakesh", "Infested Valley": "Ryslatha", "Siege": "Tukohama",
    "Summit": "Abberath", "Terrace": "Yugul",
}
