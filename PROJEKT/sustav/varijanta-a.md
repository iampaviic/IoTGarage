# Varijanta A: lokalno odlučivanje na edge računalu (nije odabrana)

**Nije odabrana** ([D-014](../upravljanje/odluke.md#d-014-odluke-donosi-thingsboard-varijanta-b)). Tim je odabrao
varijantu B, u kojoj odluke donosi ThingsBoard: [arhitektura.md](arhitektura.md). Ovaj dokument opisuje kod koji je
napisan za varijantu A i ostaje u repozitoriju kao referenca i za simulaciju: `SOFTWARE/edge`, `SOFTWARE/baza`,
`SOFTWARE/thingsboard/bridge`, `SOFTWARE/ugovor` i `SOFTWARE/integracija`. Ugovor te varijante je
[komunikacijski-ugovor-v1.md](komunikacijski-ugovor-v1.md).

## 1. Minimalni sustav (cilj)

Vozilo dolazi do ulaza → kamera ga vidi i očitava registraciju → edge računalo lokalno odlučuje → rampa se
otvara i zatvara kad kamera više ne vidi vozilo → senzor mjesta mijenja stanje nakon parkiranja, a ledica tog
mjesta na LED traci postaje crvena → sve je vidljivo u ThingsBoardu. Na izlazu se registracija
ponovno očitava, izračunava se trajanje i cijena te se zatvara parkirna sesija.

## 2. Blok-dijagram

U varijanti A odluke se donose lokalno na edge računalu i sustav radi i bez ThingsBoarda.

```mermaid
flowchart LR
  subgraph Maketa
    S1[UZV senzori x6] --> ESPS[ESP32 senzora]
    LED[LED traka:<br/>ledica po mjestu] --- ESPS
    BTN[tipke za otvaranje] --> ESPR[ESP32 rampi]
    SERVO[2x servo] --- ESPR
    CAM[2x USB kamera]
  end

  subgraph Edge["Edge računalo (Jetson Orin Nano)"]
    MQ[(MQTT broker)]
    ALPR["ALPR: prisutnost vozila,<br/>detekcija + OCR"]
    AC[Access control]
    DB[(SQLite)]
    BR[ThingsBoard bridge]
  end

  subgraph Oblak["Laptop / server"]
    TB[ThingsBoard CE + dashboard]
  end

  subgraph Mobitel
    APP[Mobilna aplikacija]
  end

  ESPS -- MQTT --> MQ
  ESPR <-- MQTT --> MQ
  CAM -- USB --> ALPR
  ALPR <--> MQ
  AC <--> MQ
  AC --- DB
  BR <--> MQ
  BR -- gateway API --> TB
  TB -- RPC gumbi --> BR
  TB -- REST API --> APP
```

| blok | uloga | tko | kod |
|---|---|---|---|
| UZV senzori, ESP32 senzora, LED traka | šest senzora iznad mjesta; ESP32 preko Wi-Fi-ja i MQTT-a javlja stanje mjesta; na LED traci svako mjesto ima svoju ledicu: zelena slobodno, crvena zauzeto | Toma | `SOFTWARE/senzori` |
| tipke, ESP32 rampi, servo | dva servo motora pokreću rampe, tipke ručno otvaraju rampu; na rampi nema senzora vozila ni svjetla | Luka | `SOFTWARE/rampe` |
| USB kamere, ALPR | po jedna kamera na ulazu i izlazu; kamera javlja da je vozilo pred rampom (pločica u kadru) i da je otišlo, a na zahtjev se čita registracija: detekcija pločice (Sven) i OCR (Lukas) na edge računalu | Sven, Lukas | `SOFTWARE/alpr`, `SOFTWARE/edge` |
| Access control, SQLite | odluke o ulasku i izlasku, naredbe rampama, parkirne sesije i naplata | Lukas, Luka (pravila), Lovro (baza) | `SOFTWARE/edge`, `SOFTWARE/baza` |
| ThingsBoard bridge | šalje podatke ThingsBoardu (MQTT gateway API) i čuva ih dok veza ne radi | Anja | `SOFTWARE/thingsboard` |
| ThingsBoard CE | dashboard, alarmi, gumbi za ručno odobravanje (RPC natrag preko bridgea) | Anja, Leo (analitika) | `SOFTWARE/thingsboard` |
| Mobilna aplikacija | čita analitiku iz ThingsBoarda preko REST API-ja | Leo | `SOFTWARE/mobilna-aplikacija` |

Maketu, napajanje, ožičenje i nosače rade Patrik i Lovro (`SOFTWARE/maketa`). Ugovor, integraciju i demonstraciju
vodi Patrik.

Ulazak i izlazak rade lokalno i bez ThingsBoarda. ThingsBoard je digitalni blizanac, nadzor i analitika i nikad
nije jedina komponenta potrebna za otvaranje rampe.

## 3. Tok ulaska

```mermaid
sequenceDiagram
  participant V as Vozilo
  participant R as ESP32 rampe
  participant AC as Access control
  participant A as ALPR servis
  participant DB as SQLite
  participant TB as ThingsBoard (preko bridgea)
  V->>A: staje na zaustavnu crtu, kamera vidi pločicu (3 slike zaredom)
  A->>AC: alpr/entrance/presence {vehiclePresent:true}
  AC->>A: alpr/entrance/trigger {requestId}
  A->>A: do 3 slike: detekcija → OCR → glasanje
  A->>AC: alpr/entrance/event {plate, ocrConfidence}
  alt confidence ≥ 0.85, ima mjesta, nije već unutra
    AC->>DB: otvori sesiju
    AC->>R: gate/entrance/command {OPEN, requestId}
    R->>AC: gate/entrance/state {OPENING, requestId, success}
    AC-->>TB: access/decision GRANTED,<br/>session/event OPENED, summary
  else 0.60 – 0.85
    AC->>A: novi trigger (RETRY, do 3 pokušaja)
  else < 0.60 ili 3 neuspjela pokušaja
    AC-->>TB: access/decision MANUAL_REQUIRED<br/>→ alarm, gumb „Ručno odobri ulaz“
  end
  loop dok kamera vidi vozilo koje je pušteno
    AC->>R: svake 4 s OPEN (HOLD_OPEN): rampa ostaje gore
  end
  V->>A: prolazi ispod rampe, pločica izlazi iz kadra
  A->>AC: alpr/entrance/presence {vehiclePresent:false}
  AC->>R: nakon 2 s gate/entrance/command {CLOSE, VEHICLE_PASSED}
```

Rampa nema senzor vozila. Ako edge ne pošalje ni `OPEN` ni `CLOSE`, rampa se sama zatvori 10 s nakon zadnjeg
`OPEN`-a (npr. kad edge ili Wi-Fi ne rade).

## 4. Tok izlaska

```mermaid
sequenceDiagram
  participant V as Vozilo
  participant R as ESP32 rampe
  participant AC as Access control
  participant A as ALPR servis
  participant DB as SQLite
  V->>A: dolazi na izlaz, kamera vidi pločicu
  A->>AC: alpr/exit/presence {vehiclePresent:true}
  AC->>A: alpr/exit/trigger
  A->>AC: alpr/exit/event {plate, ocrConfidence}
  AC->>DB: pronađi aktivnu sesiju →<br/>zatvori, trajanje, cijena
  AC->>R: gate/exit/command OPEN
  AC-->>AC: session/event SESSION_CLOSED<br/>{durationS, price}
  Note over AC: nema aktivne sesije →<br/>DENIED NO_ACTIVE_SESSION<br/>(ručna intervencija)
  Note over AC,R: vozilo prođe → kamera ga izgubi → CLOSE nakon 2 s (kao na ulazu)
```

## 5. Raspored (deployment)

| uređaj | što pokreće | kako |
|---|---|---|
| edge računalo: NVIDIA Jetson Orin Nano, 2 USB kamere | MQTT broker, `edge_service all`, `tb_bridge` | Docker (`SOFTWARE/edge/deploy/docker-compose.edge.yml` + `docker-compose.camera.yml`) ili nativno (`install_native.sh`) |
| laptop (ili drugi uređaj s ≥ 4 GB RAM) | ThingsBoard CE | `SOFTWARE/thingsboard/docker-compose.yml` |
| 2x ESP32 | firmware senzora i rampi | PlatformIO |
| laptop bez hardvera (razvoj) | sve od gore + simulatori | `python SOFTWARE/integracija/simulacija.py --broker` |

Edge računalo je Jetson Orin Nano (JetPack 6, Ubuntu 22.04); kod radi na svakom Linux računalu s Dockerom ili
Pythonom ≥ 3.8, pa i na laptopu. Odabir je zabilježen u [odluke.md](../upravljanje/odluke.md) (D-004).

## 6. Što ako podsustav nije dostupan (degradirani rad)

| ispadne | posljedica | ponašanje sustava |
|---|---|---|
| ThingsBoard ili mreža prema njemu | nema dashboarda | ulaz/izlaz rade normalno; bridge sprema podatke u `tb-buffer.db` i šalje ih s izvornim vremenom kad se veza vrati (testirano) |
| MQTT broker / edge računalo | nema automatskih odluka | rampe i dalje rade lokalno: tipka za ručno otvaranje, automatsko zatvaranje 10 s nakon otvaranja |
| kamera | vozilo se ne primijeti, nema čitanja | dolazak se ne javlja pa se ništa ne pokreće; operater otvara tipkom na rampi ili gumbom na dashboardu |
| ALPR (OCR) | nema pouzdanog čitanja | 3 pokušaja → `MANUAL_REQUIRED` + alarm; operater odobrava gumbom na dashboardu ili CLI-jem; razlog se bilježi |
| ESP32 senzora | nema stanja mjesta | Last Will → mjesta postaju `UNKNOWN` (nikad "slobodno"), alarm "Uređaj nije dostupan" |
| jedan senzor | jedno mjesto nepoznato | firmware nakon 5 neuspjelih mjerenja javlja `UNKNOWN`/`TIMEOUT`; ne broji se kao slobodno |
| ESP32 rampi | rampa ne potvrđuje | access control ponovi naredbu jednom (isti `requestId`), zatim alarm `GATE_NO_ACK` |
| Wi-Fi | ESP32 offline | ESP32 se sam ponovno spaja (svakih 5 s); stanja se ponovno objavljuju nakon spajanja |

Vrijeme u porukama je UTC ([komunikacijski ugovor v1](komunikacijski-ugovor-v1.md)); privatnost i sigurnost su opisane u
[06-privatnost-i-sigurnost.md](../dokumentacija/06-privatnost-i-sigurnost.md).
