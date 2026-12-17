# Instalacija i pokretanje

Odabrana je varijanta B ([D-014](../PROJEKT/upravljanje/odluke.md#d-014-odluke-donosi-thingsboard-varijanta-b)):
ThingsBoard na laptopu donosi odluke, oba ESP32 i ALPR na Jetsonu spajaju se izravno na njega. Simulacija i edge
servis (odjeljci 3 i 6b) su kod varijante A i ostaju kao referenca i rezerva za demonstraciju.

Sve naredbe se pokreću iz mape `SOFTWARE`, osim ako piše drugačije. Detaljnije upute su u
[korisničkim uputama](../PROJEKT/dokumentacija/03-korisnicke-upute.md),
[tehničkoj dokumentaciji](../PROJEKT/dokumentacija/04-tehnicka-dokumentacija.md) i `README.md` svake podmape.

## 1. Preduvjeti

| program | Windows | Linux (Ubuntu) |
|---|---|---|
| git | [git-scm.com](https://git-scm.com/download/win) | `sudo apt install git` |
| Python ≥ 3.8 (preporuka 3.11 ili 3.12) | [python.org](https://www.python.org/downloads/), u instalaciji označi "Add python.exe to PATH" | `sudo apt install python3 python3-venv` |
| Tesseract OCR (samo varijanta A) | [UB Mannheim](https://github.com/UB-Mannheim/tesseract/wiki), zatim `C:\Program Files\Tesseract-OCR` dodaj u PATH | `sudo apt install tesseract-ocr` |
| Mosquitto (varijanta A; `mosquitto_pub` za testiranje ThingsBoarda) | [mosquitto.org](https://mosquitto.org/download/), zatim `C:\Program Files\mosquitto` dodaj u PATH | `sudo apt install mosquitto mosquitto-clients` |
| Docker (ThingsBoard na laptopu, ALPR na Jetsonu) | [Docker Desktop](https://www.docker.com/products/docker-desktop/) (traži WSL 2) | [docs.docker.com/engine/install](https://docs.docker.com/engine/install/ubuntu/) |
| VS Code + PlatformIO (firmware) | [code.visualstudio.com](https://code.visualstudio.com), zatim *Extensions* → "PlatformIO IDE" | isto, ili `pip install platformio` |

Opcionalno: OpenSCAD (3D dijelovi), WireViz i Graphviz (sheme ožičenja).

PATH na Windowsu: *Start* → "environment variables" → *Path* → *New*. Zatim otvori novi terminal i provjeri
`git --version`, `python --version`, `tesseract --version` i `docker --version`.

## 2. Python okruženje i testovi (laptop)

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
pytest                             # svi testovi, ~1 min
```

Ako Windows PowerShell odbije `activate`, jednom pokreni `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.
U svakom novom terminalu ponovno uđi u mapu `SOFTWARE` i aktiviraj `.venv` (u promptu piše `(.venv)`).

## 3. Simulacija varijante A bez hardvera

```bash
python integracija/simulacija.py --broker
python integracija/simulacija.py --broker --interactive    # sam upravljaš, upute se ispišu
python -m garage_contract.monitor                          # u drugom terminalu: sve MQTT poruke
```

Simulacija pokreće Mosquitto, simulatore senzora i rampi, ALPR sa sintetskom kamerom, kontrolu pristupa i bazu te
odigra demo scenarij: ulaz, parkiranje, nečitljivu pločicu s ručnim odobrenjem, izlaz bez sesije i izlaz s cijenom.
Na kraju ispiše cijenu i `poruke koje krše ugovor: 0`. Odluke tu donosi edge servis (varijanta A), ne ThingsBoard;
emulator uređaja za varijantu B još ne postoji.

## 4. ThingsBoard (laptop ili server s ≥ 4 GB RAM)

```bash
cd thingsboard
docker compose up -d                # prvo pokretanje traje par minuta
python provision/provision.py       # uređaji, alarmi, dashboardi; smije se pokrenuti više puta
```

Web je na <http://localhost:8080>, prijava `tenant@thingsboard.org` / `tenant`. Prije demonstracije promijeni
lozinku (ikona profila → *Change password*) i od tada `provision.py` pokreći s `--password <nova>`.

Port 1884 je MQTT na koji se spajaju oba ESP32 i ALPR. Laptop treba fiksnu adresu u mreži makete, a vatrozid mora
propuštati portove 1884 i 8080. Svaki od tri gateway uređaja (`esp32-spots`, `esp32-gates`, `alpr-service`) ima
svoj *access token*: *Entities → Devices →* uređaj *→ Copy access token*. Token se upisuje u `secrets.h` ili
konfiguraciju ALPR-a i ne komita se.

Za varijantu B `provision.py` treba doraditi (gateway uređaji, atributi asseta `Garage`, uvoz rule chaina); dotad
radi kako je napisan za varijantu A. Simulacija varijante A s ThingsBoardom: `python integracija/simulacija.py --broker --tb`.

## 5. Firmware za ESP32 (čvor senzora i čvor rampi)

Za svaki čvor (`senzori/firmware` i `rampe/firmware`):

1. Kopiraj `include/secrets.example.h` u `include/secrets.h` i upiši vrijednosti (`secrets.h` se ne komita):

   | vrijednost | značenje |
   |---|---|
   | `WIFI_SSID`, `WIFI_PASSWORD` | mreža makete |
   | `MQTT_HOST`, `MQTT_PORT` | varijanta B: IP laptopa s ThingsBoardom, 1884 (varijanta A: IP edge računala, 1883) |
   | `MQTT_USER`, `MQTT_PASSWORD` | varijanta B: *access token* gateway uređaja, prazna lozinka (varijanta A: prazno = anonimno) |
   | `NTP_SERVER` | samo varijanta A; ThingsBoard bilježi vrijeme primitka |

   Firmware još šalje na teme varijante A (`garage/...`). Dok se ne prebaci na Gateway API i RPC ThingsBoarda
   ([ugovor 2.1](../PROJEKT/sustav/komunikacijski-ugovor.md)), radi samo s Mosquittom.

2. `pio run -d senzori/firmware -t upload` prevede firmware i učita ga na ESP32. PlatformIO sam preuzme biblioteke
   iz `platformio.ini`.
3. `pio device monitor -d senzori/firmware` otvori serijski monitor (115200 baud).

Unit testovi na računalu, bez pločice: `pio test -e native -d senzori/firmware`. Pinovi i pragovi su u
`include/config.h`, a shema spajanja u [PROJEKT/maketa/shema-spajanja.md](../PROJEKT/maketa/shema-spajanja.md).

## 6. Edge računalo (Jetson Orin Nano)

a) Varijanta B: na Jetsonu radi samo ALPR (YOLO + fast-plate-ocr) u Dockeru, s obje kamere. Spaja se na
ThingsBoard kao gateway `alpr-service` (IP laptopa, port 1884, token). Kod i upute dodaje tim ALPR-a u
[alpr/](alpr/README.md); kamere se mapiraju preko stalnih imena `/dev/v4l/by-id/...`, a ne `/dev/video0`.
Nakon postavljanja jednom pokreni `sudo bash alpr/deploy/install_autostart.sh`: od tada se ALPR pokreće sam pri
svakom uključenju Jetsona (systemd servis `garage-alpr`), bez tipkovnice i SSH-a
([Automatsko pokretanje](alpr/README.md#automatsko-pokretanje-plug-and-play)).

b) Varijanta A (referenca), Docker:

```bash
cp edge/edge.example.yaml edge/edge.yaml          # prilagoditi (kamere, pragovi)
cd edge/deploy
cp .env.example .env                              # upisati TB_HOST = IP računala s ThingsBoardom
docker compose -f docker-compose.edge.yml -f docker-compose.camera.yml up -d --build
# bez kamera izostaviti docker-compose.camera.yml - sintetska kamera
```

c) Varijanta A, nativno (JetPack 6 = Ubuntu 22.04, ili bilo koji Ubuntu s Pythonom ≥ 3.8):

```bash
bash edge/deploy/install_native.sh
```

Skripta instalira Mosquitto i Tesseract, napravi `.venv` u ovoj mapi i kopira `edge/edge.example.yaml` u
`edge/edge.yaml`. Zatim prema uputama koje ispiše uključi systemd servise iz `edge/deploy/` (u `.service`
datotekama zamijeni korisnika `garage` i putanje svojima). JetPack 6 ima Python 3.10 i OpenCV, pa skripta koristi
sistemski OpenCV.

Kamere: po jedna USB kamera na ulazu i izlazu. Svaka USB kamera zauzme dva čvora (`/dev/video0` i `/dev/video1`),
pa je druga kamera obično `/dev/video2`; provjeri s `v4l2-ctl --list-devices` i upiši brojeve u `gates` u
`edge.yaml` i u `docker-compose.camera.yml`. Kamera ujedno javlja da je vozilo pred rampom (`alpr.presence`), jer
na rampama nema senzora vozila.

Konfiguracija varijante A je u `edge/edge.yaml` (kamera, pragovi pouzdanosti, naplata, privatnost; objašnjenja su u
`edge.example.yaml`). Varijable okruženja nadjačavaju `edge.yaml`. Za Docker se postavljaju u `edge/deploy/.env`
(predložak `.env.example`: `TB_HOST`, `TB_GATEWAY_TOKEN`, `EDGE_CONFIG`, `PRICING_PROFILE`), a za nativnu
instalaciju u `.service` datotekama:

| varijabla | značenje |
|---|---|
| `MQTT_HOST`, `MQTT_PORT`, `MQTT_USERNAME`, `MQTT_PASSWORD`, `MQTT_KEEPALIVE` | MQTT broker |
| `GARAGE_DB` | putanja SQLite baze sesija |
| `GARAGE_SPOTS` | broj parkirnih mjesta |
| `PRICING_PROFILE` | `real` ili `demo` (demo: 1 minuta = 1 sat) |
| `ALPR_SOURCE` | `camera`, `sim` (sintetske slike) ili `images` (mapa s fotografijama, `images_dir` u `edge.yaml`; tada nema praćenja prisutnosti vozila) |
| `TB_HOST`, `TB_MQTT_PORT`, `TB_GATEWAY_TOKEN` | ThingsBoard za most |
| `TB_BUFFER` | datoteka međuspremnika kad ThingsBoard nije dostupan |
| `TB_URL`, `TB_USER`, `TB_PASSWORD` | za `provision.py` i alate |

## 7. Maketa

```bash
python maketa/alati/tlocrt.py --scale 24 --spots 6 --print-tiles
python maketa/alati/kamera_kalkulator.py
python maketa/elektronika/generiraj_sheme.py      # treba wireviz
openscad -o maketa/3d/stl/rampa_sg90.stl maketa/3d/rampa_sg90.scad
```

Gotovi STL dijelovi za 3D ispis su u `maketa/3d/stl/`. Popis komponenti i nacrt su u [PROJEKT/maketa](../PROJEKT/maketa).
