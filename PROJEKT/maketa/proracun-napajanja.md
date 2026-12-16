# Proračun napajanja (5 V)

| potrošač | kom | tipično [mA] | vršno [mA] | ukupno vršno [mA] | napomena |
|---|---|---|---|---|---|
| ESP32 DevKit (Wi-Fi) | 2 | 80 | 300 | 600 | vrhovi pri slanju |
| HC-SR04 | 6 | 2 | 15 | 90 | mjeri jedan po jedan |
| SG90 servo | 2 | 10 | 700 (blokiran) | 1400 | u pokretu ~200 mA |
| WS2812B traka (39 LED, svijetli 6, svjetlina 40/255) | 39 | 1 (ugašena), 5 (upaljena) | 9 (bijelo uz svjetlinu 40/255) | 370 | firmware ograničava svjetlinu |
| zujalica | 1 | 0 | 30 | 30 | |
| **ukupno** | | **~0,3 A** | | **~2,5 A** | najgori slučaj (oba servo blokirana, cijela traka bijela) |

**Odabir: adapter 5 V / 4 A** → rezerva ~50 % i za najgori slučaj. Jetson Orin Nano ima zaseban adapter iz
kompleta (19 V), jer pad napona pri pokretanju serva ne smije resetirati edge računalo. USB kamere se napajaju iz
Jetsona.

Presjek vodiča: glavni razvod 5 V/GND ≥ 0,5 mm² (ili dvije Dupont žice paralelno); do senzora tanki 4-žilni kabel je dovoljan.
