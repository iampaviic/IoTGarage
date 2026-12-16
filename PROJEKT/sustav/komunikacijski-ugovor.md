# Komunikacijski ugovor (verzija 2.0, ThingsBoard)

Ugovor odabrane arhitekture ([varijanta B](arhitektura.md), [D-014](../upravljanje/odluke.md#d-014-odluke-donosi-thingsboard-varijanta-b)):
ESP32 i ALPR razgovaraju izravno s ThingsBoardom, a odluke donosi rule chain. Ugovor varijante A (Mosquitto,
teme `garage/...`, paket `garage_contract`) je [komunikacijski-ugovor-v1.md](komunikacijski-ugovor-v1.md).

**[PRIJEDLOG]** Imena ključeva, RPC metoda i razloga u ovom dokumentu treba potvrditi (Patrik, Anja, Luka, Toma,
Lukas) i isprobati na ThingsBoardu CE 4.2.1 prije izmjene firmwarea. JSON sheme za verziju 2.0 još ne postoje;
sheme u `SOFTWARE/ugovor` vrijede samo za verziju 1.1.

## Opća pravila

| pravilo | vrijednost |
|---|---|
| protokol | MQTT 3.1.1 na ugrađeni MQTT transport ThingsBoarda na laptopu; port 1884 (mapiranje u `SOFTWARE/thingsboard/docker-compose.yml`) |
| prijava | korisničko ime = *access token* uređaja; token je u `secrets.h` (ESP32) ili konfiguraciji ALPR-a, nikad u repozitoriju |
| gatewayi | tri fizička klijenta spajaju se kao *gateway* uređaji: `esp32-spots`, `esp32-gates`, `alpr-service`; svaki šalje podatke za svoje podređene uređaje ([Gateway MQTT API](https://thingsboard.io/docs/reference/gateway-mqtt-api/)) |
| format | JSON objekt, UTF-8, ključevi `camelCase` |
| QoS | 1 |
| vrijeme | ESP32 ne šalje vrijeme; ThingsBoard bilježi vrijeme primitka. ALPR smije slati `ts` (ms od 1970., UTC) |
| registracije | velika slova, bez razmaka i crtica, samo ASCII (`CK4323T`, ne `ČK4323T`); dijakritike samo za prikaz |
| dostupnost | ThingsBoard prati aktivnost uređaja (atribut `active`, *inactivity timeout*); svaki gateway šalje vlastitu telemetriju barem svakih 30 s |
| RPC | dvosmjerni (*two-way*); ThingsBoard dodjeljuje `id`, odgovor nosi isti `id`; rampa odgovara u 3 s, ALPR u 10 s |

## MQTT teme

| tema | smjer | tko | sadržaj |
|---|---|---|---|
| `v1/gateway/connect` | gateway → TB | svi gatewayi | `{"device": "EntranceGate"}` za svaki podređeni uređaj nakon spajanja |
| `v1/gateway/telemetry` | gateway → TB | svi gatewayi | telemetrija podređenih uređaja |
| `v1/gateway/rpc` | oba smjera | `esp32-gates`, `alpr-service` | RPC zahtjevi podređenim uređajima i odgovori |
| `v1/devices/me/telemetry` | gateway → TB | svi gatewayi | vlastita telemetrija gatewaya (zdravlje, sažetak) |

```json
{"ParkingSpot-01": [{"state": "OCCUPIED", "stateCode": 1, "occupied": true, "distanceCm": 6.4, "sensorStatus": "OK"}]}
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
| `ALPR-Entrance`, `ALPR-Exit` | `alpr-service` | `vehiclePresent`, `presenceEvent` (`ARRIVED`, `PRESENT`, `LEFT`), `detectionConfidence` | na događaj prisutnosti |
| `alpr-service` | – | `uptimeS`, `version`, `cameraOk` po kameri | svakih 30 s |

Prisutnost vozila (ALPR):
- `ARRIVED`: potvrđeni track pločice (3 slike zaredom) unutar ROI-ja kamere.
- `PRESENT`: svake 4 s dok je vozilo u kadru; rule chain tada drži puštenu rampu otvorenom.
- `LEFT`: pločica nije viđena 2 s; rule chain odmah zatvara rampu.

Rampa: RPC `open` dok je rampa otvorena produljuje otvorenost; bez nove naredbe firmware je zatvara 10 s nakon
zadnjeg `open` (`source: AUTO_CLOSE`). Tipka na rampi otvara lokalno i javlja `source: BUTTON`.

## RPC metode

| metoda | uređaj | poziva | parametri | odgovor | timeout |
|---|---|---|---|---|---|
| `readPlate` | `ALPR-Entrance`, `ALPR-Exit` | rule chain | `{"reason": "VEHICLE_ARRIVED"}` (ili `MANUAL`, `TEST`) | `status`, `plate`, `rawText`, `ocrConfidence`, `detectionConfidence`, `crops`, `processingMs` | 10 s |
| `open` | `EntranceGate`, `ExitGate` | rule chain | `{"reason": "AUTHORIZED_ENTRY", "plate": "ZG1234AB"}` | `success`, `state`, `reason` (pri grešci) | 3 s |
| `close` | `EntranceGate`, `ExitGate` | rule chain | `{"reason": "VEHICLE_PASSED"}` | `success`, `state` | 3 s |
| `approve` | `EntranceGate`, `ExitGate` | gumb na dashboardu | `{"plate": "ZG1234AB"}` | presreće ga rule chain i ne šalje uređaju | – |
| `deny` | `EntranceGate`, `ExitGate` | gumb na dashboardu | `{}` | presreće ga rule chain | – |

Razlozi za `open`: `AUTHORIZED_ENTRY`, `AUTHORIZED_EXIT`, `MANUAL`, `HOLD_OPEN`. Za `close`: `VEHICLE_PASSED`,
`MANUAL`.

Odgovor na `readPlate`:
```json
{"status": "OK", "plate": "ZG1234AB", "rawText": "ZG 1234-AB", "ocrConfidence": 0.97,
 "detectionConfidence": 0.94, "crops": 3, "processingMs": 412}
```
- `status`: `OK`, `NO_PLATE`, `INVALID_FORMAT`, `CAMERA_ERROR`. Za `NO_PLATE` i `CAMERA_ERROR` je `plate: null`.
- `ocrConfidence` je najmanja vjerojatnost znaka nakon glasanja preko do 3 isječka istog vozila, ne prosjek.
- ALPR ne primjenjuje prag i ne odlučuje; uvijek vraća ono što je pročitao.

## Asset `Garage`

Rule chain čuva postavke i stanje garaže kao atribute asseta `Garage` (server), a događaje kao njegovu telemetriju.

| atribut | primjer | tko ga mijenja |
|---|---|---|
| `totalSpots` | `6` | provisioning |
| `policy` | `"open"` ili `"allowlist"` | operater |
| `allowlist` | `["ZG1234AB", "RI937KO"]` | operater |
| `acceptThreshold` | `0.95` | tim nakon mjerenja |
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

| očitanje | odluka |
|---|---|
| `status: OK`, ispravan format, `ocrConfidence` ≥ `acceptThreshold` | automatska odluka: `GRANTED` ili `DENIED` s razlogom |
| `ocrConfidence` < `acceptThreshold`, `NO_PLATE`, `INVALID_FORMAT`, `CAMERA_ERROR` ili istekao `readPlate` | `MANUAL_REQUIRED`: alarm, nikad automatsko otvaranje |

- Ponovni pokušaji su u ALPR-u (do 3 isječka po `readPlate`), pa rule chain nema odluku `RETRY`.
- Rule chain sam provjerava format (TBEL: isti uzorak i popis oznaka gradova kao
  `SOFTWARE/edge/plate_ocr/normalize.py`), ne samo `status`.
- Razlozi odbijanja: `GARAGE_FULL`, `ALREADY_INSIDE`, `NOT_ON_ALLOWLIST` (samo uz `policy: allowlist`),
  `NO_ACTIVE_SESSION` (izlaz).
- Slobodna mjesta = `min(freeSpots, totalSpots − broj aktivnih sesija)`; `UNKNOWN` se ne broji kao slobodno.
- Ručna radnja (`approve`, `deny`, `open` i `close` s dashboarda) uvijek se bilježi s `manual: true` i operaterom.

## Alati

```bash
# telemetrija kao da je šalje ESP32 senzora (token gatewaya esp32-spots)
mosquitto_pub -h <laptop> -p 1884 -u <TOKEN> -t v1/gateway/telemetry \
  -m '{"ParkingSpot-01": [{"state": "OCCUPIED", "stateCode": 1, "occupied": true, "sensorStatus": "OK"}]}'
```
RPC prema uređaju bez dashboarda: REST API `POST /api/rpc/twoway/{deviceId}` s
`{"method": "open", "params": {"reason": "MANUAL"}}`.

## Kako se ugovor mijenja

1. Prijedlog (issue ili poruka Patriku) s razlogom.
2. Patrik mijenja ovaj dokument, a Anja izvoz rule chaina i provisioning (`SOFTWARE/thingsboard`) u **jednom** PR-u.
3. Unos u [odluke.md](../upravljanje/odluke.md), obavijest na tjednom sastanku.
