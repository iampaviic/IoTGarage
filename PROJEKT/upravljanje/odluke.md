# Dnevnik odluka

Kratki zapisi odluka koje utječu na više članova (format: kontekst → odluka → posljedice).
Odluke označene **[PRIJEDLOG]** pripremljene su unaprijed – potvrdite ih ili promijenite na prvom sastanku.

### D-001 Lokalni MQTT broker (Mosquitto) na edge računalu
- **Kontekst:** ThingsBoard ima vlastiti MQTT, ali s fiksnim temama i autentikacijom po uređaju; generička MQTT integracija postoji samo u PE/Cloud izdanju.
- **Odluka:** svi uređaji i servisi razgovaraju preko Mosquitta na edge računalu; prema ThingsBoardu ide samo bridge kao *gateway uređaj* (Gateway MQTT API, radi u CE).
- **Posljedice:** ulaz/izlaz rade bez ThingsBoarda; bridge mora imati međuspremnik (napravljeno: SQLite buffer).
- **Izmjena (D-014):** u odabranoj varijanti B nema Mosquitta; uređaji se spajaju izravno na ThingsBoard (Gateway MQTT API), a bridge se ne koristi.

### D-002 ID mjesta `P01` i u temi i u poruci
- **Kontekst:** prijedlog je imao `spot/01/telemetry` i `"spotId": "P01"` – dvije oznake za isto.
- **Odluka:** `garage/parking/spot/P01/telemetry`.
- **Posljedice:** ThingsBoard uređaj se zove `ParkingSpot-01` (mapira bridge).

### D-003 Ugovor kao JSON Schema + Python paket
- **Odluka:** teme i sheme su kod (`SOFTWARE/ugovor/garage_contract`), dokument ih opisuje. Svaki test, simulator i servis provjerava poruke.
- **Posljedice:** promjena ugovora = promjena sheme + primjera u jednom PR-u (CI).
- **Izmjena (D-014):** `garage_contract` (ugovor v1.1) vrijedi samo za kod varijante A. Ugovor 2.0 za ThingsBoard je zasad dokument ([komunikacijski-ugovor.md](../sustav/komunikacijski-ugovor.md)), bez shema.

### D-004 Jetson Orin Nano kao edge računalo
- **Kontekst:** prvi prijedlog bio je Raspberry Pi (Jetson Nano kao rezerva). Tim je odlučio da edge računalo bude NVIDIA Jetson Orin Nano: JetPack 6 (Ubuntu 22.04, Python 3.10), dovoljno snage da dvije kamere stalno prate trake, a GPU ostaje za kasniji neuronski detektor.
- **Odluka:** edge (Mosquitto, ALPR, access control, baza, bridge) radi na Jetson Orin Nanu, u Dockeru ili nativno (`install_native.sh`). Kod i dalje cilja Python ≥ 3.8 (CI testira 3.8 i 3.12), pa radi i na laptopu.
- **Posljedice:** Jetson ima vlastiti 19 V adapter iz kompleta, odvojen od 5 V razvoda makete; obje USB kamere spajaju se na njega.
- **Izmjena (D-014):** na Jetsonu radi samo ALPR (kamere); ThingsBoard s odlukama radi na laptopu u lokalnoj mreži.

### D-005 Dvije ESP32 pločice
- **Odluka:** jedan ESP32 za 6 senzora + LED traku, drugi za 2 rampe (servo, tipke, zujalica). Pinovi su u `config.h` oba projekta i u shemi spajanja.
- **Izmjena (D-012, D-013):** na rampama više nema IR senzora ni LED-ica; ledice mjesta su jedna LED traka.

### D-006 HC-SR04 iznad mjesta, gleda prema dolje
- **Kontekst:** vodoravno postavljen ultrazvučni senzor u maloj maketi hvata jeke od zidova.
- **Odluka:** senzor na "mostu" ~11 cm iznad poda: prazno ≈ 14 cm, auto ≈ 6–7 cm. Prag s histerezom, medijan 5, potvrda 3x.

### D-007 Kamera: dvije kamere ili jedna premještana
- **Kontekst:** jedna kamera ne vidi obje prednje pločice, a ruka rampe može zakloniti pogled.
- **Odluka:** kamera na mostu iznad trake, 200 mm iza crte rampe, 130 mm visoko, ruka rampe na 50–58 mm (provjereno kalkulatorom). Za početak jedna kamera koja se premješta između dva fiksna nosača; druga kamera (~20 €) ako budžet dopušta.
- **Izmjena (D-012):** kamera sada javlja i dolazak vozila, pa su potrebne dvije kamere. S jednom premještanom kamerom rampa bez kamere ima `presence: false` i vozilo se pušta tipkom ili s dashboarda.
- **Posljedice:** `edge.yaml` → `gates.*.camera`; vidi `PROJEKT/maketa/nacrt-makete.md`.
- **Izmjena (D-016):** jedna kamera za obje rampe, kadar podijeljen na regiju ulaza i regiju izlaza.

### D-008 Pločice: tiskane, 60 mm, poznati font
- **Odluka:** sve pločice generira `SOFTWARE/alpr/tools/generate_plates.py` (izmišljene, HR format, 60 × 12,7 mm). OCR ima dva motora: Tesseract (opći) i usporedbu s predlošcima istog fonta (vrlo pouzdan za naše pločice); rezultati glasaju.
- **Posljedice:** pločice tiskane drugim fontom smanjit će pouzdanost – ne mijenjati font bez ponovnog mjerenja.
- **Izmjena:** tim je za ALPR odabrao YOLO (detekcija pločice, TensorRT na Jetsonu) i fast-plate-ocr (OCR) umjesto OpenCV detektora i Tesseracta s predlošcima. Na 107 isječaka tiskanih pločica OCR je točan u 98 slučajeva; greške su uglavnom grb pročitan kao „1“ ([ograničenja ALPR-a](../testiranje/ogranicenja-alpr.md)).

### D-009 Pravila odluke i naplate
- Pragovi 0.85 / 0.60 i 3 pokušaja ([komunikacijski ugovor](../sustav/komunikacijski-ugovor.md#pravila-odlučivanja)). Naplata i demo profil (1 minuta = 1 sat): [model-podataka.md](../sustav/model-podataka.md#pravilo-naplate).
- **Izmjena (D-014):** pravila su u rule chainu ThingsBoarda. Pouzdanost je najmanja vjerojatnost znaka, prag je atribut `acceptThreshold` asseta `Garage` (početno 0,95, potvrditi mjerenjem); ponovni pokušaji su u ALPR-u, pa nema praga 0,60 ni odluke `RETRY`.
- **Izmjena (D-015):** pouzdanost je i dalje najmanja vjerojatnost znaka (ključ `conf`), ali iz jednog najboljeg isječka; ALPR ne ponavlja čitanje. Mjerenje na 107 isječaka: uz prag 0,95 prolazi 87 od 98 točnih očitanja i nijedno od 9 pogrešnih.

### D-010 SQLite za sesije
- **Odluka:** SQLite datoteka na edge računalu (bez servera), WAL način; ThingsBoard dobiva samo događaje.
- **Izmjena (D-014):** sesije su atributi i telemetrija asseta `Garage` u ThingsBoardu; SQLite se u varijanti B ne koristi.

### D-011 Vrijeme
- UTC ISO 8601 svugdje; ESP32 bez NTP-a šalje `timestamp: null`, primatelj koristi vrijeme primitka. Za demo bez interneta: NTP poslužitelj (chrony) na edge računalu → `NTP_SERVER` u `secrets.h`.
- **Izmjena (D-014):** ThingsBoard bilježi vrijeme primitka, pa ESP32 ne treba NTP.

### D-012 Rampa bez IR senzora i LED-ica; dolazak vozila javlja kamera
- **Kontekst:** tim je odlučio da na rampama neće biti IR senzora ni LED-ica. Bez senzora nešto drugo mora javiti da je vozilo stiglo i da je prošlo.
- **Odluka:** ALPR servis stalno gleda kamere (4 slike u sekundi, samo detekcija pločice) i šalje `garage/alpr/<gate>/presence` (retained): pločica na 3 slike zaredom = vozilo stiglo, 6 slika bez pločice = otišlo. Access control na dolazak pokreće čitanje, dok kamera vidi pušteno vozilo svake 4 s šalje rampi `OPEN` (`HOLD_OPEN`), a 2 s nakon odlaska `CLOSE` (`VEHICLE_PASSED`). Firmware rampe više nema `vehiclePresent`, sigurnosno ponovno otvaranje, stanje `ERROR` ni naredbu `RESET`; bez naredbe se sam zatvori 10 s nakon zadnjeg `OPEN`. Ugovor je zato verzija 1.1.
- **Posljedice:** svaka rampa treba svoju kameru (D-007). Rampa nema sigurnosni senzor: na maketi je to prihvatljivo (slab servo, plastični autić), a u stvarnoj garaži trebala bi induktivna petlja ili fotoćelija (R-17). Kamera koja ne vidi pločicu (prljava, zaklonjena) ne pokreće ništa; tada se koristi tipka ili dashboard (R-18).
- **Izmjena (D-014):** prisutnost i dalje javlja ALPR, ali ThingsBoardu (`presenceEvent` `ARRIVED`/`PRESENT`/`LEFT`); `HOLD_OPEN` i zatvaranje šalje rule chain, a 2 s čekanja prije zatvaranja prelazi u ALPR (`LEFT` tek nakon 2 s bez pločice).
- **Izmjena (D-015, D-016):** dolazak vozila je samo očitanje (`plate`, `conf`); dok je vozilo vidljivo ALPR šalje `present` svake 4 s, a nakon ~2,3 s bez pločice `left`. Obje rampe gleda jedna kamera.

### D-013 LED traka umjesto pojedinačnih ledica mjesta
- **Odluka:** jedna WS2812B traka (60 LED/m, 39 ledica) uz rub mosta iznad mjesta, na jednom pinu (GPIO25). Svako mjesto pali samo ledicu na svojoj sredini (`SPOT_LED[]` u `config.h`): zelena slobodno, crvena zauzeto, plava kad senzor ne radi. Ostale ledice su ugašene.
- **Posljedice:** položaj trake mijenja se samo u `SPOT_LED[]`; firmware ograničava svjetlinu (40/255), pa traka troši najviše ~0,4 A.

### D-014 Odluke donosi ThingsBoard (varijanta B)
- **Kontekst:** tim je odlučio da se odluke o ulasku i izlasku donose u ThingsBoardu, a ne na edge računalu.
  Varijanta B već je bila opisana kao jednostavnija alternativa; ThingsBoard radi na laptopu u lokalnoj mreži.
- **Odluka:** odabrana je varijanta B ([arhitektura.md](../sustav/arhitektura.md)). Oba ESP32 i ALPR spajaju se
  izravno na ugrađeni MQTT ThingsBoarda kao *gateway* uređaji (podređeni uređaji zadržavaju današnja imena:
  `ParkingSpot-0x`, `EntranceGate`, `ExitGate`, `ALPR-Entrance`, `ALPR-Exit`). Rule chain donosi odluke, vodi
  sesije i naplatu na assetu `Garage`, šalje RPC rampama i obrađuje ručno odobravanje. ALPR javlja prisutnost
  vozila i odgovara na RPC `readPlate`; ne odlučuje. Ugovor je verzija 2.0
  ([komunikacijski-ugovor.md](../sustav/komunikacijski-ugovor.md)).
- **Posljedice:**
  - Bez ThingsBoarda, laptopa ili Wi-Fi-ja nema automatskog ulaza ni izlaza; rampe rade samo tipkom (R-19).
  - Kod varijante A (`SOFTWARE/edge`, `SOFTWARE/baza`, `SOFTWARE/thingsboard/bridge`, `SOFTWARE/ugovor`,
    `SOFTWARE/integracija`) ostaje kao referenca i za simulaciju, ali se ne pokreće u demonstraciji.
  - Treba promijeniti firmware oba ESP32 (MQTT na ThingsBoard, Gateway API, RPC), ALPR (gateway klijent,
    `readPlate`), provisioning (gateway uređaji, atributi asseta) i dashboarde (podaci s asseta umjesto `Garage-Edge`)
    te napisati rule chain i izvoziti ga u `SOFTWARE/thingsboard/`.
  - Pravila iz `SOFTWARE/edge/edge_service/decisions.py` i naplata iz `SOFTWARE/baza/parking_sessions/pricing.py`
    prepisuju se u TBEL; njihovi testovi su popis slučajeva koje rule chain mora proći (R-20).
  - Zahtjev NFR-01 (rad bez ThingsBoarda) više ne vrijedi.
- **Izmjena (D-015):** ALPR ne odgovara na RPC `readPlate`, nego sam šalje očitanje; ugovor je verzija 2.1.
- **Izmjena (D-017):** ThingsBoard radi na laboratorijskom poslužitelju, ne na laptopu.

### D-015 ALPR sam šalje očitanje (ugovor 2.1)
- **Kontekst:** ugovor 2.0 predvidio je da rule chain na dolazak vozila pozove RPC `readPlate`, a ALPR odgovori
  očitanjem. Tim je ALPR napisao drukčije: Lukasov `gate.py` šalje očitanje čim ga OCR pročita i poruku kad vozilo
  ode. Rule chain još nije napisan.
- **Odluka:** ugovor slijedi kod ([komunikacijski-ugovor.md](../sustav/komunikacijski-ugovor.md), verzija 2.1).
  Nema `readPlate`; ALPR jednom po vozilu šalje očitanje (`plate`, `conf`), dok je vozilo vidljivo `present` svake
  4 s, a na odlasku `left`. Iz 2.0 ostaje: gateway `alpr-service` s uređajima `ALPR-Entrance` i `ALPR-Exit`,
  registracije samo ASCII, pouzdanost je najmanja vjerojatnost znaka, a prag je u rule chainu.
- **Posljedice:**
  - Rule chain je jednostavniji (nema RPC-a s odgovorom ni roka od 10 s), a ALPR ne glasa preko 3 isječka.
  - Jedno očitanje po vozilu: nesigurno ili nečitljivo očitanje ide operateru, nema ponovnog pokušaja.
  - Kod ALPR-a treba dopuniti: gateway API s oznakom rampe, najmanji znak umjesto prosjeka, ASCII, poruka za
    nečitljivo vozilo, `present` i telemetrija zdravlja (popis u ugovoru, „Stanje u kodu ALPR-a“). Mjerenje je
    pokazalo da prosjek znakova uz sadašnji prag 0,50 propušta svih 9 pogrešnih očitanja od 107 isječaka.
  - ThingsBoard je laboratorijski ([D-017](#d-017-laboratorijski-thingsboard)).

### D-016 Jedna kamera za obje rampe
- **Kontekst:** D-007 i D-012 tražile su kameru po rampi. Prof. Kušek predložio je jednu kameru podijeljenu na dvije
  regije (zapisnik 3. sastanka).
- **Odluka:** jedna kamera vidi ulaznu rampu na lijevoj strani kadra, a izlaznu na desnoj. ALPR reže svaki kadar na
  te dvije regije i svaku obrađuje kao zasebnu kameru (vlastito praćenje); regija ulaza šalje kao `ALPR-Entrance`,
  regija izlaza kao `ALPR-Exit`.
- **Posljedice:**
  - Kadar je 1920 × 1080, da pločice i u pola kadra imaju dovoljno piksela (OCR je provjeren na isječcima
    širokim od ~140 px naviše).
  - Pločica na granici regija ne čita se, pa između traka treba razmak ili pregrada.
  - Položaj kamere ovisi o novom tlocrtu makete.

### D-017 Laboratorijski ThingsBoard
- **Kontekst:** D-014 predvidjela je ThingsBoard na laptopu u mreži makete (Docker, MQTT na portu 1884). Tim od
  početka koristi ThingsBoard koji je laboratorij podigao (zapisnik 3. sastanka); na njemu su uređaji, dashboard i
  prvi rule chainovi, a ALPR (`gate.py`) se već spaja na njega.
- **Odluka:** ThingsBoard za razvoj i demonstraciju je laboratorijski. Uređaji se spajaju na njegov MQTT preko TLS-a
  (port 8883); adresa i pristup su izvan repozitorija. `SOFTWARE/thingsboard/docker-compose.yml` ostaje za lokalni
  razvoj.
- **Posljedice:**
  - Maketa treba vezu do laboratorijskog poslužitelja (Wi-Fi s izlazom na mrežu laboratorija ili internet); bez nje
    rampe rade samo tipkom (R-19).
  - Oba ESP32 trebaju MQTT preko TLS-a (`WiFiClientSecure` i CA certifikat poslužitelja).
  - Upute koje opisuju laptop s ThingsBoardom (vodič za voditelja, plan integracije, INSTALL) treba prepraviti.
