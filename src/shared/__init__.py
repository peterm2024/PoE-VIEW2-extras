"""Was mehrere Module brauchen (ARCHITEKTUR §4.106).

Gepflegt wird es nur hier. ``tools/build.py`` packt jede Datei, die ein Modul
importiert, in dessen ``.pvx``; dort heißt sie ``pvx_<key>.shared``. So läuft sie
auch mit einem PoE-VIEW2, das sie nicht kennt, und jedes Modul hat seine eigene.
"""
