# 5. Testiranje

## 5.1 Pristup
- automatski testovi na svakom PR-u (GitHub Actions): Python (Python 3.8 i 3.12), firmware build + unit testovi, 3D modeli
- simulacija varijante A bez hardvera (`simulacija.py`) i end-to-end testovi; za rule chain varijante B skripta koja
  šalje testne slučajeve kroz ThingsBoard (emulirani uređaji)
- testovi na maketi prema testnom planu (`testni-plan.md`), rezultati u `testni-zapisnik.md`

## 5.2 Rezultati
| područje | metrika | rezultat (sintetski / simulacija) | rezultat (maketa) |
|---|---|---|---|
| senzori | 20× po mjestu bez treperenja | filtar: 8/8 unit testova | |
| rampe | stroj stanja, automatsko zatvaranje | 7/7 unit testova (C++ i Python) | |
| dolazak vozila (kamera) | dolazak i odlazak prepoznat, nema lažnih dolazaka | prolaz na sintetskim slikama | |
| detekcija pločice | uspješnost (IoU ≥ 0,5) | 100 % kontrolirano, 95,3 % teško | |
| OCR | točno / pogrešno prihvaćeno | fast-plate-ocr na 107 isječaka: 98 točno (91,6 %); uz prag 0,95 na najmanjem znaku 0 krivo prihvaćenih (stari OCR, sintetski: 91,3 % / 0) | |
| odluke | nikad otvaranje ispod praga | varijanta A: prolaz (sve kombinacije); rule chain: ⬜ | |
| sustav | scenariji faze 4 | vidi zapisnik | |
| ThingsBoard | kašnjenje, restart, rad bez ThingsBoarda (samo tipke) | restart provjeren (varijanta A) | |

## 5.3 Uočeni problemi i rješenja
_(popuniti tijekom testiranja)_
