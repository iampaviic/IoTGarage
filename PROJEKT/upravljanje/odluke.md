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

### D-008 Pločice: tiskane, 60 mm, poznati font
- **Odluka:** sve pločice generira `SOFTWARE/alpr/tools/generate_plates.py` (izmišljene, HR format, 60 × 12,7 mm). OCR ima dva motora: Tesseract (opći) i usporedbu s predlošcima istog fonta (vrlo pouzdan za naše pločice); rezultati glasaju.
- **Posljedice:** pločice tiskane drugim fontom smanjit će pouzdanost – ne mijenjati font bez ponovnog mjerenja.
- **Izmjena:** tim je za ALPR odabrao YOLO (detekcija pločice, TensorRT na Jetsonu) i fast-plate-ocr (OCR) umjesto OpenCV detektora i Tesseracta s predlošcima. Na 107 isječaka tiskanih pločica OCR je točan u 98 slučajeva; greške su uglavnom grb pročitan kao „1“ ([ograničenja ALPR-a](../testiranje/ogranicenja-alpr.md)).

### D-009 Pravila odluke i naplate
- Pragovi 0.85 / 0.60 i 3 pokušaja ([komunikacijski ugovor](../sustav/komunikacijski-ugovor.md#pravila-odlučivanja)). Naplata i demo profil (1 minuta = 1 sat): [model-podataka.md](../sustav/model-podataka.md#pravilo-naplate).
- **Izmjena (D-014):** pravila su u rule chainu ThingsBoarda. Pouzdanost je najmanja vjerojatnost znaka, prag je atribut `acceptThreshold` asseta `Garage` (početno 0,95, potvrditi mjerenjem); ponovni pokušaji su u ALPR-u, pa nema praga 0,60 ni odluke `RETRY`.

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
