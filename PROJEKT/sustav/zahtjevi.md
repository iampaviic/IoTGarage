# Funkcionalni i nefunkcionalni zahtjevi

Prioritet (MoSCoW): **M** = mora, **S** = trebalo bi, **C** = moglo bi. Stupac "provjera" upućuje na test
iz [testnog plana](../testiranje/testni-plan.md). Status ažurira Patrik na tjednom sastanku.

Odlukom [D-014](../upravljanje/odluke.md#d-014-odluke-donosi-thingsboard-varijanta-b) odluke, sesije i naplata
prelaze u ThingsBoard (rule chain). Zahtjevi koji su bili gotovi u kodu varijante A (`SOFTWARE/edge`,
`SOFTWARE/baza`) zato imaju status „treba napraviti u rule chainu“; postojeći testovi varijante A služe kao popis
slučajeva koje rule chain mora proći. Vlasnici zahtjeva koji prelaze u rule chain su **[PRIJEDLOG]**: Anja kao
vlasnica ThingsBoarda i dosadašnji vlasnik pravila.

## Funkcionalni

| ID | zahtjev | prioritet | vlasnik | provjera | status |
|---|---|---|---|---|---|
| FR-01 | Sustav prepoznaje zauzetost svakog od 4–6 parkirnih mjesta | M | Toma | TC-S01, TC-S02 | softver gotov, čeka hardver |
| FR-02 | Stanje mjesta prikazuje se na dashboardu unutar nekoliko sekundi | M | Toma, Anja | TC-T01 | firmware treba prebaciti na ThingsBoard (D-014) |
| FR-03 | Neispravan senzor označava mjesto kao `UNKNOWN`, nikad kao slobodno | M | Toma, Anja | TC-S04, TC-I07 | firmware gotov; brojanje slobodnih mjesta treba u rule chainu |
| FR-04 | Kamera snima vozilo na ulazu i izlazu i javlja da je vozilo stiglo i prošlo (na rampi nema senzora) | M | Patrik, Sven, Lukas | TC-A01, TC-A04 | prelazi na YOLO tracker i ThingsBoard (D-014) |
| FR-05 | Sustav pronalazi pločicu i izrezuje je | M | Sven | TC-A02 | YOLO na Jetsonu; mjerenje na kamerama makete |
| FR-06 | Sustav čita registraciju i vraća pouzdanost (najmanja vjerojatnost znaka) | M | Lukas | TC-O01 | fast-plate-ocr: 98/107 isječaka točno |
| FR-07 | Rampa se nikad ne otvara automatski ispod praga pouzdanosti (`acceptThreshold`, početno 0,95) | M | Luka, Anja | TC-O03 | treba napraviti u rule chainu |
| FR-08 | ThingsBoard odlučuje o ulasku: valjana registracija + slobodno mjesto + nije već unutra | M | Luka, Anja | TC-I01 | treba napraviti u rule chainu |
| FR-09 | Nesigurno očitanje → ALPR uzme do 3 isječka → ispod praga ručno odobrenje | M | Lukas, Anja | TC-I03 | treba napraviti (ALPR i rule chain) |
| FR-10 | Ulazna i izlazna rampa otvaraju/zatvaraju se na RPC i potvrđuju izvršenje | M | Luka | TC-R01 | firmware treba prebaciti na RPC (D-014) |
| FR-11 | Rampa se zatvara kad vozilo prođe (kamera), sama nakon 10 s bez naredbe i ne spušta se dok kamera vidi pušteno vozilo | M | Luka, Anja | TC-R03, TC-R04, TC-R05 | firmware gotov; `HOLD_OPEN` i zatvaranje treba u rule chainu |
| FR-12 | Ručno otvaranje rampe (fizička tipka i dashboard) | M | Luka, Anja | TC-R06, TC-T04 | tipka gotova; gumb treba u rule chainu |
| FR-13 | Ulazak otvara parkirnu sesiju, izlazak je zatvara s trajanjem i cijenom | M | Lovro, Anja | TC-B01 | treba napraviti u rule chainu (pravilo naplate postoji u `pricing.py`) |
| FR-14 | Izlazak bez aktivne sesije se odbija i traži intervenciju | M | Luka, Lovro | TC-I05 | treba napraviti u rule chainu |
| FR-15 | Dashboard: tlocrt, slobodna mjesta, rampe, zadnja registracija | M | Anja | TC-T01 | dashboard postoji; izvore podataka treba prebaciti na asset `Garage` |
| FR-16 | Analitički dashboard: zauzetost, ulasci po satu, prosječno trajanje, popunjenost | M | Anja, Leo | TC-T02 | dashboard postoji; izvore podataka treba prebaciti na asset `Garage` |
| FR-17 | Alarmi: nema podataka senzora, ALPR ne uspijeva, rampa ne potvrđuje, garaža puna | M | Anja | TC-T03 | treba prilagoditi (D-014) |
| FR-18 | Povijest sesija dostupna na dashboardu (telemetrija asseta `Garage`) | M | Lovro, Anja | TC-B03 | treba napraviti |
| FR-19 | Popis dopuštenih registracija (allow-list) kao opcija (atribut asseta `Garage`) | S | Luka, Lovro | TC-I02 | treba napraviti u rule chainu |
| FR-20 | Obavijest (web/e-mail) na alarm | C | Anja | TC-T05 | upute u [thingsboard/README](../../SOFTWARE/thingsboard/README.md) |
| FR-21 | Neuronski detektor vozila (ne samo pločice) | C | Sven | – | pločice: YOLO odabran; vozila: nije planirano |
| FR-22 | Stanje mjesta vidi se na maketi: ledica mjesta na LED traci (zelena slobodno, crvena zauzeto) | S | Toma | TC-S07 | firmware gotov |

## Nefunkcionalni

| ID | zahtjev | mjera | provjera |
|---|---|---|---|
| NFR-01 | Bez ThingsBoarda rampe rade ručno | tipka otvara, rampa se sama zatvara nakon 10 s; automatskih odluka nema (D-014) | TC-I08 |
| NFR-02 | Vrijeme od zaustavljanja vozila do otvaranja rampe (uključuje Wi-Fi do laptopa i dva RPC-a) | < 3 s u kontroliranim uvjetima | TC-I01 (mjeriti) |
| NFR-03 | Točnost detekcije pločice na vlastitom skupu slika | ≥ 90 % | TC-A02 |
| NFR-04 | Senzor mjesta | 20/20 ispravnih ciklusa po mjestu, bez treperenja | TC-S02 |
| NFR-05 | Restart ThingsBoarda ne briše konfiguraciju, rule chain ni povijest | provjereno | TC-T06 |
| NFR-06 | Restart ESP32 ili Jetsona: sustav se oporavi sam | < 30 s; ThingsBoard se nakon restarta laptopa diže sam (`restart: unless-stopped`) | TC-I09, TC-I10, TC-A05, TC-I18 |
| NFR-07 | Vremena u ThingsBoardu su UTC (epoch ms); ALPR šalje `ts` u UTC | 100 % zapisa | TC-C01 |
| NFR-08 | Privatnost: samo izmišljene registracije, nema spremanja punih slika, brisanje nakon 30 dana | provjera konfiguracije | TC-P01 |
| NFR-09 | Svaki podsustav ima simulacijski način | simulatori varijante A rade s Mosquittom; za varijantu B treba emulator uređaja prema ThingsBoardu | TC-I11 |
| NFR-10 | Svaka poruka poštuje komunikacijski ugovor 2.1 | 0 odstupanja tijekom demo scenarija (provjera skriptom preko REST API-ja) | TC-C01 |
