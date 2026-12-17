# Entiteti, telemetrija i alarmi u ThingsBoardu

Odabrana je varijanta B ([D-014](../upravljanje/odluke.md#d-014-odluke-donosi-thingsboard-varijanta-b)): uređaji
šalju podatke izravno ThingsBoardu, a rule chain donosi odluke. Ključevi telemetrije i RPC metode opisani su u
[komunikacijskom ugovoru 2.0](komunikacijski-ugovor.md). Entitete stvara `SOFTWARE/thingsboard/provision/provision.py`,
koji za varijantu B treba doraditi (gateway uređaji, atributi asseta, uvoz rule chaina).

## Asset

| ime | tip | atributi (server) | telemetrija | relacije |
|---|---|---|---|---|
| Garage | Garage | `name`, `totalSpots`, `address`, `timezone`, `policy`, `allowlist`, `acceptThreshold`, `pricingProfile`, `freeSpots`, `activeSessions` | `decision`, `decisionReason`, `direction`, `plate`, `confidence`, `manual`, `operator`, `entry`, `exit`, `sessionId`, `durationMin`, `price`, `entryMode`, `exitMode`, `manualRequired`, `full` | `Contains` → svi uređaji (alarmi se propagiraju na asset) |

## Uređaji

| uređaj | profil | spaja se preko | telemetrija | atributi (server) |
|---|---|---|---|---|
| esp32-spots | SpotController (gateway) | vlastiti token | `freeSpots`, `occupiedSpots`, `unknownSpots`, `rssi`, `uptimeS`, `fwVersion` | – |
| ParkingSpot-01 … 06 | ParkingSpot | `esp32-spots` | `state`, `stateCode` (0 slobodno, 1 zauzeto, −1 nepoznato), `occupied`, `distanceCm`, `sensorStatus` | `spotId`, `name`, `index`, `xPos`, `yPos` |
| esp32-gates | GateController (gateway) | vlastiti token | `rssi`, `uptimeS`, `fwVersion` | – |
| EntranceGate, ExitGate | Gate | `esp32-gates` | `state`, `stateCode` (0 CLOSED, 1 OPENING, 2 OPEN, 3 CLOSING), `source`, `lastReason`; rule chain dodaje `ackTimeout` | `gate`, `name` |
| alpr-service | AlprService (gateway) | vlastiti token | `uptimeS`, `version`, `cameraOk` | – |
| ALPR-Entrance, ALPR-Exit | ALPR | `alpr-service` | `vehiclePresent`, `presenceEvent`, `detectionConfidence`; rule chain nakon svakog `readPlate` sprema `plate`, `status`, `ocrConfidence`, `processingMs`, `alprFailing` | `gate`, `name` |

Uređaj `Garage-Edge` (gateway bridgea) i uređaji `access-control` i `tb-bridge` pripadaju varijanti A i u
varijanti B se ne stvaraju.

Za analitiku: `entry`/`exit` = 1 po događaju na assetu → zbroj po satu = broj ulazaka/izlazaka; `durationMin` i
`price` šalju se pri zatvaranju sesije → prosjek / zbroj po danu. Dashboardi zato čitaju asset `Garage` umjesto
uređaja `Garage-Edge`.

## Pravila alarma

| gdje | alarm | ozbiljnost | stvara se kad | gasi se kad |
|---|---|---|---|---|
| profil ParkingSpot | Senzor mjesta ne radi | MAJOR | `sensorStatus` ∉ {OK, SIMULATED} | `sensorStatus` ∈ {OK, SIMULATED} |
| profil Gate | Rampa ne potvrđuje naredbe | MAJOR | `ackTimeout = true` (RPC `open`/`close` istekao) | `ackTimeout = false` (sljedeći uspješan RPC) |
| profil ALPR | ALPR uzastopno ne uspijeva | MAJOR | `alprFailing = true` (3 nepouzdana ili neuspjela `readPlate` zaredom) | `alprFailing = false` |
| asset Garage | Garaža puna | WARNING | `full = true` | `full = false` |
| asset Garage | Potrebna ručna intervencija | WARNING | `manualRequired = true` | operater odluči |
| profili gatewaya | Uređaj nije dostupan | MAJOR | atribut `active = false` (ThingsBoard ga postavlja nakon *inactivity timeouta*) | `active = true` |

Kad `esp32-spots` nije aktivan, rule chain njegova mjesta ne broji kao slobodna; firmware sam javlja `TIMEOUT`
nakon 5 neuspjelih mjerenja jednog senzora.

## RPC (gumbi na dashboardu)

| uređaj | metoda | parametri | što se dogodi |
|---|---|---|---|
| EntranceGate / ExitGate | `open`, `close` | – | rule chain bilježi ručnu radnju (`manual: true`) i prosljeđuje RPC rampi |
| EntranceGate / ExitGate | `approve` | `{"plate": "ZG1234AB"}` (prazno = zadnja očitana) | rule chain presretne RPC, otvori ili zatvori sesiju i pošalje `open` |
| EntranceGate / ExitGate | `deny` | `{}` | rule chain bilježi odbijanje i gasi „Potrebna ručna intervencija“ |
