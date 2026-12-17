# Arhitektura sustava

Vlasnik dokumenta je Patrik. Promjena koja utječe na više podsustava ide kroz ovaj dokument i
[komunikacijski-ugovor.md](komunikacijski-ugovor.md) te se bilježi u [odluke.md](../upravljanje/odluke.md).

Tim je odabrao **varijantu B** ([D-014](../upravljanje/odluke.md#d-014-odluke-donosi-thingsboard-varijanta-b)):
sve odluke, parkirne sesije i naplatu radi ThingsBoard (rule chain). Edge računalo radi samo kamere i ALPR.
Prijašnja varijanta A, u kojoj odlučuje edge računalo, opisana je u [varijanta-a.md](varijanta-a.md); njezin kod
(`SOFTWARE/edge`, `SOFTWARE/baza`, `SOFTWARE/thingsboard/bridge`) ostaje u repozitoriju kao referenca i za
simulaciju, ali se u varijanti B ne pokreće.

## 1. Minimalni sustav (cilj)

Vozilo dolazi do ulaza → kamera ga vidi i ALPR javlja ThingsBoardu da je vozilo stiglo → ThingsBoard traži
očitanje registracije i odlučuje → rampa se otvara i zatvara kad kamera više ne vidi vozilo → senzor mjesta
mijenja stanje nakon parkiranja, a ledica tog mjesta na LED traci postaje crvena → sve je vidljivo na dashboardu.
Na izlazu se registracija ponovno očitava, ThingsBoard izračunava trajanje i cijenu i zatvara parkirnu sesiju.

## 2. Blok-dijagram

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
    ALPR["ALPR: prisutnost vozila,<br/>detekcija + OCR"]
  end

  subgraph Laptop["Laptop u lokalnoj mreži"]
    subgraph TB["ThingsBoard CE"]
      MQ[MQTT transport]
      RE[Rule engine]
      TDB[(Baza)]
      DASH[Dashboardi]
      API[REST API]
    end
  end

  subgraph Mobitel
    APP[Mobilna aplikacija]
  end

  ESPS -- telemetrija --> MQ
  ESPR <-- telemetrija, RPC --> MQ
  CAM -- USB --> ALPR
  ALPR <-- telemetrija, RPC --> MQ
  MQ <--> RE
  RE --- TDB
  DASH --- TDB
  DASH -- ručno odobri --> RE
  API --- TDB
  API --> APP
```

| blok | uloga | tko | kod |
|---|---|---|---|
| UZV senzori, ESP32 senzora, LED traka | šest senzora iznad mjesta; ESP32 je *gateway* uređaj u ThingsBoardu i šalje stanje svakog mjesta te broj slobodnih mjesta; LED traku vodi sam (zelena slobodno, crvena zauzeto) | Toma | `SOFTWARE/senzori` |
| tipke, ESP32 rampi, servo | dva servo motora pokreću rampe, tipke ručno otvaraju rampu; ESP32 je *gateway* za uređaje `EntranceGate` i `ExitGate` i prima RPC `open`/`close`; na rampi nema senzora vozila ni svjetla | Luka | `SOFTWARE/rampe` |
| USB kamere, ALPR | po jedna kamera na ulazu i izlazu; ALPR (YOLO + fast-plate-ocr) javlja dolazak i odlazak vozila i na RPC `readPlate` vraća očitanje s pouzdanošću; jedini servis izvan ThingsBoarda | Sven (detekcija), Lukas (OCR) | `SOFTWARE/alpr` |
| ThingsBoard: rule chain | odluke o ulasku i izlasku, parkirne sesije, naplata, alarmi, RPC naredbe rampama, ručno odobravanje | Anja (vlasnica), Luka (pravila), Lovro (sesije i naplata), Lukas (ALPR RPC) **[PRIJEDLOG]** | `SOFTWARE/thingsboard` |
| ThingsBoard: baza i dashboardi | telemetrija, atributi, alarmi; nadzorni i analitički dashboard | Anja, Leo (analitika) | `SOFTWARE/thingsboard` |
| Mobilna aplikacija | čita analitiku iz ThingsBoarda preko REST API-ja | Leo | `SOFTWARE/mobilna-aplikacija` |

Maketu, napajanje, ožičenje i nosače rade Patrik i Lovro (`SOFTWARE/maketa`). Ugovor, integraciju i demonstraciju
vodi Patrik.

Sve automatske odluke donosi ThingsBoard. Bez ThingsBoarda ili mreže ulaz i izlaz ne rade automatski: rampe se
otvaraju samo tipkom na maketi, a firmware ih sam zatvara 10 s nakon otvaranja.

Uređaji se spajaju na ugrađeni MQTT ThingsBoarda (*access token* uređaja). To nije opći broker: uređaj šalje samo
svoje podatke i prima samo svoje RPC naredbe, pa uređaji ne razgovaraju izravno, nego sve ide preko rule chaina
([MQTT Device API](https://thingsboard.io/docs/reference/mqtt-api/),
[Gateway MQTT API](https://thingsboard.io/docs/reference/gateway-mqtt-api/),
[RPC](https://thingsboard.io/docs/user-guide/rpc/),
[čvor *rpc call request*](https://thingsboard.io/docs/user-guide/rule-engine-2-0/nodes/action/rpc-call-request/)).

## 3. Tok ulaska

```mermaid
sequenceDiagram
  participant V as Vozilo
  participant A as ALPR (Jetson)
  participant TB as ThingsBoard (rule chain)
  participant DB as Baza ThingsBoarda
  participant R as ESP32 rampi
  participant O as Operater (dashboard)
  V->>A: staje pred rampu, kamera vidi pločicu
  A->>TB: ALPR-Entrance: vehiclePresent true, presenceEvent ARRIVED
  TB->>A: RPC readPlate
  A->>A: do 3 isječka: OCR, glasanje
  A-->>TB: odgovor: plate, ocrConfidence, status
  TB->>DB: čita postavke, slobodna mjesta, aktivne sesije
  alt pouzdanost ≥ prag, ispravan format, ima mjesta, nije već unutra
    TB->>DB: nova sesija, odluka GRANTED
    TB->>R: RPC open (EntranceGate)
    R-->>TB: odgovor: success, OPENING
  else pouzdanost < prag, NO_PLATE ili ALPR ne odgovori
    TB->>DB: alarm „Potrebna ručna intervencija“
    O->>TB: ručno odobri (registracija)
    TB->>DB: nova sesija (MANUAL)
    TB->>R: RPC open
  else garaža puna ili vozilo već unutra
    TB->>DB: odluka DENIED (GARAGE_FULL, ALREADY_INSIDE)
  end
  loop svake 4 s dok kamera vidi pušteno vozilo
    A->>TB: presenceEvent PRESENT
    TB->>R: RPC open (HOLD_OPEN)
  end
  V->>A: prolazi, pločica izlazi iz kadra
  A->>TB: vehiclePresent false, presenceEvent LEFT
  TB->>R: RPC close (VEHICLE_PASSED)
```

- Ponovni pokušaji čitanja ostaju u ALPR-u: na jedan `readPlate` uzme do 3 isječka istog vozila, glasa i vrati
  jedan rezultat. Rule chain zato nema stanje „ponovi“: sve ispod praga ide na ručno odobrenje.
- Prag je atribut asseta `Garage` (`acceptThreshold`). Pouzdanost je najmanja vjerojatnost znaka; početni prag
  0,95 treba potvrditi mjerenjem ([ograničenja ALPR-a](../testiranje/ogranicenja-alpr.md)).
- Ako ALPR ne odgovori u 10 s (postavka čvora *rpc call request*), rule chain to tretira kao nečitljivo očitanje.
- Ručno odobravanje: gumb na dashboardu šalje RPC `approve` s registracijom koju operater potvrdi ili ispravi.
  Rule chain tu poruku presretne, otvori sesiju i tek onda rampi pošalje `open`. Bez sesije bi isto vozilo na
  izlazu bilo odbijeno (`NO_ACTIVE_SESSION`).
- ALPR javlja `LEFT` tek kad pločicu ne vidi 2 s, pa rule chain zatvara rampu odmah (bez čvora za kašnjenje).

## 4. Tok izlaska

```mermaid
sequenceDiagram
  participant V as Vozilo
  participant A as ALPR (Jetson)
  participant TB as ThingsBoard (rule chain)
  participant DB as Baza ThingsBoarda
  participant R as ESP32 rampi
  participant O as Operater (dashboard)
  V->>A: staje pred rampu (izlaz)
  A->>TB: ALPR-Exit: presenceEvent ARRIVED
  TB->>A: RPC readPlate
  A-->>TB: odgovor: plate, ocrConfidence
  TB->>DB: traži aktivnu sesiju
  alt pouzdanost ≥ prag i sesija postoji
    TB->>TB: TBEL skripta: trajanje i cijena
    TB->>DB: zatvori sesiju, spremi trajanje i cijenu
    TB->>R: RPC open (ExitGate)
  else pouzdanost < prag ili nema sesije
    TB->>DB: alarm „Potrebna ručna intervencija“<br/>ili odluka DENIED NO_ACTIVE_SESSION
    O->>TB: ručno odobri (registracija)
    TB->>DB: zatvori sesiju ako postoji
    TB->>R: RPC open (ExitGate)
  end
  A->>TB: presenceEvent LEFT
  TB->>R: RPC close
```

- Skripta računa cijenu istim [pravilom naplate](model-podataka.md#pravilo-naplate) kao
  `SOFTWARE/baza/parking_sessions/pricing.py`; testovi tog modula služe kao popis graničnih slučajeva za skriptu.
- Izlaz: ako nema točnog pogotka, rule chain može probati varijantu bez „1“ iza oznake grada (grb pročitan kao
  znamenka) i prihvatiti je samo ako odgovara točno jednoj aktivnoj sesiji; inače ručno.

## 5. Raspored (deployment)

| uređaj | što pokreće | kako |
|---|---|---|
| laptop u lokalnoj mreži (≥ 4 GB RAM) | ThingsBoard CE s rule chainom i dashboardima | `SOFTWARE/thingsboard/docker-compose.yml`; MQTT uređaja na portu 1884, web na 8080 |
| edge računalo: NVIDIA Jetson Orin Nano, 2 USB kamere | ALPR (YOLO + fast-plate-ocr) u Dockeru | `SOFTWARE/alpr` |
| 2x ESP32 | firmware senzora i rampi, spojeni izravno na ThingsBoard | PlatformIO |
| router ili hotspot makete | Wi-Fi za ESP32, Jetson i laptop | laptop i Jetson trebaju fiksne adrese |

Laptop, Jetson i oba ESP32 moraju biti u istoj mreži; ESP32 i ALPR spajaju se na IP adresu laptopa. ThingsBoard
vremena bilježi sam (vrijeme primitka), pa ESP32 ne treba NTP.

## 6. Što ako podsustav nije dostupan (degradirani rad)

| ispadne | posljedica | ponašanje sustava |
|---|---|---|
| ThingsBoard, laptop ili mreža do njega | nema automatskih odluka ni dashboarda | rampe rade samo tipkom; firmware zatvara rampu 10 s nakon otvaranja; senzori i LED traka rade lokalno; podaci iz tog razdoblja se gube |
| kamera | vozilo se ne primijeti, nema čitanja | ništa se ne pokreće; operater otvara tipkom ili gumbom na dashboardu |
| ALPR (Jetson) | nema dolaska vozila ni čitanja | ThingsBoard označi uređaj neaktivnim (alarm); operater otvara tipkom ili gumbom |
| ALPR ne pročita pouzdano | nema automatske odluke | alarm „Potrebna ručna intervencija“; operater odobrava gumbom; razlog se bilježi |
| ESP32 senzora | nema stanja mjesta | ThingsBoard označi uređaj neaktivnim (alarm „Uređaj nije dostupan“); rule chain mjesta tog uređaja ne broji kao slobodna |
| jedan senzor | jedno mjesto nepoznato | firmware nakon 5 neuspjelih mjerenja javlja `UNKNOWN`/`TIMEOUT`; ne broji se kao slobodno |
| ESP32 rampi | rampa ne potvrđuje | RPC `open` istekne → alarm „Rampa ne potvrđuje naredbe“ |
| Wi-Fi | ESP32 offline | ESP32 se sam ponovno spaja (svakih 5 s) i ponovno šalje stanja |

Privatnost i sigurnost su opisane u [06-privatnost-i-sigurnost.md](../dokumentacija/06-privatnost-i-sigurnost.md).

## 7. Usporedba s varijantom A

| | A – lokalno odlučivanje (edge) | B – ThingsBoard (odabrano) |
|---|---|---|
| MQTT | Mosquitto na edge računalu, vlastite teme `garage/...` | ugrađeni MQTT ThingsBoarda, API uređaja i gatewaya |
| parkirne sesije | SQLite na edge računalu | atributi i telemetrija asseta `Garage` |
| odluke i naplata | Python servis (`SOFTWARE/edge`), pokriven testovima | rule chain (TBEL skripte), izvozi se kao JSON u repozitorij |
| edge računalo | broker, ALPR, kontrola pristupa, baza, bridge | samo ALPR |
| bez ThingsBoarda ili mreže | ulaz i izlaz rade, podaci se šalju naknadno | automatski ulaz i izlaz ne rade, rampe samo tipkom |
| testiranje | unit i e2e testovi u repozitoriju | ručno u ThingsBoardu i skripte preko REST API-ja |
| vrijeme odziva | lokalno | ovisi o Wi-Fi-ju do laptopa |
