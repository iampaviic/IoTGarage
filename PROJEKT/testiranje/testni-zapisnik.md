# Testni zapisnik

Svaki provedeni test = jedan redak (ne brisati stare – povijest pokazuje napredak).
**Okruženje:** SIM = simulatori na laptopu, HW = maketa, CI = GitHub Actions.

| datum | ID | okruženje | rezultat | mjerenje / bilješka | izveo |
|---|---|---|---|---|---|
| 2026-10-21 | sve automatske | SIM (Python 3.13) | ✅ prolaz | `pytest` iz korijena: **143 passed** (ugovor, baza, detektor, OCR, odluke, access control, bridge, simulator rampe, e2e) | Claude (priprema) |
| 2026-10-21 | TC-C01 | SIM | ✅ | demo scenarij (`simulacija.py`): 0 poruka koje krše ugovor | Claude |
| 2026-10-21 | TC-C02 | SIM | ✅ | 15 primjera = 15 shema | Claude |
| 2026-10-21 | TC-S03 | SIM (g++ + Unity) | ✅ 8/8 | filtar senzora; na PC-u preveden g++-om (PlatformIO registar nije bio dostupan) – ponoviti s `pio test -e native` | Claude |
| 2026-10-21 | TC-R00 | SIM (g++ + Unity, pytest) | ✅ 7/7 + 6/6 | stroj stanja rampe C++ i Python | Claude |
| 2026-10-21 | firmware build | Docker (PlatformIO, ESP32 Arduino core 2.0.6) | ✅ | senzori: RAM 13,8 %, flash 59,1 %; rampe: RAM 14,3 %, flash 60,8 %; **nije još isproban na pločici** | Claude |
| 2026-10-21 | TC-A02 | SIM (sintetski skup) | ✅ | kontrolirani 100 % (150/150), teški 95,3 % (143/150), 0 lažno pozitivnih; **stvarne fotografije tek treba snimiti** | Claude |
| 2026-10-21 | TC-A03 | SIM (x86 laptop) | ✅ | detekcija ~35 ms; detekcija + OCR ~0,7 s po slici (izmjeriti na Jetson Orin Nanu) | Claude |
| 2026-10-21 | TC-O01 / TC-O02 | SIM (sintetski skup) | ✅ | kontrolirani: 91,3 % točno, 68 % prihvaćeno iz prve slike, **0 pogrešno prihvaćenih**; teški: 78,7 % / 39,3 % / 0 | Claude |
| 2026-10-21 | TC-O03 | SIM | ✅ | provjereno na svim kombinacijama statusa, pouzdanosti (0–1, korak 0,01), pokušaja, mjesta | Claude |
| 2026-10-21 | TC-B01 – TC-B08 | SIM | ✅ | 30 testova baze i naplate | Claude |
| 2026-10-21 | TC-I01 | SIM | ✅ | ulaz (pouzdanost 0,98) → P03 → izlaz; sesija `CLOSED` s mjestom, trajanjem i cijenom (demo naplata) | Claude |
| 2026-10-21 | TC-I03, TC-I16 | SIM | ✅ | nečitljiva pločica: 3 pokušaja → `MANUAL_REQUIRED`, rampa zatvorena; ručno odobrenje → `MANUAL_APPROVAL` | Claude |
| 2026-10-21 | TC-I05 | SIM | ✅ | `KA4321ZZ` na izlazu → `DENIED NO_ACTIVE_SESSION` | Claude |
| 2026-10-21 | TC-I07 | SIM | ✅ | kvar senzora P04 → `unknownSpots` 1, ne broji se kao slobodno | Claude |
| 2026-10-21 | TC-I08 / TC-T07 | SIM + ThingsBoard 4.2.1 | ✅ | TB zaustavljen, 12 zapisa u međuspremniku, nakon pokretanja međuspremnik prazan, promjene P06 spremljene s izvornim vremenom | Claude |
| 2026-10-21 | TC-I17 | SIM | ✅ | bez potvrde: ponovljeno s istim `requestId`, zatim alarm `GATE_NO_ACK` | Claude |
| 2026-10-21 | TC-T03 | SIM + ThingsBoard | ✅ djelomično | stvoreni/ugašeni: "ALPR uzastopno ne uspijeva", "Potrebna ručna intervencija", "Uređaj nije dostupan"; ostale izazvati na maketi | Claude |
| 2026-10-21 | TC-T04 | SIM + ThingsBoard | ✅ | RPC `open` na EntranceGate → rampa `OPENING → OPEN`; `approveExit` → `MANUAL_APPROVAL`, sesija zatvorena (pozvano preko REST API-ja, gumb u UI-ju još kliknuti) | Claude |
| 2026-10-21 | TC-T06 | SIM + ThingsBoard | ✅ | nakon restarta kontejnera: dashboardi postoje, 183 točke povijesti `entry` postoje | Claude |
| 2026-10-22 | sve automatske | SIM (Python 3.13) | ✅ prolaz | nakon reorganizacije repozitorija po uputama nastavnika: `pytest` iz mape `SOFTWARE` **145 passed** (uklj. e2e); svih 7 3D dijelova se renderira | Claude |
| 2026-12-16 | sve automatske | SIM (Python 3.11, PlatformIO) | ✅ prolaz | nakon promjena (rampa bez IR-a i LED-ica, dolazak vozila javlja kamera, LED traka, Jetson Orin Nano, ugovor 1.1): `pytest` **160 passed** (uklj. e2e); TC-R00 7/7 (C++) + 7/7 (Python); TC-S03 8/8; oba firmwarea se prevode (rampe: flash 62,1 %, senzori: flash 60,4 %); 6 3D dijelova i sklop se renderiraju | Claude |
| 2026-12-16 | TC-A04 | SIM (sintetske slike) | ✅ | dolazak nakon 3 slike, odlazak nakon 6; prazna traka nikad `true`; kratki ispad kamere ne mijenja stanje; e2e: rampa se zatvara (`VEHICLE_PASSED`) tek kad kamera izgubi vozilo; **ponoviti na maketi** | Claude |
| 2026-12-16 | TC-O01 / TC-O02 | SIM (x86, `ocr.py` iz nove mape `alpr`) | ✅ | fast-plate-ocr na 107 označenih isječaka: 98 točno (91,6 %); prag 0,95 na najmanjoj vjerojatnosti znaka: 87/98 točnih prihvaćeno, **0/9 krivih prihvaćeno** (prosjek ≥ 0,85 bi prihvatio 8/9 krivih) | Claude |
| 2026-12-16 | napomena | – | – | odluke prelaze u ThingsBoard (D-014); gornji rezultati TC-O03, TC-B, TC-I i TC-T07 vrijede za kod varijante A i treba ih ponoviti za rule chain | Claude |
| | TC-S01, S02, S04–S07 | HW | ⬜ | | Toma |
| | TC-R01 – R13 | HW | ⬜ | | Luka |
| | TC-A01, A02 (stvarni skup), TC-A04 na maketi | HW | ⬜ | | Sven, Lukas |
| | TC-O01, O02 (stvarni skup) | HW | ⬜ | | Lukas |
| | TC-O03, TC-B01 – B05, TC-I01 – I17 (rule chain, skripta) | SIM + ThingsBoard | ⬜ | | Anja, Luka, Lovro |
| | TC-I01 – I16 na maketi | HW | ⬜ | | Lovro + svi |
| | TC-T01, T05 | HW | ⬜ | | Anja |
| | TC-P01 | – | ⬜ | | Lovro |
