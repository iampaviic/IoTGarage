# Testni plan

Svaki test ima ID (koriste ga [zahtjevi](../sustav/zahtjevi.md) i [testni zapisnik](testni-zapisnik.md)).
**Tip:** A = automatski (pytest / alat), R = ručno na maketi, S = u simulaciji, H = na hardveru.
Automatski testovi: `pytest` iz mape `SOFTWARE` (CI ih vrti na svakom PR-u).

Odluke, sesije i naplatu radi rule chain u ThingsBoardu ([D-014](../upravljanje/odluke.md#d-014-odluke-donosi-thingsboard-varijanta-b)).
Testovi označeni *(A)* provjeravaju kod varijante A (`SOFTWARE/edge`, `baza`, `integracija`): on ostaje kao
referenca i rezerva za demonstraciju, ali se na maketi ne koristi. Za rule chain treba skripta koja preko MQTT-a
emulira uređaje (`esp32-spots`, `esp32-gates`, `alpr-service`) i provjerava telemetriju asseta `Garage` preko REST
API-ja ([Alati](../sustav/komunikacijski-ugovor.md#alati)); dok je nema, oznaka je ⬜.

## Ugovor i privatnost

| ID | test | tip | koraci / automatski test | očekivano |
|---|---|---|---|---|
| TC-C01 | sve poruke poštuju ugovor 2.1 | A, H | ⬜ skripta rule chaina; na maketi tijekom cijelog demo scenarija *Latest telemetry* uređaja i asseta `Garage` te *Events* rule chaina (debug) | samo ključevi iz ugovora, 0 grešaka u čvorovima |
| TC-C02 | primjer svake poruke odgovara shemi *(A)* | A | `ugovor/tests/test_contract.py` (ugovor 1.1) | prolaz |
| TC-P01 | privatnost | R | provjeri: samo izmišljene pločice, ALPR ne sprema pune slike (`SAVE_CROPS` isključen), TTL u ThingsBoardu, aktivna sesija se briše pri izlasku | sve ispunjeno |

## Senzori mjesta (Toma)

| ID | test | tip | koraci | očekivano |
|---|---|---|---|---|
| TC-S01 | jedan senzor prepoznaje vozilo | H | serijski `cal`, stavi/makni autić | jasna razlika > 4 cm |
| TC-S02 | 20× postavi/makni po mjestu | H | `tools/provjera_20x.py --all --cycles 20` | 20/20, točno 40 promjena po mjestu |
| TC-S03 | filtar (medijan, histereza, potvrda) | A | `firmware/test` (`pio test -e native`) | 8/8 |
| TC-S04 | neispravan senzor → UNKNOWN | A, H | odspoji ECHO jednog senzora | ≤ 1 s `UNKNOWN/TIMEOUT`, mjesto se ne broji kao slobodno, alarm, ledica mjesta plava |
| TC-S07 | ledica mjesta na LED traci | H | autić na svako mjesto redom | svijetli samo ledica na sredini tog mjesta: crveno zauzeto, zeleno slobodno |
| TC-S05 | ponovno spajanje Wi-Fi/MQTT | H | ugasi router 30 s pa upali | ESP32 se vrati sam, ponovno pošalje sva stanja ThingsBoardu |
| TC-S06 | ispad ESP32 | H | isključi napajanje ESP32 | `esp32-spots` `active:false` nakon *inactivity timeouta*, alarm "Uređaj nije dostupan" |

## Rampe (Luka)

| ID | test | tip | očekivano |
|---|---|---|---|
| TC-R00 | stroj stanja (C++ i Python) | A | `pio test -e native` 7/7, `pytest rampe/simulator` 7/7 |
| TC-R01 – TC-R13 | otvaranje, zatvaranje, automatsko zatvaranje, zatvaranje kad vozilo prođe, ne spušta se na vozilo koje kamera vidi, tipka, tipka dok se zatvara, dvostruka naredba, nevaljana naredba, ispad ThingsBoarda, ispad ALPR-a, restart, struja | H | [sigurnosni testovi rampi](sigurnosni-testovi-rampi.md) |

## ALPR i OCR (Sven, Lukas)

| ID | test | tip | koraci | očekivano |
|---|---|---|---|---|
| TC-A01 | kamera snima vozilo | H | `SAVE_CROPS=1` u `SOFTWARE/alpr` | pločica oštra i u kadru na graničniku |
| TC-A02 | detekcija ≥ 90 % | A, H | snimke s kamera makete, ručno označene | ≥ 90 % na kontroliranom skupu |
| TC-A03 | vrijeme obrade | A | zapis ALPR-a: od pojave pločice do slanja očitanja | ukupno < 2 s na Jetsonu |
| TC-A04 | dolazak i odlazak vozila (kamera) | H | na maketi 10 dolazaka po rampi; *Latest telemetry* `ALPR-Entrance`/`ALPR-Exit` | svaki dolazak jedno očitanje (`plate`, `conf`) < 2 s, svaki prolazak `left`; prazna traka i parkirani autići nikad očitanje |
| TC-A05 | automatsko pokretanje i oporavak ALPR-a | H | servis `garage-alpr` uključen; isključi i uključi napajanje Jetsona bez tipkovnice i SSH-a; zatim izvuci USB kameru 15 s i vrati je | ALPR radi bez ičije intervencije (`journalctl -u garage-alpr`: `Running.`, `first frame`), izmjereno vrijeme od uključenja; nakon vraćanja kamere se sam ponovno pokrene |
| TC-O01 | tablica točnosti OCR-a | A, H | `python ocr.py` u testnom načinu na `testdata/crops` i na snimkama makete | ≥ 90 % točno pročitano (16.12.: 98/107) |
| TC-O02 | nema pogrešno prihvaćenih | A, H | isto, s pragom 0,95 na najmanjoj vjerojatnosti znaka | **0** pogrešno prihvaćenih (16.12.: 0/9) |
| TC-O03 | nikad otvaranje ispod praga | A | ⬜ skripta rule chaina: očitanje s `conf` ispod i iznad `acceptThreshold` u svim kombinacijama; *(A)* `SOFTWARE/edge/tests/test_decisions.py::test_never_opens_below_accept_threshold` | ispod praga uvijek `MANUAL_REQUIRED`, rampa zatvorena |
| TC-O04 | registracija u ASCII i provjera formata | A | ⬜ test ALPR-a (`Č` → `C`, razmaci i crtice uklonjeni, nevaljan format → `INVALID_FORMAT`) | prolaz |

## Sesije i naplata (Lovro)

Sesije su u atributu `activeSessions`, a završene sesije u telemetriji asseta `Garage`. Pravilo naplate u TBEL
skripti mora davati iste cijene kao `pricing.py` ([pravilo naplate](../sustav/model-podataka.md#pravilo-naplate)).

| ID | test | tip | koraci / automatski test | očekivano |
|---|---|---|---|---|
| TC-B01 | otvori → zatvori sesiju, trajanje, cijena | A | ⬜ skripta rule chaina; *(A)* `test_full_session_lifecycle` | 77 min → 3,00 € |
| TC-B02 | granični slučajevi naplate | A | ⬜ iste vrijednosti kroz TBEL; *(A)* `test_real_pricing` (0, 15:00, 15:01, 60:00, 60:01, 24 h, 25 h) | prema pravilu, jednako kao `pricing.py` |
| TC-B03 | povijest i statistika | S | `seed_history.py`, zatim widgeti na dashboardu; *(A)* `test_history_and_stats` | ispravni brojevi |
| TC-B04 | isto vozilo ne može ući dvaput | A | ⬜ skripta rule chaina; *(A)* `test_vehicle_cannot_enter_twice` | `DENIED ALREADY_INSIDE` |
| TC-B05 | dva vozila u istoj sekundi | A | ⬜ skripta: ulaz i izlaz istodobno (R-22) | obje promjene ostanu u `activeSessions` |
| TC-B06 | brisanje starih podataka | R | TTL u ThingsBoardu; *(A)* `test_purge_keeps_active_sessions` | aktivne sesije ostaju |
| TC-B07 | sesije prežive restart | R | vozilo uđe, `docker compose restart`, vozilo izađe | sesija se zatvori s točnim trajanjem; *(A)* `test_file_database_persists` |
| TC-B08 | generator testnih sesija *(A)* | A | `test_generator_is_deterministic_and_consistent` | ponovljiv, ispravne cijene |

## Sustav (scenariji iz faze 4)

| ID | scenarij (plan, faza 4) | tip | koraci | očekivano |
|---|---|---|---|---|
| TC-I01 | **dopuštena registracija** – cijeli ulaz → parkiranje → izlaz | A, S, H | ⬜ skripta rule chaina; na maketi demo koraci 1–13; *(A)* `test_e2e.py::test_entry_park_exit_creates_complete_session` | `GRANTED`, sesija s trajanjem i cijenom; vrijeme zaustavljanje → otvaranje < 3 s |
| TC-I02 | **nepoznata registracija** (policy `allowlist`) | A, H | ⬜ skripta rule chaina; *(A)* `test_access_control.py::test_allowlist_policy` | `DENIED NOT_ON_ALLOWLIST`, rampa zatvorena |
| TC-I03 | nesigurno očitanje → ručno | A, S | ⬜ skripta: očitanje s `conf` 0,80; gumb "Ručno odobri ulaz" | `MANUAL_REQUIRED`, alarm, ručno odobrenje bilježi operatera |
| TC-I04 | **potpuno puna garaža** | A, H | ⬜ skripta rule chaina; na maketi napuni sva mjesta | `DENIED GARAGE_FULL`, alarm "Garaža puna" |
| TC-I05 | **izlazak bez aktivne sesije** | A, S, H | ⬜ skripta rule chaina; *(A)* `test_exit_without_session_is_denied` | `DENIED NO_ACTIVE_SESSION` |
| TC-I06 | **prazna garaža** | H | sva mjesta prazna, restart sustava | sažetak: sva slobodna, dashboard zelen |
| TC-I07 | neispravan senzor se ne broji | A, S | ⬜ skripta: jedno mjesto `UNKNOWN`; *(A)* e2e `test_broken_sensor_is_not_counted_as_free` | `unknownSpots` ≥ 1, slobodna = samo `FREE` |
| TC-I08 | **prekid ThingsBoarda** | R, H | `docker compose stop` na laptopu, vozilo dođe, tipka na rampi, `start` | nema automatske odluke; tipka otvara, rampa se zatvara nakon 10 s; nakon povratka uređaji se sami spoje |
| TC-I09 | **restart ESP32** | H | reset oba ESP32 | < 30 s sve radi, stanja ponovno poslana |
| TC-I10 | **restart Jetsona i laptopa** | H | `sudo reboot` na Jetsonu; restart laptopa | ALPR (systemd servis `garage-alpr`) i ThingsBoard se sami pokrenu, aktivne sesije ostaju u assetu `Garage` |
| TC-I11 | simulacijski način | A, S | ⬜ emulator uređaja prema ThingsBoardu; *(A)* `simulacija.py --broker`, e2e testovi | 0 kršenja ugovora |
| TC-I12 | **vozilo predugo ispod rampe** | H | autić ostavi ispod otvorene rampe 60 s | rampa ostaje gore (`HOLD_OPEN`); nakon odlaska se zatvori |
| TC-I13 | **ulazak bez odgovarajućeg izlaska** (isto vozilo ponovno na ulazu) | A, H | ⬜ skripta rule chaina | `DENIED ALREADY_INSIDE` (operater može razriješiti) |
| TC-I14 | **prekid Wi-Fi-ja** | H | ugasi Wi-Fi 1 min | rampe rade samo tipkom; nakon povratka uređaji se sami spoje i stanja su točna |
| TC-I15 | **loše osvjetljenje** | H | ugasi stropno svjetlo, 10 dolazaka | izmjeriti udio `GRANTED`/`MANUAL_REQUIRED`, 0 pogrešnih |
| TC-I16 | **nečitljiva pločica** | A, S, H | ⬜ skripta: očitanje s praznim `plate`; na maketi prekrij pločicu | `MANUAL_REQUIRED`, rampa zatvorena, alarm |
| TC-I17 | rampa ne potvrđuje | A, S | ⬜ skripta: emulirani `esp32-gates` ne odgovara na RPC | RPC istekne nakon 3 s, alarm "Rampa ne potvrđuje naredbe" |
| TC-I18 | **plug and play cijele makete** | H | nakon početnog postavljanja isključi sve s napajanja; uključi samo napajanje makete i Jetsona, ništa drugo ne diraj | `esp32-spots`, `esp32-gates` i `alpr-service` aktivni bez intervencije; prvi autić na ulazu daje očitanje; izmjereno vrijeme od uključenja (NFR-06) |

## ThingsBoard (Anja)

| ID | test | tip | koraci | očekivano |
|---|---|---|---|---|
| TC-T01 | promjena mjesta na dashboardu | S, H | promijeni stanje, štoperica | < 3 s |
| TC-T02 | analitika | S | `seed_history.py`, zatim `--clear` | grafovi popunjeni / prazni |
| TC-T03 | alarmi | S, H | izazovi svaki alarm iz `entiteti-i-alarmi.md` | alarm se stvori i ugasi |
| TC-T04 | gumbi (RPC) | S, H | "Otvori ulaz", "Ručno odobri ulaz", "Odbij" | rampa se otvara, odluka `MANUAL` u tablici s operaterom |
| TC-T05 | obavijest | H | izazovi alarm | obavijest u zvoncu (+ e-mail ako je postavljen) |
| TC-T06 | restart ne briše ništa | R | `docker compose restart` / `down` + `up` | uređaji, rule chain, dashboardi, atributi asseta `Garage` i povijest postoje |
| TC-T07 | rule chain u repozitoriju | R | izvoz rule chaina u `SOFTWARE/thingsboard/rule-chains/`, uvoz u čisti ThingsBoard | isti rezultati TC-I01 – TC-I05 |
