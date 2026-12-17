# 1. Uvod

## 1.1 Zadatak
_(prepisati zadatak kolegija)_

## 1.2 Cilj i opseg
Vozilo dolazi do ulaza, kamera ga uočava i edge računalo očitava registraciju, **ThingsBoard** (rule chain) odlučuje
smije li vozilo ući, rampa se otvara, slobodno mjesto mijenja stanje nakon parkiranja, a sva se stanja i događaji
prikazuju u ThingsBoardu. Pri izlasku se registracija ponovno očitava, izračunava trajanje i bilježi završetak
parkirne sesije.

Maketa: 6 parkirnih mjesta (mjerilo 1:24) s LED trakom (ledica po mjestu), ulazna i izlazna rampa, dvije USB
kamere, 2× ESP32, Jetson Orin Nano kao edge računalo za ALPR, ThingsBoard CE na laptopu u lokalnoj mreži (odluke,
sesije, naplata, dashboardi). Mobilna aplikacija prikazuje analitiku garaže i podatke čita iz ThingsBoarda.

Izvan opsega: stvarna naplata, rad s pravim vozilima.

## 1.3 Tim i uloge
| tko | uloga |
|---|---|
| Patrik | voditelj projekta, arhitektura, integracija, maketa |
| Lovro Gale | parkirne sesije i naplata, testiranje, dokumentacija, napajanje i ožičenje |
| Toma Burgund | senzori parkirnih mjesta, firmware |
| Luka Oslić | rampe, aktuatori, pravila odluke |
| Sven Matić | ALPR: detekcija pločice |
| Lukas Davorija | OCR, ALPR servis |
| Anja | ThingsBoard: rule chain, dashboardi, alarmi |
| Leo Hreljanović | mobilna aplikacija, analitički dashboard |
