# Vodič za voditelja

Za Patrika: stanje projekta, kako sustav radi, pojmovi i postavljanje cijelog sustava kad je hardver spojen.
Poglavlja 1–4 pročitaj prvo, poglavlje 5 napravi jednom na svom laptopu, a 6–8 su za rad s hardverom.
Dokument se ne kopira na GitLab ([.gitlab-tjedni](../../.gitlab-tjedni/README.md)) jer opisuje i stanje GitHuba.

## Sadržaj

1. [Stanje u jednoj minuti](#1-stanje-u-jednoj-minuti)
2. [Kako sustav radi](#2-kako-sustav-radi)
3. [Rječnik](#3-rječnik)
4. [Tim, rokovi i odluke](#4-tim-rokovi-i-odluke)
5. [Priprema laptopa](#5-priprema-laptopa)
6. [Postavljanje cijelog sustava s hardverom](#6-postavljanje-cijelog-sustava-s-hardverom)
7. [Integracija hardvera](#7-integracija-hardvera)
8. [Kad nešto ne radi](#8-kad-nešto-ne-radi)

## 1. Stanje u jednoj minuti

Tim je odabrao varijantu B ([D-014](odluke.md#d-014-odluke-donosi-thingsboard-varijanta-b)): odluke, sesije i
naplatu radi rule chain u ThingsBoardu na laptopu, a Jetson radi samo ALPR. Kod je napisan za varijantu A, pa
veći dio integracije treba ponovno napraviti prema [ugovoru 2.1](../sustav/komunikacijski-ugovor.md).

| dio | stanje |
|---|---|
| plan projekta (gantogram, kontrolne točke) | ✅ [PROJEKT/plan-projekta](../plan-projekta) |
| arhitektura i komunikacijski ugovor | ✅ varijanta B opisana ([arhitektura](../sustav/arhitektura.md), ugovor 2.1 prema timskom ALPR kodu, dio za ESP32 je **[PRIJEDLOG]**); varijanta A napisana u kodu |
| ThingsBoard: rule chain (odluke, sesije, naplata, ručno odobravanje) | ⬜ treba napraviti |
| ThingsBoard: uređaji, 2 dashboarda, 7 alarma | ✅ za varijantu A; ⬜ gateway uređaji, asset `Garage`, dashboardi na asset |
| ALPR: YOLO + fast-plate-ocr | ✅ prva verzija s ulaznom kamerom, OCR točan na 98 od 107 isječaka, slanje ThingsBoardu prema ugovoru 2.1 (`gate.py`), jedna kamera s regijama ulaza i izlaza, testovi bez kamere; ⬜ isprobati na Jetsonu i maketi |
| firmware za oba ESP32 | ✅ preveden za varijantu A; ⬜ prebaciti na ThingsBoard (Gateway API, RPC); ⬜ isprobati na hardveru |
| varijanta A: edge servis, baza, bridge, simulacija | ✅ napisano i testirano; ostaje kao referenca i rezerva za demonstraciju |
| automatski testovi (Python i oba firmwarea, u CI-u) | ✅ prolaze (kod varijante A i firmware) |
| maketa | ⬜ nacrt 1:1, 3D dijelovi i 3D sklop postoje, fizička maketa ne |
| mobilna aplikacija (Leo) | ⬜ u izradi; čita asset `Garage` |
| završna dokumentacija | ✅ kostur i 2 poglavlja, ⬜ ostalo |

Najveći rizik je rok: rule chain, firmware i ALPR treba prebaciti na ThingsBoard do KT6 (11.1.2027., rizik R-21).

## 2. Kako sustav radi

Priča jednog autića:

1. Autić dođe do ulazne rampe i stane na graničnik. Kamera ga vidi u lijevom dijelu kadra (regija ulaza).
2. ALPR na Jetsonu (uz maketu) stalno gleda kameru. Kad pločicu vidi na 3 slike, uzme najbolji isječak, pročita
   znakove (OCR) i pošalje ThingsBoardu registraciju s pouzdanošću kao uređaj `ALPR-Entrance`. Na rampi nema senzora.
3. Rule chain u ThingsBoardu provjeri format registracije i pouzdanost.
4. Ako je pouzdanost iznad praga, ima slobodnih mjesta i vozilo već nije unutra, rule chain zapiše odluku
   `GRANTED`, otvori parkirnu sesiju na assetu `Garage` i rampi pošalje RPC `open`.
5. ESP32 rampi okrene servo. Dok kamera vidi autić, ALPR svake 4 s javlja `present` i rule chain drži rampu gore.
   Kad autić prođe i kamera ga ~2 s ne vidi, ALPR javi `left` i rule chain pošalje `close`.
6. Autić parkira na P03. Ultrazvučni senzor iznad mjesta to vidi, ESP32 senzora javi ThingsBoardu "P03 zauzeto", a
   ledica tog mjesta na LED traci postane crvena.
7. Izlaz ide isto: desni dio kadra (`ALPR-Exit`), rule chain pronađe sesiju, izračuna trajanje i cijenu i otvori rampu.
8. Dashboard u ThingsBoardu prikazuje sve u stvarnom vremenu, s poviješću, alarmima i gumbima za ručno odobravanje.
   Mobilna aplikacija čita analitiku iz ThingsBoarda.

Glavno pravilo arhitekture (varijanta B) je da sve odluke donosi ThingsBoard. Bez ThingsBoarda, laptopa ili Wi-Fi-ja
rampe se otvaraju samo tipkom, a firmware ih sam zatvara nakon 10 s. Detalji su u
[arhitektura.md](../sustav/arhitektura.md).

```
 MAKETA                         EDGE RAČUNALO (Jetson Orin Nano)          LAPTOP
 ESP32 senzora (6 mjesta) ─────────────── MQTT (token) ─────────────────► ThingsBoard (Docker)
 ESP32 rampi (2 rampe)  ◄──────────────── MQTT, RPC ───────────────────►  rule chain: odluke,
 USB kamera ──────────────────► ALPR (YOLO + OCR) ───── MQTT ──────────►  sesije, naplata
                                                                          dashboardi, alarmi
                                                                                │
                                                                          mobilna aplikacija
```

U sustavu su tri vrste računala: dva ESP32 (mikrokontroleri na maketi), jedan Jetson Orin Nano (ALPR uz maketu) i
laptop (ThingsBoard s rule chainom, dashboard na demonstraciji). Svi su spojeni na isti Wi-Fi router.

## 3. Rječnik

| pojam | značenje |
|---|---|
| MQTT | jednostavan protokol za poruke: uređaj pošalje poruku na *temu*, a dobije je onaj tko je *pretplaćen* na tu temu |
| MQTT ThingsBoarda | ugrađeni MQTT laboratorijskog ThingsBoarda, port 8883 s TLS-om; uređaj šalje samo svoje podatke i prima samo svoje RPC naredbe |
| access token | "lozinka" uređaja u ThingsBoardu; ESP32 i ALPR ga šalju kao korisničko ime pri spajanju; ne komita se |
| gateway uređaj | uređaj koji šalje podatke za više uređaja: ESP32 senzora za 6 mjesta, ESP32 rampi za 2 rampe, ALPR za regije ulaza i izlaza |
| telemetrija, atribut | telemetrija = vrijednosti kroz vrijeme (stanje mjesta); atribut = trenutna postavka ili stanje (prag, aktivne sesije) |
| asset `Garage` | objekt u ThingsBoardu koji predstavlja garažu: postavke, aktivne sesije, odluke i analitika |
| rule chain | lanac pravila u ThingsBoardu (čvorovi i TBEL skripte) koji donosi odluke, vodi sesije i šalje naredbe |
| RPC | naredba iz ThingsBoarda prema uređaju (`open`, `close`) s odgovorom; tako rade i gumbi na dashboardu |
| komunikacijski ugovor | popis ključeva telemetrije i RPC metoda ([komunikacijski-ugovor.md](../sustav/komunikacijski-ugovor.md)) |
| ESP32 | mali mikrokontroler s Wi-Fi-jem; imamo dva, za senzore mjesta i za rampe |
| firmware | program na ESP32 (C++); prevodi se i učitava s PlatformIO u VS Codeu |
| edge računalo | računalo uz maketu (NVIDIA Jetson Orin Nano); u varijanti B radi samo kamere i ALPR |
| ALPR | automatsko prepoznavanje registracija: *detekcija* (gdje je pločica, YOLO) i *OCR* (što na njoj piše, fast-plate-ocr) |
| pouzdanost (*confidence*) | broj 0–1; kod nas najmanja vjerojatnost među znakovima; prag za odluku je u [ugovoru](../sustav/komunikacijski-ugovor.md#pravila-odlučivanja) |
| odluka | `GRANTED`, `DENIED` (s razlogom) ili `MANUAL_REQUIRED` (čeka operatera) |
| parkirna sesija | zapis jednog boravka: ulaz, izlaz, trajanje, cijena |
| ThingsBoard | IoT platforma s dashboardima, alarmima, poviješću i rule chainom (*digitalni blizanac* garaže) |
| varijanta A | ranija arhitektura u kojoj odlučuje edge računalo (Mosquitto, edge servis, SQLite, bridge); kod ostaje kao rezerva |
| simulator | program koji se ponaša kao hardver, pa nitko ne čeka tuđi hardver (postojeći simulatori rade s varijantom A) |
| Docker, docker compose | pokreće programe u kontejnerima, istim naredbama na svakom računalu |
| venv | izolirano Python okruženje projekta (mapa `.venv`) |
| CI | GitHub nakon svakog pusha sam pokrene sve testove i prevede firmware |
| grana, PR | grana je odvojena linija rada; *pull request* je prijedlog spajanja grane u `main` |
| KT | kontrolna točka iz plana projekta |

## 4. Tim, rokovi i odluke

Tko radi što piše u tablici [Tim](../../README.md#tim), a zadaci po osobi i kontrolne točke u
[plan-rada.md](plan-rada.md). Sljedeće kontrolne točke su KT5 (23.12.2026.: podsustavi rade na hardveru) i KT6
(11.1.2027.: integracija s hardverom završena). Do KT6 treba i prijeći na varijantu B (rizici R-16 i R-21). Ako netko ispadne, mijenjaju se Toma i Lovro, Luka i Lukas, Sven i Lukas te Anja i
Leo (rizik R-11).

### Odluke koje čekaju tebe i tim

| odluka | prijedlog | gdje |
|---|---|---|
| kamera | odlučeno: jedna kamera za obje rampe, kadar podijeljen na ulaz i izlaz (D-016); položaj ovisi o novom tlocrtu | [odluke.md](odluke.md#d-016-jedna-kamera-za-obje-rampe), [nacrt-makete.md](../maketa/nacrt-makete.md#3-kamera) |
| komunikacijski ugovor 2.1 | ALPR dio prema timskom kodu (D-015); potvrditi dio za ESP32 s Anjom, Lukom i Tomom prije izmjene firmwarea; ThingsBoard je laboratorijski (D-017) | [komunikacijski-ugovor.md](../sustav/komunikacijski-ugovor.md) |
| podjela posla za varijantu B | prijedlog u planu rada | [plan-rada.md](plan-rada.md#prelazak-na-varijantu-b-d-014-od-16122026-do-kt6) |
| tko smije ući | `policy: open` (svaka valjana pločica) ili `allowlist` (samo s popisa) | atribut `policy` asseta `Garage` |
| naplata | prijedlog D-009 | [model-podataka.md](../sustav/model-podataka.md#pravilo-naplate) |
| mjerilo autića | 1:24 (baza 688 × 821 mm) | [nacrt-makete.md](../maketa/nacrt-makete.md) |
| vlastiti Wi-Fi router za maketu | da, jer fakultetski Wi-Fi često blokira ESP32 (R-07, najveći rizik) | [rizici.md](rizici.md) |

Odluku upiši u [odluke.md](odluke.md) (kontekst → odluka → posljedice) i makni oznaku [PRIJEDLOG].

### Jednom, na početku

- [x] spojiti `claude/gitlab-struktura` u `main`
- [ ] zaštititi `main`: GitHub → *Settings* → *Branches* → *Add rule*, obavezan pull request i zeleni CI
- [ ] ploča zadataka u GitHub *Projects*, jedna kartica po zadatku iz [plan-rada.md](plan-rada.md)
- [ ] termin tjednog sastanka
- [ ] klon službenog GitLab repozitorija za tjedne commitove ([.gitlab-tjedni](../../.gitlab-tjedni/README.md))

### Svaki tjedan

1. Sastanak po [predlošku](sastanci/predlozak.md): status po osobi, demo zadnjeg koraka integracije, odluke,
   rizici, zadaci za idući tjedan. Zapisnik ide u `sastanci/`.
2. Jedan korak iz [plana integracije](plan-integracije.md) s pravim hardverom. Rezultat upisuje Lovro u
   [testni zapisnik](../testiranje/testni-zapisnik.md).
3. Pregled PR-ova: svaki PR pregledava barem jedna osoba, a CI mora biti zelen.
4. Tjedni commit na GitLab prema [.gitlab-tjedni](../../.gitlab-tjedni/README.md#svaki-tjedan), iz grane `main`.
   Alat ne dopušta povratak na raniji tjedan, pa ako tjedni 1 i 2 još nisu predani, pokreni ih redom.

## 5. Priprema laptopa

Prije hardvera na svom laptopu pokreni ThingsBoard i simulaciju varijante A, da znaš kako dashboardi trebaju
izgledati. Simulacija još ne pokazuje rule chain varijante B. Koraci su u [INSTALL.md](../../SOFTWARE/INSTALL.md), poglavlja 1–4. Za GitHub još vrijedi:

- Repozitorij je privatan, pa git traži prijavu: korisničko ime s GitHuba i *personal access token* umjesto lozinke
  (GitHub → *Settings* → *Developer settings* → *Personal access tokens*).

Uspjeh: `pytest` završi s `passed` bez grešaka, `simulacija.py --broker` na kraju ispiše cijenu i
`poruke koje krše ugovor: 0`, a na dashboardu "Garaža – nadzor" mjesta mijenjaju boju dok simulacija radi.

## 6. Postavljanje cijelog sustava s hardverom

Ovo je postupak za varijantu B kad je hardver spojen i ožičen. Kako se do toga dolazi dio po dio, piše u
[planu integracije](plan-integracije.md). Dijelovi označeni s ⬜ čekaju da firmware, ALPR i rule chain budu
prebačeni na ThingsBoard ([ugovor 2.1](../sustav/komunikacijski-ugovor.md)); do tada vrijede upute varijante A iz
ranije verzije ovog vodiča (git povijest datoteke).

### 6.1 Mreža i adrese

Sve ide na vlastiti Wi-Fi router makete. ESP32 radi samo na 2,4 GHz, pa na routeru uključi 2,4 GHz mrežu i ne
koristi mrežu s prijavom preko web stranice.

U postavkama routera (DHCP → *address reservation*) laptopu i Jetsonu daj stalnu adresu:

| uređaj | adresa | gdje se upisuje |
|---|---|---|
| laptop (ThingsBoard, rule chain) | `192.168.1.20` | `MQTT_HOST` u `secrets.h` oba ESP32 i adresa ThingsBoarda u konfiguraciji ALPR-a |
| Jetson Orin Nano (ALPR) | `192.168.1.10` | samo za `ssh` |
| ESP32 senzora, ESP32 rampi | bilo koja (DHCP) | |

Ako router dijeli druge adrese (npr. `192.168.0.x`), koristi njih, ali iste u svim datotekama.

### 6.2 Laptop: ThingsBoard i rule chain

Laptop je sada središte sustava: bez njega nema automatskog ulaza ni izlaza.

1. ThingsBoard pokreni kao u
   [INSTALL.md §4](../../SOFTWARE/INSTALL.md#4-thingsboard-laptop-ili-server-s--4-gb-ram); da tlocrt odgovara
   maketi: `python provision/provision.py --positions ../maketa/nacrt/spots.json`.
2. ⬜ `provision.py` za varijantu B napravi gateway uređaje `esp32-spots`, `esp32-gates` i `alpr-service`, atribute
   asseta `Garage` i uveze rule chain iz `SOFTWARE/thingsboard`.
3. Tokene tri gateway uređaja kopiraj iz ThingsBoarda (*Entities → Devices →* uređaj *→ Copy access token*) i čuvaj
   ih izvan repozitorija.
4. Vatrozid: dopusti portove 1884 (MQTT) i 8080 (web) na privatnoj mreži. Laptop priključi na napajanje i isključi
   mu spavanje dok traje demonstracija.

Uspjeh: tri gateway uređaja su aktivna, a asset `Garage` ima atribute `policy`, `acceptThreshold` i `freeSpots`.

### 6.3 Jetson Orin Nano: ALPR

1. Sustav: JetPack 6 (Ubuntu 22.04) na microSD od barem 64 GB, prema NVIDIA uputama
   [Jetson Orin Nano Developer Kit – Getting Started](https://developer.nvidia.com/embedded/learn/get-started-jetson-orin-nano-devkit).
   Pri prvom pokretanju, s monitorom (DisplayPort) i tipkovnicom, postavi korisnika `garage` i ime računala
   `garaza-edge`. Jetson spoji kabelom na router makete. Napaja se svojim 19 V adapterom.
2. S laptopa se spoji: `ssh garage@garaza-edge.local` (ili `ssh garage@192.168.1.10`).
3. Docker:
   ```bash
   sudo apt update && sudo apt full-upgrade -y && sudo apt install -y git v4l-utils
   curl -fsSL https://get.docker.com | sh
   sudo usermod -aG docker $USER          # zatim se odjavi (exit) i ponovno spoji
   docker run --rm hello-world            # mora ispisati "Hello from Docker!"
   ```
4. Kod: `git clone https://github.com/iampaviic/iotgarage.git ~/IoTGarage`.
5. ⬜ ALPR (YOLO + fast-plate-ocr) pokreće se u Dockeru prema uputama u `SOFTWARE/alpr`; adresa, port i token
   `alpr-service` su u `tb.env` (laboratorijski ThingsBoard, port 8883 s TLS-om). Kontejner treba `restart: unless-stopped`, da se nakon restarta Jetsona pokrene sam,
   i OCR model ugrađen u image, jer Jetson na demonstraciji nema internet.

Jetson uvijek gasi sa `sudo shutdown -h now`, jer naglo isključivanje može oštetiti microSD.

### 6.4 ESP32 senzora

1. VS Code → *File* → *Open Folder* → `SOFTWARE/senzori/firmware`. PlatformIO sam prepozna projekt.
2. Kopiraj `include/secrets.example.h` u `include/secrets.h` i upiši `WIFI_SSID`, `WIFI_PASSWORD`,
   `MQTT_HOST` (adresa laptopa), `MQTT_PORT` 1884 i token gatewaya `esp32-spots` kao `MQTT_USER`. NTP nije potreban.
   `secrets.h` se nikad ne komita.
3. Spoji ESP32 USB kabelom koji prenosi podatke, ne samo kabelom za punjenje.
4. *Upload* (strelica → u donjoj traci PlatformIO-a) ili `pio run -t upload`. Ako zapne na `Connecting....___`,
   drži tipku BOOT na pločici dok upload ne krene.
5. *Serial Monitor* (ikona utikača) ili `pio device monitor` (115200). Naredba `status` mora javiti `WiFi=1 MQTT=1`.
6. ⬜ U ThingsBoardu uređaji `ParkingSpot-01` … `06` imaju svježu telemetriju `state`.

Pinovi, pragovi i indeksi ledica mjesta na LED traci (`SPOT_LED[]`) su u `include/config.h`. Pragovi se ondje
upišu nakon kalibracije (korak H3 plana integracije).

### 6.5 ESP32 rampi

Isto kao 6.4, u mapi `SOFTWARE/rampe/firmware`, s tokenom gatewaya `esp32-gates`. Serijske naredbe su `open e`,
`close e` i `status` (`x` umjesto `e` je izlazna rampa). Otvorena rampa se sama zatvori nakon 10 s.
⬜ RPC `open` s dashboarda otvara rampu, a odgovor stiže za manje od 3 s. Kutovi serva (`closedAngle`, `openAngle`)
su u `include/config.h`.

### 6.6 Kamere

1. Svaka rampa ima svoju kameru na mostu iznad trake, 200 mm iza crte rampe, s objektivom ~130 mm iznad poda.
   Gleda koso prema dolje na pločicu autića koji stoji na graničniku
   ([nacrt-makete.md](../maketa/nacrt-makete.md#3-kamera)). Kamera čita registraciju i javlja da je vozilo stiglo i
   da je prošlo, jer na rampama nema senzora.
2. Uključi obje kamere u USB Jetsona i provjeri: `ls -l /dev/v4l/by-id/` i `v4l2-ctl --list-devices`. ALPR koristi
   stalna imena iz `/dev/v4l/by-id/` (ne `/dev/video0`), pa zamjena USB utora ne zamijeni ulaznu i izlaznu kameru.
3. Samo jedna kamera: rampa bez kamere ne javlja dolazak; vozilo se pušta tipkom ili gumbom na dashboardu.
4. Svjetlo: LED traka s difuzorom iznad zone kamere i pločice na mat papiru, bez odsjaja.
5. ⬜ Provjera: autić na zaustavnoj crti → na uređaju `ALPR-Entrance` u ThingsBoardu očitanje (`plate`, `conf`);
   autić prođe → `left`. Ako kamera javlja vozilo bez autića, suzi regiju te rampe (`REGIONS` u ALPR-u).

### 6.7 Svaki put kad pališ sustav

1. Upali router, zatim laptop i u `SOFTWARE/thingsboard` pokreni `docker compose up -d`; otvori dashboard.
2. Upali Jetson (ALPR se pokrene sam za ~1 min).
3. Uključi maketu sklopkom 5 V.
4. Nakon ~30 s sva mjesta imaju boju, rampe su zatvorene, a broj slobodnih mjesta je točan.
5. Proba: autić na ulaz, rampa se otvara, parkiraj, mjesto postane crveno.

Gasi se obrnutim redom, Jetson sa `sudo shutdown -h now`. Upute za operatera dashboarda su u
[03-korisnicke-upute.md](../dokumentacija/03-korisnicke-upute.md), a za dan demonstracije u
[demo-scenarij.md](../../PREZENTACIJA/demo-scenarij.md).

## 7. Integracija hardvera

Koraci H0–H11, od napajanja bez elektronike do probe demonstracije, s naredbama, kriterijima uspjeha, odgovornima i
rokovima su u [plan-integracije.md](plan-integracije.md). Svaki tjedan s timom napravi bar jedan korak.

## 8. Kad nešto ne radi

| simptom | najčešći uzrok | što napraviti |
|---|---|---|
| upload na ESP32 ne uspijeva / nema porta | kabel samo za punjenje, nema drivera | drugi kabel; driver CP210x ili CH340 (piše na čipu do USB-a); drži BOOT tijekom `Connecting...` |
| ESP32 stalno `WiFi: connecting...` | 5 GHz mreža, kriva lozinka, mreža s web prijavom | 2,4 GHz mreža routera makete, provjeri `secrets.h` |
| `MQTT: failed, rc=-2` | kriva adresa laptopa, ThingsBoard ne radi, vatrozid | provjeri `MQTT_HOST` i port 1884; `docker compose ps` na laptopu; dopusti port 1884 |
| `MQTT: failed, rc=5` | kriv ili prazan token | token gateway uređaja kao `MQTT_USER` u `secrets.h` |
| uređaj u ThingsBoardu nije aktivan | gateway se nije spojio ili nije poslao `v1/gateway/connect` | serijski `status`; zapisi ALPR-a; token |
| ESP32 se resetira kad se servo pomakne | pad napona | servo s adaptera, zajednička masa, kondenzator 1000 µF uz servo |
| senzor uvijek `TIMEOUT` / `UNKNOWN` | ECHO nije spojen kroz djelitelj na pravi pin, senzor bez 5 V | provjeri pin u [shemi](../maketa/shema-spajanja.md), napon djelitelja, serijski `cal` |
| mjesto treperi | senzor vidi zid ili nije okomit, pragovi preblizu | montaža, ponovno `kalibracija.py` |
| autić stoji pred rampom, a ništa se ne događa | kamera ne vidi pločicu (kadar, fokus, svjetlo) ili ALPR nije spojen | na `ALPR-Entrance` nema očitanja; provjeri kadar i zapise ALPR-a; do popravka tipka na rampi ili gumb na dashboardu |
| rampa se otvara bez autića / čitanje se pokreće samo od sebe | kamera vidi parkirani autić, susjednu traku ili pločicu na stolu | suzi regiju te rampe (`REGIONS` u ALPR-u) |
| rampa se spusti dok je autić ispod nje | autić je zastao, a kamera ga više ne vidi | gurni autić bez zastajanja; ako se ponavlja, pomakni zaustavnu crtu ili kameru da gubi pločicu kasnije (R-17) |
| rampa se ne otvara iako je registracija pročitana | odluka nije `GRANTED` ili RPC `open` nije stigao | na assetu `Garage` pogledaj `decision` i `decisionReason` (`GARAGE_FULL`, `ALREADY_INSIDE`, `MANUAL_REQUIRED`); *debug* zapis rule chaina |
| uvijek `MANUAL_REQUIRED` | mutna slika, odsjaj, loše svjetlo, pločica nije ispisana na 100 %, prevelik `acceptThreshold` | fokus i udaljenost kamere, mat papir, difuzor, graničnik kotača; prag prema mjerenju |
| ništa automatski, a tipke rade | ThingsBoard, laptop ili Wi-Fi ne rade (R-19) | `docker compose ps` na laptopu, router; laptop ne smije spavati |
| gumbi na dashboardu ne rade ništa | rule chain ne presreće RPC ili uređaj nije aktivan | *debug* zapis rule chaina; aktivnost `esp32-gates` |
| `pytest` ili `simulacija.py` ne rade na laptopu | `.venv` nije aktiviran ili ne radiš iz mape `SOFTWARE` | `cd IoTGarage/SOFTWARE`, aktiviraj `.venv` |

Ako ništa od toga ne pomogne, pošalji istu poruku s laptopa (`mosquitto_pub` s tokenom uređaja, [ugovor 2.1](../sustav/komunikacijski-ugovor.md#alati))
umjesto hardvera. Ako tako radi, problem je u hardveru ili mreži. Ako ne radi ni tako, problem je u rule chainu ili
kodu i javi se vlasniku tog dijela.
