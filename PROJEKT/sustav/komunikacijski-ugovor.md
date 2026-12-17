# Komunikacijski ugovor (verzija 2.1, ThingsBoard)

Ugovor odabrane arhitekture ([varijanta B](arhitektura.md), [D-014](../upravljanje/odluke.md#d-014-odluke-donosi-thingsboard-varijanta-b)):
ESP32 i ALPR razgovaraju izravno s ThingsBoardom, a odluke donosi rule chain. Ugovor varijante A (Mosquitto,
teme `garage/...`, paket `garage_contract`) je [komunikacijski-ugovor-v1.md](komunikacijski-ugovor-v1.md).

Verzija 2.1 ([D-015](../upravljanje/odluke.md#d-015-alpr-sam-šalje-očitanje-ugovor-21)) preuzima način rada ALPR-a
koji je tim napisao (Lukasov `gate.py`, Svenovi `main.py` i `ocr.py`): ALPR sam šalje očitanje čim ga pročita, a
ThingsBoard ga ne traži RPC-om `readPlate`. Što kod već radi, a što još treba dodati, piše u
[Stanje u kodu ALPR-a](#stanje-u-kodu-alpr-a).

**[PRIJEDLOG]** Dijelove za ESP32 (teme, ključevi, RPC rampi) treba potvrditi (Patrik, Anja, Luka, Toma) i isprobati
na ThingsBoardu CE prije izmjene firmwarea. JSON sheme za verziju 2 ne postoje; sheme u `SOFTWARE/ugovor` vrijede
samo za verziju 1.1.

## Opća pravila

| pravilo | vrijednost |
|---|---|
| protokol | MQTT 3.1.1 na ugrađeni MQTT transport laboratorijskog ThingsBoarda, preko TLS-a na portu 8883 ([D-017](../upravljanje/odluke.md#d-017-laboratorijski-thingsboard)); adresa i pristup nisu u repozitoriju. Lokalni ThingsBoard iz `SOFTWARE/thingsboard/docker-compose.yml` (port 1884, bez TLS-a) služi samo za razvoj. Host, port i TLS svaki klijent čita iz konfiguracije |
| prijava | korisničko ime = *access token* uređaja; token je u `secrets.h` (ESP32) ili `tb.env` (ALPR), nikad u repozitoriju |
| gatewayi | tri fizička klijenta spajaju se kao *gateway* uređaji: `esp32-spots`, `esp32-gates`, `alpr-service`; svaki šalje podatke za svoje podređene uređaje ([Gateway MQTT API](https://thingsboard.io/docs/reference/gateway-mqtt-api/)) |
| format | JSON objekt, UTF-8, ključevi `camelCase` |
| QoS | 1 |
| vrijeme | klijenti ne šalju vrijeme; ThingsBoard bilježi vrijeme primitka |
| registracije | velika slova, bez razmaka i crtica, samo ASCII (`CK4323T`, ne `ČK4323T`); dijakritike samo za prikaz |
| dostupnost | ThingsBoard prati aktivnost uređaja (atribut `active`, *inactivity timeout*); svaki gateway šalje vlastitu telemetriju barem svakih 30 s |
| bez veze | klijent ne sprema poruke dok nije spojen, da staro očitanje kasnije ne otvori rampu; ESP32 nakon ponovnog spajanja ponovno šalje stanja |
| RPC | dvosmjerni (*two-way*); ThingsBoard dodjeljuje `id`, odgovor nosi isti `id`; rampa odgovara u 3 s |

## MQTT teme

| tema | smjer | tko | sadržaj |
|---|---|---|---|
| `v1/gateway/connect` | gateway → TB | svi gatewayi | `{"device": "EntranceGate"}` za svaki podređeni uređaj nakon spajanja |
| `v1/gateway/telemetry` | gateway → TB | svi gatewayi | telemetrija podređenih uređaja |
| `v1/gateway/rpc` | oba smjera | `esp32-gates` | RPC zahtjevi rampama i odgovori |
| `v1/devices/me/telemetry` | gateway → TB | svi gatewayi | vlastita telemetrija gatewaya (zdravlje, sažetak) |

```json
{"ParkingSpot-01": [{"state": "OCCUPIED", "stateCode": 1, "occupied": true, "distanceCm": 6.4, "sensorStatus": "OK"}]}
```
```json
{"ALPR-Entrance": [{"plate": "ZG1234AB", "conf": 0.97}]}
```
```json
{"device": "EntranceGate", "data": {"id": 42, "method": "open", "params": {"reason": "AUTHORIZED_ENTRY", "plate": "ZG1234AB"}}}
```
```json
{"device": "EntranceGate", "id": 42, "data": {"success": true, "state": "OPENING"}}
```

## Uređaji i telemetrija

| uređaj | gateway | telemetrija | kada |
|---|---|---|---|
| `ParkingSpot-01` … `06` | `esp32-spots` | `state` (`FREE`, `OCCUPIED`, `UNKNOWN`), `stateCode` (0, 1, −1), `occupied`, `distanceCm`, `sensorStatus` (`OK`, `TIMEOUT`, `OUT_OF_RANGE`, `UNSTABLE`, `SIMULATED`) | na promjenu, svakih 30 s, nakon spajanja |
| `esp32-spots` | – | `freeSpots`, `occupiedSpots`, `unknownSpots`, `rssi`, `uptimeS`, `fwVersion` | na promjenu i svakih 30 s |
| `EntranceGate`, `ExitGate` | `esp32-gates` | `state` (`CLOSED`, `OPENING`, `OPEN`, `CLOSING`), `stateCode` (0–3), `source` (`RPC`, `BUTTON`, `AUTO_CLOSE`), `lastReason` | na promjenu |
| `esp32-gates` | – | `rssi`, `uptimeS`, `fwVersion` | svakih 30 s |
| `ALPR-Entrance`, `ALPR-Exit` | `alpr-service` | `plate`, `conf`, `present`, `left` ([Poruke ALPR-a](#poruke-alpr-a)) | na događaj |
| `alpr-service` | – | `uptimeS`, `version`, `cameraOk` | svakih 30 s |

Jedna kamera vidi obje rampe ([D-016](../upravljanje/odluke.md#d-016-jedna-kamera-za-obje-rampe)): ALPR reže kadar na
regije, lijeva (ulazna rampa) šalje kao `ALPR-Entrance`, desna (izlazna) kao `ALPR-Exit`.

Rampa: RPC `open` dok je rampa otvorena produljuje otvorenost; bez nove naredbe firmware je zatvara 10 s nakon
zadnjeg `open` (`source: AUTO_CLOSE`). Tipka na rampi otvara lokalno i javlja `source: BUTTON`.

## Poruke ALPR-a

ALPR prati svaku pločicu kroz kadar i za svako vozilo šalje:

| poruka | primjer | kada |
|---|---|---|
| očitanje | `{"plate": "CK4323T", "conf": 0.97}` | jednom po vozilu: pločica je viđena na 3 slike, ALPR čeka najbolji isječak (dok se 0,5 s ne poboljša, najviše 1,5 s od pojave) i pročita ga |
| nečitljivo | `{"plate": "", "conf": 0}` | isto, ali OCR nije pročitao registraciju |
| prisutno | `{"present": "CK4323T"}` | svake 4 s dok kamera vidi vozilo nakon očitanja; za nečitljivo vozilo `""` |
| otišlo | `{"left": "CK4323T"}` | jednom, kad pločica nije viđena ~2,3 s (1,3 s dok se trag ne izgubi i 1 s za slučaj da je bila samo zaklonjena); za nečitljivo vozilo `""` |

- `plate`: registracija prema općim pravilima (samo ASCII). Prazan `plate` znači da je vozilo pred rampom, a
  registracija nije pročitana.
- `conf`: najmanja vjerojatnost znaka u očitanju (0–1, tri decimale), ne prosjek. ALPR ne primjenjuje prag; prag je
  `acceptThreshold` u rule chainu. Na 107 označenih isječaka uz prag 0,95 prolazi 87 od 98 točnih očitanja i
  nijedno od 9 pogrešnih. Prosjek znakova propustio bi pogrešna očitanja (npr. `VK1308J` umjesto `VK308J` ima
  prosjek 0,987, a najmanji znak 0,927).
- Očitanje, `present` i `left` su različiti ključevi, pa pravilo koje reagira na `plate` ne okida na ostale poruke.
- Isto vozilo šalje se jednom: trag koji se unutar 5 s pojavi na mjestu poslanog vozila je to isto vozilo, a ista
  registracija na istoj rampi ne šalje se ponovno 10 s (`COOLDOWN_S`), osim ako je između stigao `left`.
- ALPR ne ponavlja čitanje: jedno očitanje po vozilu, pa rule chain nema stanje „ponovi“.

## RPC metode

| metoda | uređaj | poziva | parametri | odgovor | timeout |
|---|---|---|---|---|---|
| `open` | `EntranceGate`, `ExitGate` | rule chain | `{"reason": "AUTHORIZED_ENTRY", "plate": "ZG1234AB"}` | `success`, `state`, `reason` (pri grešci) | 3 s |
| `close` | `EntranceGate`, `ExitGate` | rule chain | `{"reason": "VEHICLE_PASSED"}` | `success`, `state` | 3 s |
| `approve` | `EntranceGate`, `ExitGate` | gumb na dashboardu | `{"plate": "ZG1234AB"}` | presreće ga rule chain i ne šalje uređaju | – |
| `deny` | `EntranceGate`, `ExitGate` | gumb na dashboardu | `{}` | presreće ga rule chain | – |

Razlozi za `open`: `AUTHORIZED_ENTRY`, `AUTHORIZED_EXIT`, `MANUAL`, `HOLD_OPEN`. Za `close`: `VEHICLE_PASSED`,
`MANUAL`. ALPR nema RPC metoda.

## Asset `Garage`

Rule chain čuva postavke i stanje garaže kao atribute asseta `Garage` (server), a događaje kao njegovu telemetriju.

| atribut | primjer | tko ga mijenja |
|---|---|---|
| `totalSpots` | `6` | provisioning |
| `policy` | `"open"` ili `"allowlist"` | operater |
| `allowlist` | `["ZG1234AB", "RI937KO"]` | operater |
| `acceptThreshold` | `0.95` | tim nakon mjerenja na maketi |
| `pricingProfile` | `"demo"` ili `"real"` | operater |
| `freeSpots` | `4` | rule chain iz telemetrije `esp32-spots` |
| `activeSessions` | `{"ZG1234AB": {"sessionId": "S-20261019-083112-4F2A", "entryTime": 1760862672000, "entryMode": "AUTO", "entryConfidence": 0.97}}` | rule chain |

| telemetrija asseta | kada |
|---|---|
| `decision`, `decisionReason`, `direction`, `plate`, `confidence`, `manual`, `operator` | svaka odluka |
| `entry` = 1 ili `exit` = 1 | svaki ulazak i izlazak (zbroj po satu = broj ulazaka) |
| `sessionId`, `durationMin`, `price`, `entryMode`, `exitMode` | zatvaranje sesije |
| `manualRequired` | `true` dok čeka operatera, `false` nakon odluke |

## Pravila odlučivanja

Rule chain reagira na telemetriju `ALPR-Entrance` (smjer ulaz) i `ALPR-Exit` (smjer izlaz):

| poruka | odluka |
|---|---|
| `plate` neprazan, ispravan format, `conf` ≥ `acceptThreshold` | automatska odluka: `GRANTED` (RPC `open`) ili `DENIED` s razlogom |
| prazan `plate`, neispravan format ili `conf` < `acceptThreshold` | `MANUAL_REQUIRED`: alarm, nikad automatsko otvaranje |
| `present` dok je rampa puštena (od `open` do `left`) | RPC `open` (`HOLD_OPEN`) |
| `left` dok je rampa puštena | RPC `close` (`VEHICLE_PASSED`) |

- Rule chain sam provjerava format (TBEL: isti uzorak i popis oznaka gradova kao
  `SOFTWARE/edge/plate_ocr/normalize.py`).
- Rampa je „puštena“ od automatskog ili ručnog `open` do `left` s te rampe; `present` za vozilo koje nije pušteno
  ništa ne otvara.
- Razlozi odbijanja: `GARAGE_FULL`, `ALREADY_INSIDE`, `NOT_ON_ALLOWLIST` (samo uz `policy: allowlist`),
  `NO_ACTIVE_SESSION` (izlaz).
- Slobodna mjesta = `min(freeSpots, totalSpots − broj aktivnih sesija)`; `UNKNOWN` se ne broji kao slobodno.
- Ručna radnja (`approve`, `deny`, `open` i `close` s dashboarda) uvijek se bilježi s `manual: true` i operaterom.

## Stanje u kodu ALPR-a

Kod je u `SOFTWARE/alpr`: praćenje u `main.py`, OCR u `ocr.py`, slanje u `gate.py`. Testovi bez kamere su u
`SOFTWARE/alpr/tests`; na Jetsonu i laboratorijskom ThingsBoardu verzija 2.1 još nije isprobana.

| zahtjev | stanje |
|---|---|
| ALPR sam šalje očitanje i odlazak (`plate`, `conf`, `left`), QoS 1, token iz `tb.env`, TLS, ništa ne sprema dok nije spojen, 10 s bez ponavljanja | ✅ `gate.py` |
| gateway API: `v1/gateway/connect` i `v1/gateway/telemetry`, regija ulaza kao `ALPR-Entrance`, izlaza kao `ALPR-Exit` | ✅ `gate.py`; uređaj tokena na ThingsBoardu mora imati *Is gateway*, a dok nema, `TB_GATEWAY=0` šalje kao dosad na `v1/devices/me/telemetry` |
| `conf` = najmanja vjerojatnost znaka, bez praga u ALPR-u | ✅ `ocr.py` |
| `plate` samo ASCII | ✅ `gate.py` (`ocr.py` dijakritike vraća samo za log) |
| nečitljivo vozilo (`plate: ""`) i njegov `left` | ✅ `main.py`, `gate.py`; i kad OCR javi grešku |
| `present` svake 4 s | ✅ `main.py` (tracker) |
| telemetrija `alpr-service` svakih 30 s (`uptimeS`, `version`, `cameraOk`) | ✅ `main.py`, `gate.py`; `cameraOk` je `false` ako kamera 5 s ne da sliku |
| jedna kamera, regije ulaza i izlaza | ⬜ napisano, nije isprobano na Jetsonu |

## Alati

```bash
# telemetrija kao da je šalje ESP32 senzora (token gatewaya esp32-spots)
mosquitto_pub -h <host> -p 1884 -q 1 -u <TOKEN> -t v1/gateway/telemetry \
  -m '{"ParkingSpot-01": [{"state": "OCCUPIED", "stateCode": 1, "occupied": true, "sensorStatus": "OK"}]}'

# očitanje kao da ga šalje ALPR (token gatewaya alpr-service)
mosquitto_pub -h <host> -p 1884 -q 1 -u <TOKEN> -t v1/gateway/telemetry \
  -m '{"ALPR-Entrance": [{"plate": "ZG1234AB", "conf": 0.97}]}'
```
Na laboratorijskom ThingsBoardu: `-p 8883 --capath /etc/ssl/certs` (TLS). Na Jetsonu bez kamere, iz
`SOFTWARE/alpr`: `python3 gate.py entry ZG1234AB 0.97` (očitanje), `python3 gate.py entry "" 0` (nečitljivo),
`python3 gate.py entry ZG1234AB present` i `python3 gate.py entry ZG1234AB left`.

RPC prema uređaju bez dashboarda: REST API `POST /api/rpc/twoway/{deviceId}` s
`{"method": "open", "params": {"reason": "MANUAL"}}`.

## Razlike od verzije 2.0

- Nema RPC-a `readPlate`: ALPR sam šalje očitanje, pa rule chain ne čeka odgovor (bio je rok od 10 s).
- `vehiclePresent`, `presenceEvent` (`ARRIVED`, `PRESENT`, `LEFT`) i `detectionConfidence` zamijenjeni su
  porukama očitanje, `present` i `left`; dolazak vozila je samo očitanje.
- `ocrConfidence` je sada `conf`, istog značenja (najmanja vjerojatnost znaka), ali iz jednog najboljeg isječka
  umjesto glasanja preko 3.
- Nema statusa `NO_PLATE`, `INVALID_FORMAT` ni `CAMERA_ERROR`: nečitljivo je prazan `plate`, format provjerava rule
  chain, a kvar kamere javlja `cameraOk: false`.
- ThingsBoard je laboratorijski (port 8883, TLS), ne laptop u mreži makete (port 1884).

## Kako se ugovor mijenja

1. Prijedlog (issue ili poruka Patriku) s razlogom.
2. Patrik mijenja ovaj dokument, a Anja izvoz rule chaina i provisioning (`SOFTWARE/thingsboard`) u **jednom** PR-u.
3. Unos u [odluke.md](../upravljanje/odluke.md), obavijest na tjednom sastanku.
