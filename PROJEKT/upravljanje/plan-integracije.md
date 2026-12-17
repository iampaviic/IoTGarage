# Plan integracije

Hardver se spaja dio po dio, jedan novi dio odjednom. Ono što još ne postoji zamjenjuje simulator ili laptop, pa se
svaki korak može isprobati i bez hardvera (stupac "bez hardvera"). Sljedeći korak počinje tek kad prethodni prođe
kriterij uspjeha. Rezultat upisuje Lovro u [testni zapisnik](../testiranje/testni-zapisnik.md): datum, tko,
prošlo ili palo, napomena.

Naredbe se pokreću iz mape `SOFTWARE` s aktiviranim `.venv` ([INSTALL.md](../../SOFTWARE/INSTALL.md)).

Plan je usklađen s varijantom B ([D-014](odluke.md#d-014-odluke-donosi-thingsboard-varijanta-b)): ESP32 i ALPR
spajaju se izravno na ThingsBoard na laptopu, a odluke donosi rule chain. Koraci H2, H4, H7, H9 i H10 traže firmware,
ALPR i rule chain prebačene na [ugovor 2.1](../sustav/komunikacijski-ugovor.md); dok to nije gotovo, isti koraci mogu
se odraditi po varijanti A (Mosquitto, edge servis), kako je bilo opisano u ranijoj verziji ovog plana.

## Prije prvog koraka

- U ThingsBoardu prati *Latest telemetry* uređaja i uključi *debug* način na čvorovima rule chaina: vidi se svaka
  poruka, RPC i odluka.
- Prije svakog spajanja na ESP32 isključi napajanje i dvaput provjeri žice prema
  [shemi spajanja](../maketa/shema-spajanja.md).
- ESP32 i ALPR spajaju se na laptop s ThingsBoardom: `MQTT_HOST` = adresa laptopa, port 1884, korisničko ime =
  token gateway uređaja. Na Windowsu u vatrozidu dopusti portove 1884 i 8080 na privatnoj mreži.
- Uređaj koji još ne postoji emuliraj s laptopa naredbom `mosquitto_pub` i tokenom njegovog gatewaya
  ([ugovor 2.1, Alati](../sustav/komunikacijski-ugovor.md#alati)).

## Pregled

| korak | što | tko | rok | bez hardvera |
|---|---|---|---|---|
| H0 | napajanje bez elektronike | Patrik, Lovro | prije prvog spajanja | |
| H1 | jedan ultrazvučni senzor | Toma | KT2 | |
| H2 | senzori na ThingsBoardu (gateway `esp32-spots`) | Toma | KT6 | `mosquitto_pub` s tokenom `esp32-spots` |
| H3 | svih 6 senzora, kalibracija i test 20× | Toma, Lovro, Patrik | KT5 | |
| H4 | dashboard i brojanje slobodnih mjesta | Anja | KT6 | emulirani `esp32-spots` |
| H5 | jedan servo | Luka | KT2 | |
| H6 | obje rampe: tipke, sigurnosni testovi | Luka, Patrik | KT5 | |
| H7 | rampe na ThingsBoardu (RPC `open`/`close`) | Luka | KT6 | RPC s dashboarda prema emuliranom `esp32-gates` |
| H8 | kamere, detekcija (YOLO), OCR i dolazak vozila | Sven, Lukas, Patrik | KT5 ≥ 90 %, KT6 ALPR na ThingsBoardu | OCR na `testdata/crops` |
| H9 | cijeli ulaz kroz ThingsBoard | Anja, Luka, Lukas | KT6 | rule chain s emuliranim ALPR-om i rampama |
| H10 | izlaz, naplata i ručno odobravanje | svi | KT6 | rule chain s emuliranim uređajima |
| H11 | testovi otpornosti i proba demonstracije | svi | KT7 | `pytest integracija/tests -v` (isto vrti CI) |

## H0. Napajanje bez elektronike

Treba: adapter 5 V / 4 A, sklopka, WAGO spojnice, kondenzatori 1000 µF, multimetar.

1. Spoji adapter → sklopka → WAGO +5 V i WAGO GND ([shema](../maketa/shema-spajanja.md#napajanje-i-masa)).
2. Kondenzator 1000 µF stavi uz napajanje serva i uz LED traku. Duža nožica (+) ide na +5 V.
3. Uključi i izmjeri napon između +5 V i GND.

Uspjeh: 4,9–5,2 V. Jetson Orin Nano ima svoj 19 V adapter i ne spaja se na ovaj razvod.

## H1. Jedan ultrazvučni senzor

Treba: ESP32 senzora, jedan HC-SR04, otpornici 1 kΩ i 2 kΩ (ili 2 × 1 kΩ), protoboard.

1. Djelitelj za ECHO je obavezan, jer 5 V na ulazu uništi ESP32: ECHO → 1 kΩ → točka → 2 kΩ → GND. Točka ide na
   GPIO36 (mjesto P01).
2. Prije spajanja na ESP32 ulaz djelitelja spoji na +5 V i izmjeri izlaz. Mora biti 3,2–3,4 V.
3. HC-SR04: VCC na +5 V, GND na GND, TRIG na GPIO23. GND ESP32 spoji na zajednički GND.
4. Učitaj firmware ([INSTALL.md §5](../../SOFTWARE/INSTALL.md#5-firmware-za-esp32-čvor-senzora-i-čvor-rampi)) i u
   serijskom monitoru upiši `cal`. Stižu redci `CAL,P01,14.2`. Ostala mjesta javljaju grešku jer senzora još nema.
5. Stavi autić ispod senzora pa ga makni.

Uspjeh (TC-S01): prazno ~14 cm, s autićem ~6–7 cm, razlika veća od 4 cm.

## H2. Senzori na ThingsBoardu

1. U `secrets.h` upiši Wi-Fi, adresu laptopa, port 1884 i token gatewaya `esp32-spots` pa ponovno učitaj firmware.
2. Serijski `status` mora javiti `WiFi=1 MQTT=1`.
3. U ThingsBoardu uređaji `ParkingSpot-01` … `06` imaju svježu telemetriju `state`, a `esp32-spots` ima `freeSpots`.
4. Serijski `sim 3 1` simulira zauzeto P03, `sim off` vraća mjerenje.

Uspjeh: svih 6 mjesta je u ThingsBoardu, promjena stanja stiže za manje od 1 s.

## H3. Svih 6 senzora, kalibracija i test 20×

1. Na most makete (113 mm iznad poda) montiraj 6 nosača sa senzorima, svaki s djeliteljem, i LED traku (39 ledica,
   od zapadnog ruba P01). Kad mjesto promijeni stanje, ledica na sredini tog mjesta mora promijeniti boju; ako je
   pogrešna ledica, popravi `SPOT_LED[]` u `config.h`.
2. Kalibracija, s ESP32 spojenim USB-om na laptop:
   ```bash
   python senzori/tools/kalibracija.py --port COM5          # Linux: /dev/ttyUSB0; port piše u PlatformIO
   ```
   Prati upute (sva mjesta prazna, zatim autić redom na svako mjesto). Alat ispiše redke za `SPOTS[]` u
   `senzori/firmware/include/config.h` i tablicu za [tablica-pragova.md](../testiranje/tablica-pragova.md).
   "PROVJERITI montažu" znači da senzor nije okomit ili vidi zid.
3. Upiši pragove u `config.h` i ponovno učitaj firmware.
4. Test prihvaćanja preko MQTT-a:
   ```bash
   MQTT_HOST=192.168.1.10 python senzori/tools/provjera_20x.py --all --cycles 20 --out testni-zapis-senzori.md
   ```
   U Windows PowerShellu adresu brokera postavi prije naredbe: `$env:MQTT_HOST="192.168.1.10"`.
   Alat sluša Mosquitto (teme varijante A), pa se test radi s Mosquittom na laptopu dok firmware još ima varijantu A;
   za firmware varijante B alat treba prilagoditi (čitanje preko REST API-ja ThingsBoarda ili serijskog porta).

Uspjeh (TC-S02): 20/20 ciklusa i točno 40 promjena po mjestu. Svaka dodatna promjena je treperenje.

## H4. Dashboard i brojanje slobodnih mjesta

1. ThingsBoard radi na laptopu ([INSTALL.md §4](../../SOFTWARE/INSTALL.md#4-thingsboard-laptop-ili-server-s--4-gb-ram)),
   s gateway uređajima i rule chainom za varijantu B.
2. Rule chain prepisuje `freeSpots` s `esp32-spots` na asset `Garage`.
3. Stavi i makni autić na jednom mjestu i izmjeri vrijeme štopericom.

Uspjeh (TC-T01): tlocrt na dashboardu promijeni boju za manje od 3 s, a broj slobodnih mjesta na assetu je točan.

## H5. Jedan servo

Treba: ESP32 rampi, jedan SG90, kondenzator 1000 µF.

1. Servo se napaja s +5 V adaptera, nikad s ESP32. Smeđa žica je GND, crvena +5 V, narančasta (signal) ide na
   GPIO13. GND adaptera i GND ESP32 moraju biti spojeni.
2. Učitaj firmware rampi, u serijskom monitoru upiši `open e` pa `close e`.
3. Namjesti ruku na stup: zatvorena stoji ravno preko trake, otvorena je okrenuta uz otok. Ako kut ne odgovara,
   promijeni `closedAngle` i `openAngle` u `rampe/firmware/include/config.h` i ponovno učitaj firmware.

Uspjeh: ruka se glatko otvara i zatvara, a ESP32 se pritom ne resetira.

## H6. Obje rampe: tipke, sigurnosni testovi

1. Drugi servo ide na GPIO14, tipke između GPIO18/GPIO19 i GND
   ([pinovi](../maketa/shema-spajanja.md#čvor-rampi-esp32-2-esp32-gates)). Na rampama nema senzora vozila ni LED-ica.
2. Tipka: kratki pritisak otvara rampu; rampa se sama zatvori nakon 10 s.
3. Provedi [sigurnosne testove rampi](../testiranje/sigurnosni-testovi-rampi.md) (dio s kamerom nakon H9).

Uspjeh: svi sigurnosni testovi prolaze i upisani su u zapisnik.

## H7. Rampe na ThingsBoardu

1. U `secrets.h` upiši Wi-Fi, adresu laptopa, port 1884 i token gatewaya `esp32-gates`, ponovno učitaj firmware.
   Uređaji `EntranceGate` i `ExitGate` u ThingsBoardu imaju telemetriju `state`.
2. Pošalji RPC `open` gumbom na dashboardu ili preko REST API-ja (`POST /api/rpc/twoway/{deviceId}`,
   `{"method": "open", "params": {"reason": "MANUAL"}}`).

Uspjeh: stanja `OPENING → OPEN → CLOSING → CLOSED` i odgovor na RPC s `success: true` za manje od 1 s.

## H8. Kamera, detekcija i OCR

Prvo na laptopu, gdje se vidi slika, a tek onda na Jetsonu.

1. Isprintaj pločice: `python alpr/tools/generate_plates.py --out tablice`. PDF ispiši na 100 % na mat papiru i
   ravnalom provjeri kontrolnu crtu od 50 mm. Pločice zalijepi u držače na autićima.
2. Fokus (rizik R-02): snimi pločicu s 20, 25 i 30 cm. Jeftine kamere s fiksnim fokusom su mutne ispod ~30 cm.
   Ako je slika mutna, povećaj udaljenost ili uzmi kameru s autofokusom.
3. Snimanje treba OpenCV s prozorima (jednom):
   ```bash
   pip uninstall -y opencv-python-headless && pip install -e "alpr[gui]"
   python alpr/tools/capture_dataset.py --out alpr/dataset/real/v1 --plate ZG1234AB --lighting svijetlo --angle 0 --distance blizu
   ```
   RAZMAK sprema sliku, `q` izlazi. Snimi prvih 10 slika s kamerom na stvarnom položaju.
4. Detekcija i čitanje novim ALPR-om (YOLO + fast-plate-ocr, upute u `SOFTWARE/alpr`): YOLO uokviri pločicu, a
   OCR vrati registraciju i pouzdanost (najmanja vjerojatnost znaka).
5. Sven i Lukas skupe ≥ 300 označenih isječaka iz obje regije kadra (ulaz, izlaz) i izmjere točnost i prag pouzdanosti
   ([ograničenja ALPR-a](../testiranje/ogranicenja-alpr.md)).
6. Dolazak vozila: ALPR spojen na ThingsBoard kao `alpr-service`. Autić na zaustavnoj crti → na uređaju
   `ALPR-Entrance` očitanje (`plate`, `conf`) za manje od 2 s; autić prođe ispod rampe → `left`. Prazna traka i
   autići na parkiralištu ne smiju dati očitanje; inače suzi regiju te rampe (`REGIONS`).

Uspjeh: registracija točna s pouzdanošću iznad praga, a dolazak i odlazak vozila javljaju se u 10 od 10 pokušaja.
Detekcija ≥ 90 % i 0 pogrešno prihvaćenih čitanja na izmjerenom pragu.

## H9. Cijeli ulaz kroz ThingsBoard

1. Jetson radi ALPR s kamerom koja vidi obje rampe ([INSTALL.md §6](../../SOFTWARE/INSTALL.md#6-edge-računalo-jetson-orin-nano)), a
   oba ESP32 i ALPR spojeni su na ThingsBoard na laptopu.
2. Autić dođe na ulaz i stane na graničnik.
3. U *debug* zapisu rule chaina redom: očitanje s `ALPR-Entrance` (registracija i pouzdanost), odluka `GRANTED`
   na assetu `Garage`, RPC `open` prema `EntranceGate`. Rampa se otvara.
4. Gurni autić kroz rampu: `ALPR-Entrance` `left`, zatim RPC `close` (`VEHICLE_PASSED`). Rampa se zatvara tek kad
   je autić prošao.
5. Sesija je u atributu `activeSessions` asseta `Garage`.

Uspjeh (TC-I01): od zaustavljanja do otvaranja prođe manje od 3 s, sesija ima vrijeme ulaska, a rampa se otvara
samo nakon `GRANTED`.

## H10. Izlaz i ThingsBoard

1. Autić s P03 vozi na izlaz. Asset `Garage` dobije `durationMin` i `price`, sesija nestane iz `activeSessions`
   i rampa se otvara.
2. Na nadzornom dashboardu su odluke, sesije i alarmi, a na analitičkom ulazak i trajanje.
3. Gumbi: "Otvori ulaz" i "Ručno odobri ulaz" (RPC `approve`). Za drugi prekrij pločicu: alarm „Potrebna ručna
   intervencija“ → gumb → `GRANTED`.

Uspjeh: cijeli [demo scenarij](../../PREZENTACIJA/demo-scenarij.md) (koraci 1–13) prolazi bez zastoja.

## H11. Testovi otpornosti i proba demonstracije

Na maketi, iz [testnog plana](../testiranje/testni-plan.md):

| test | kako | očekivano |
|---|---|---|
| TC-I08 ThingsBoard ne radi | na laptopu `docker compose stop thingsboard`, autić dođe na ulaz, zatim `start` | nema automatskog ulaza; tipka otvara rampu, rampa se sama zatvori nakon 10 s; nakon `start` uređaji se sami ponovno spoje |
| TC-I09 restart ESP32 | tipka EN/RST na oba ESP32 | za manje od 30 s sve radi |
| TC-I10 restart Jetsona i laptopa | `sudo reboot` Jetsona; restart laptopa | ALPR i ThingsBoard se sami pokrenu, aktivne sesije ostaju (asset `Garage`) |
| TC-I14 nema Wi-Fi-ja | ugasi router na 1 min | tipka na rampi radi; nakon povratka stanja su točna |
| TC-S04 senzor ne radi | odspoji ECHO jednog senzora | mjesto `UNKNOWN`, ne broji se kao slobodno, alarm |
| TC-I04 puna garaža | autić na svako mjesto, sedmi na ulaz | `DENIED GARAGE_FULL` |

Zatim dvije generalne probe po [demo scenariju](../../PREZENTACIJA/demo-scenarij.md) i snimanje rezervnog videa do
KT7 (17.1.2027.).
