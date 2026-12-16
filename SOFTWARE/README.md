# SOFTWARE – izvorni programski kod

<!-- gitlab:od-tjedna=9 -->
Instalacija i pokretanje: [INSTALL.md](INSTALL.md).
<!-- /gitlab -->

Svaka podmapa ima `README.md` s uputama za taj dio sustava: tko je zadužen, kako se koristi i što još treba
napraviti. Kod je na engleskom, upute na hrvatskom.

Odabrana je varijanta B ([D-014](../PROJEKT/upravljanje/odluke.md#d-014-odluke-donosi-thingsboard-varijanta-b)):
odluke, sesije i naplatu radi rule chain u ThingsBoardu, a na Jetsonu radi samo ALPR. Mape označene s *(A)* su kod
varijante A: ostaju kao referenca, za testove i simulaciju, ali se u demonstraciji ne pokreću.

| mapa | sadržaj |
|---|---|
| [ugovor/](ugovor) *(A)* | Python paket `garage_contract` (ugovor 1.1): MQTT teme, 15 JSON shema poruka, validacija, MQTT klijent, monitor poruka; komunikacijski ugovor kao kod, koriste ga svi dijelovi |
| [integracija/](integracija) *(A)* | simulacija cijelog sustava na jednom računalu (`simulacija.py`, `scenarij.py`), konfiguracija Mosquitta, end-to-end testovi |
| [senzori/](senzori) | čvor senzora mjesta: firmware za ESP32 + 6× HC-SR04 i LED traka s ledicom po mjestu (C++, PlatformIO projekt u `firmware/`), Python simulator, alati za kalibraciju i test 20×; firmware treba prebaciti na ThingsBoard |
| [rampe/](rampe) | čvor rampi: firmware za ESP32 + 2× servo i tipke (C++, PlatformIO projekt u `firmware/`), Python simulator i blizanac stroja stanja s testovima; firmware treba prebaciti na ThingsBoard (RPC) |
| [alpr/](alpr) | ALPR na Jetsonu: YOLO (detekcija pločice) i fast-plate-ocr, prijava ThingsBoardu kao gateway uređaj (u izradi); stari paket `plate_detector` (OpenCV) s generatorom izmišljenih pločica i sintetskim skupom slika koji koriste testovi |
| [edge/](edge) *(A)* | Python paket `garage-edge`: OCR (`plate_ocr`), ALPR servis s praćenjem vozila pred rampom i lokalna kontrola pristupa (`edge_service`), konfiguracija `edge.example.yaml`, `deploy/` (Docker, nativna instalacija, systemd servisi za Jetson Orin Nano) |
| [thingsboard/](thingsboard) | ThingsBoard CE (`docker-compose.yml`), provisioning uređaja i alarma (`provision/`), dva dashboarda (`dashboards/`); rule chain s odlukama, sesijama i naplatom (u izradi); most MQTT → ThingsBoard (`bridge/`) je kod varijante A |
| [baza/](baza) *(A)* | Python paket `parking_sessions`: SQLite baza parkirnih sesija, naplata, allow-lista, CLI `parking-sessions`; pravilo naplate i njegovi testovi su referenca za TBEL skriptu |
| [maketa/](maketa) | izvorne datoteke makete: 3D dijelovi (OpenSCAD `.scad` + gotovi `.stl` u `3d/`), generator tlocrta i kalkulator kamere (`alati/`), tlocrt (`nacrt/`), dijagrami ožičenja (WireViz, `elektronika/`) |
| [mobilna-aplikacija/](mobilna-aplikacija) | mobilna aplikacija za analitiku garaže (u izradi) |
| [izvrsne-verzije/](izvrsne-verzije) | izvršne verzije (firmware `.bin`, Docker slika, APK), dodaju se na kraju projekta |
| `requirements-dev.txt` | sve Python ovisnosti za razvoj i testove |
| `pytest.ini` | popis testova; `pytest` iz ove mape pokreće sve |

## Prevođenje

Python paketi se ne prevode, nego se instaliraju s `pip install -r requirements-dev.txt`. Firmware se prevodi
PlatformIO-om (`pio run`), a 3D dijelovi OpenSCAD-om. Naredbe su u [INSTALL.md](INSTALL.md).
