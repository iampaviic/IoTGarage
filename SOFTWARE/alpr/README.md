# ALPR – detekcija tablica, praćenje i predaja OCR-u

Automatsko prepoznavanje registarskih tablica na ulazu i izlazu modela garaže, na
Jetson Orin Nano. Ova mapa sadrži **detekciju** (kamera → YOLO detekcija tablica →
praćenje → najbolji isječak po vozilu), **OCR** (`ocr.py`), **slanje ThingsBoardu**
(`gate.py`, prema [komunikacijskom ugovoru 2.1](../../PROJEKT/sustav/komunikacijski-ugovor.md#poruke-alpr-a))
i **skup označenih testnih isječaka**.

```
jedna kamera (ulaz lijevo, izlaz desno)
              │
              ▼
   podjela kadra na regije   "entry" i "exit" (REGIONS u main.py)
              │
              ▼
   YOLO detekcija tablica    obje regije zajedno, u jednom batchu
              │
              ▼
   praćenje (po regiji)      jedan najbolji isječak po vozilu
              │
              ▼
   OCRWorker.on_plate()      stavlja vozilo u red čekanja i odmah se vraća
              │
              ▼
   ocr.read_plate(crop)      u zasebnoj radnoj dretvi; OCR je u ocr.py
              │
              ▼
   gate.py                   ThingsBoard (MQTT, TLS): očitanje, present, left, zdravlje
```

## Datoteke

| Datoteka | Što je |
|---|---|
| `main.py` | Cijeli pipeline: konfiguracija, kamere, detektor, praćenje, predaja OCR-u, MJPEG stream, glavna petlja |
| `ocr.py` | OCR: fast-plate-ocr s pravilima hrvatskih tablica, `load()` i `read_plate(crop)`, plus testni način s mjerenjem točnosti |
| `gate.py` | Slanje ThingsBoardu preko MQTT-a (gateway API, TLS), vidi Slanje ThingsBoardu |
| `tb.env.example` | Predložak za `tb.env` (adresa i token ThingsBoarda); `tb.env` i `certs/` **nisu u gitu** |
| `tests/` | `pytest` testovi bez kamere i GPU-a (pokreću se iz mape `SOFTWARE`) |
| `run.sh` | Pokreće Docker kontejner `alpr-dev` s kamerom/kamerama i pokreće `main.py` (ili zadanu naredbu) |
| `Dockerfile`, `requirements.txt` | Image `alpr-dev` (temeljen na `ultralytics/ultralytics:latest-jetson-jetpack6`) |
| `models/plate.pt` | YOLO detektor tablica – **nije u gitu**, vidi Postavljanje |
| `models/plate.engine` | TensorRT verzija detektora (brža) – **nije u gitu**, gradi se na Jetsonu, vidi Postavljanje |
| `compare_models.py` | Usporedba `plate.pt` i `plate.engine`: iste detekcije? koliko brže? |
| `testdata/plates_a4.pdf` | 8 izmišljenih hrvatskih tablica, svaka u prednjoj i stražnjoj verziji (60 × 12,7 mm, za autiće u modelu) |
| `testdata/crops/` | 107 označenih testnih isječaka tih tablica, za razvoj i evaluaciju OCR-a |
| `crops/` | Neoznačeni isječci (`SAVE_CROPS=1`) – **nije u gitu** |

## Postavljanje (jednom)

1. **Izgradi image** (iz ove mape):
   ```bash
   sudo docker build -t alpr-dev .
   ```
2. **Preuzmi model:** preuzmi detektor tablica s Hugging Facea
   (`Babblu2821/alpr-plate-detector`) i spremi ga kao `models/plate.pt`.
3. **Izgradi TensorRT engine** (brža verzija modela, FP16). U shellu kontejnera
   (`sudo ./run.sh bash`):
   ```bash
   yolo export model=models/plate.pt format=engine half=True imgsz=640 batch=2 dynamic=True
   ```
   Traje nekoliko minuta i stvara `models/plate.engine`. `main.py` automatski koristi
   engine ako postoji, a inače `plate.pt` (pri pokretanju ispisuje `TensorRT` ili `PyTorch`).
   `batch=2 dynamic=True` je potrebno jer detektor u jednom pozivu dobiva obje regije
   kadra (ulaz i izlaz), a regije nisu iste veličine kao cijeli kadar.

   **Engine je vezan uz točan GPU i verziju TensorRT-a:** treba ga ponovno izgraditi
   nakon promjene Docker imagea ili JetPacka, ili na drugom Jetsonu. Ako se ne učita,
   obriši ga i ponovi export (ili privremeno pokreni s `PLATE_MODEL=models/plate.pt`).

   Usporedba s originalnim modelom (zaustavi `main.py` prije toga):
   ```bash
   sudo ./run.sh python3 compare_models.py
   ```
4. **Kamera:** jedna kamera gleda obje rampe, ulaznu na lijevoj i izlaznu na desnoj
   strani kadra. Adresira se stabilnom putanjom u `/dev/v4l/by-id/` (prema serijskom
   broju, pa nije bitno u kojem je USB portu). Popis:
   ```bash
   ls /dev/v4l/by-id/
   ```
   i postavi `ALPR_CAM` u `run.sh`. Unutar kontejnera vidi se kao `/dev/video-alpr`.

   **Podjela kadra:** `REGIONS` u `main.py` određuje koji dio kadra pripada kojoj rampi
   (kutovi pravokutnika kao udio širine i visine kadra, 0..1). Zadano je lijeva polovica
   = ulaz (`entry`), desna = izlaz (`exit`). Nakon postavljanja kamere pogledaj stream
   (regije su prikazane jedna pored druge, s imenom) i suzi svaku regiju na traku ispred
   njezine rampe: pločice izvan regije se ne čitaju, a YOLO traku vidi u većoj rezoluciji.
   Pločica koju presijeca granica regija neće se pročitati, pa između traka treba razmak
   ili pregrada. Kadar je 1920 × 1080 da pločice imaju više piksela; ako je FPS premalen,
   vrati `FRAME_WIDTH`/`FRAME_HEIGHT` na 1280 × 720.

   **Dvije kamere umjesto jedne:** postavi `EXIT_CAM` u `run.sh` i dodaj redak
   `--device "$EXIT_CAM":/dev/video-exit`, u `main.py` dodaj `"exit": "/dev/video-exit"`
   u `CAMERAS`, a u `REGIONS` svakoj rampi daj cijeli kadar njezine kamere (primjer je u
   komentaru iznad `REGIONS`).

## Pokretanje

```bash
sudo ./run.sh                              # pokreni pipeline
sudo ./run.sh bash                         # umjesto toga otvori shell u kontejneru
sudo ./run.sh python3 ocr.py testdata/crops/   # ili pokreni bilo koju naredbu u kontejneru
```

Zaustavljanje s **Ctrl+C** (ili `docker stop`); sve se uredno gasi. Kamera
mora biti spojena i kad se pokreće skripta koja je ne koristi, jer je `run.sh`
uvijek dodaje kontejneru.

Kontejner radi kao root, pa `run.sh` nakon zaustavljanja vraća datoteke koje je
stvorio (`crops/`, `testdata/`, `models/`) korisniku koji je pokrenuo `sudo`, kako bi
se mogle brisati i premještati bez `sudo`.

**Pregled uživo:** označeni stream poslužuje se na portu 8000. S laptopa spojenog
preko USB-C kabela:
```bash
ssh -L 8000:localhost:8000 <korisnik>@192.168.55.1
```
pa otvori <http://localhost:8000>. Regije (ulaz lijevo, izlaz desno) prikazane su jedna
pored druge, svaka sa svojim imenom.
Boje okvira: sivo = novo, žuto = praćenje, zeleno = poslano OCR-u, plavo = duplikat (nije poslano).

### Opcije (varijable okruženja)

Navedi ih **nakon** `sudo` kako bi stigle do kontejnera:
```bash
sudo SAVE_CROPS=1 PLATE_CONF=0.5 ./run.sh
```

| Varijabla | Zadano | Značenje |
|---|---|---|
| `SAVE_CROPS` | `0` | `1` = spremi najbolji isječak svakog vozila u `crops/` |
| `SAVE_ALL_CROPS` | `0` | `1` = spremi i sirove isječke svake detekcije (`raw_...`, ~1 u sekundi), za podešavanje |
| `PLATE_LABEL` | – | Stvarni tekst tablice ispred kamere (npr. `ZG1234AB`): spremaju se označeni isječci u `testdata/crops/`, vidi Spremljeni isječci |
| `PLATE_CONF` | `0.4` | Minimalna pouzdanost YOLO detekcije |
| `PLATE_MODEL` | `models/plate.engine` ako postoji, inače `models/plate.pt` | Putanja do YOLO modela |
| `PORT` | `8000` | Port streama |

Novu varijablu treba dodati i u `ENV_VARS` u `run.sh`, inače neće stići do kontejnera.

## Kako rade detekcija i praćenje

1. Kamera ima dretvu za snimanje koja čuva samo najnoviji frame. Svaki novi frame reže
   se na regije (`REGIONS`), a dalje se svaka regija obrađuje kao zasebna kamera.
2. Obje regije prolaze kroz YOLO zajedno, u jednom batchu. Svaki okvir tablice proširi
   se za 10 % i izreže iz regije pune rezolucije.
3. Svaka regija ima vlastiti tracker koji prati tablice kroz frameove (preklapanje
   okvira) i čuva **najbolji isječak** svakog vozila, ocijenjen prema pouzdanosti
   detektora, veličini tablice i oštrini (isječci koji dodiruju rub regije dobivaju
   nižu ocjenu).
4. Budući da se vozila zaustavljaju na rampi, vozilo se šalje OCR-u **jednom**: kad se
   isječak prestane poboljšavati (~0,5 s), najkasnije 1,5 s nakon pojave, ili kad
   nestane prije toga.
5. Ako je tablica na trenutak zaklonjena i ponovno se pojavi na istom mjestu unutar
   5 s, smatra se istim vozilom i ne šalje se ponovno.
6. Dok se poslano vozilo vidi, tracker svake 4 s (`PRESENT_EVERY`) emitira `present`.
   Kad tablica nestane na ~2,3 s (`MAX_AGE` + `LEAVE_GRACE`), emitira `left`.

Parametri praćenja (`IOU_MATCH`, `MIN_HITS`, `MAX_AGE`, `SETTLE_TIME`, `MAX_WAIT`,
`REEMIT_WINDOW`, ...) nalaze se na vrhu `main.py`, s komentarima. Zadani su u
sekundama, a ne u frameovima, jer FPS kamere ovisi o osvjetljenju.

## Slanje ThingsBoardu (`gate.py`)

Jetson se na ThingsBoard spaja kao **gateway** (u ugovoru `alpr-service`) i šalje za
jedan podređeni uređaj po rampi: regija `entry` kao `ALPR-Entrance`, `exit` kao
`ALPR-Exit` (`TB_DEVICES` u `gate.py`). Odluku o otvaranju donosi rule chain; ALPR
nema prag.

| poruka | primjer | kada |
|---|---|---|
| očitanje | `{"plate": "CK4323T", "conf": 0.97}` | jednom po vozilu, nakon OCR-a; `conf` = najmanja vjerojatnost znaka |
| nečitljivo | `{"plate": "", "conf": 0.0}` | jednom po vozilu kojem OCR nije pročitao tablicu |
| prisutno | `{"present": "CK4323T"}` | svake 4 s dok se vozilo vidi (`""` za nečitljivo) |
| otišlo | `{"left": "CK4323T"}` | jednom, ~2,3 s nakon što tablica nestane (`""` za nečitljivo) |
| zdravlje | `{"uptimeS": 3600, "version": "2.1.0", "cameraOk": true}` | svakih 30 s, vlastita telemetrija gatewaya |

- Tablice idu kao ASCII (`ČK4323T` → `CK4323T`); `ocr.py` dijakritike vraća samo za log.
- Ista tablica na istoj rampi ne šalje se ponovno 10 s (`COOLDOWN_S`), osim ako je između
  poslan `left`. Nečitljiva vozila tracker razlikuje sam, pa se šalju svaki put.
- Dok veza ne radi, ništa se ne sprema: staro očitanje ne smije kasnije otvoriti rampu.
  Za vozilo čije očitanje nije poslano ne šalju se ni `present` ni `left`.
- `cameraOk` je `false` ako neka kamera 5 s nije dala sliku (`CAMERA_TIMEOUT`).

**Postavke** u `tb.env` (predložak `tb.env.example`; `run.sh` ih čita i prosljeđuje):

| Varijabla | Zadano | Značenje |
|---|---|---|
| `TB_ENABLED` | `1` | `0` = poruke se samo zapisuju u log |
| `TB_HOST`, `TB_PORT` | `localhost`, `1883` | adresa ThingsBoarda; laboratorijski: port `8883` (TLS se tada uključuje sam) |
| `TB_TOKEN` | – | access token gateway uređaja |
| `TB_GATEWAY` | `1` | `0` = iste poruke na vlastiti uređaj tokena (`v1/devices/me/telemetry`), bez oznake rampe |
| `TB_CA_CERT`, `TB_CLIENT_CERT`, `TB_CLIENT_KEY` | – | samo za vlastiti CA ili X.509 prijavu |
| `COOLDOWN_S` | `10` | vidi gore |

**Na ThingsBoardu prije pokretanja:**
1. Uređaju čiji je token u `tb.env` (na laboratorijskom ThingsBoardu `Jetson-Nano`)
   uključi **Is gateway**. Bez toga ThingsBoard poruke gatewaya ignorira. `ALPR-Entrance`
   i `ALPR-Exit` nastaju sami pri prvom spajanju.
2. U rule chainovima za otvaranje i zatvaranje rampe filtri moraju prihvaćati
   `ALPR-Entrance` i `ALPR-Exit` i ne smiju otvoriti za prazan `plate`
   ([rule-chains/README.md](../thingsboard/rule-chains/README.md)).

Dok to nije napravljeno, pokreni s `TB_GATEWAY=0`. Tada poruke idu kao dosad na
`Jetson-Nano`, ali novi filter za otvaranje mora biti na ThingsBoardu: stari otvara i
za prazan `plate`.

Ručna proba bez kamere (u kontejneru: `sudo ./run.sh python3 gate.py ...`):
```bash
python3 gate.py entry ZG1234AB 0.97      # očitanje
python3 gate.py entry "" 0               # nečitljivo vozilo
python3 gate.py entry ZG1234AB present
python3 gate.py entry ZG1234AB left
```

## OCR sučelje (za OCR dio)

Sve vezano uz OCR ide u **`ocr.py`**. `main.py` poziva točno dvije funkcije:

```python
def load() -> None
    # Poziva se jednom pri pokretanju, u OCR radnoj dretvi. Ovdje učitaj model.

def read_plate(crop) -> tuple[str, float] | None
    # crop: BGR numpy slika (uint8, H x W x 3) jedne tablice, najbolji isječak jednog
    #       vozila, puna rezolucija s ~10 % margine oko tablice
    # vraća (tekst, pouzdanost 0..1), npr. ("ZG1234AB", 0.97), ili None ako se ne može pročitati
    # pouzdanost = najmanja vjerojatnost znaka (ne prosjek); ocr.py nema prag
```

Kako se poziva:
- Tracker emitira jedan `PlateDetection` po vozilu; `OCRWorker.on_plate()` ga stavlja
  u ograničeni red čekanja (8 vozila) i odmah se vraća, tako da OCR nikad ne usporava
  detekciju. Ako je red pun, vozilo se odbacuje i to se zapisuje u log.
- Zasebna radna dretva poziva `ocr.read_plate(det.crop)` i rezultat predaje funkciji
  `handle_result()` u `main.py`.
- Iznimke u `load()` / `read_plate()` hvataju se i zapisuju u log; pipeline nastavlja raditi,
  a vozilo se ThingsBoardu javlja kao nečitljivo.
- `read_plate` smije potrajati (ima svoju dretvu), ali ne smije zapeti zauvijek.

**Kamo rezultat ide dalje:** `handle_result(det, result, ocr_time)` u `main.py`
ispisuje rezultat, a `OCRWorker` ga šalje ThingsBoardu preko `gate.py`.

Osim isječka, `PlateDetection` sadrži `camera` (`"entry"`/`"exit"`), `confidence`,
`bbox`, `timestamp`, `track_id`, `first_seen`, `num_frames` i `score`, ako ih OCR ili
kasnija logika trebaju.

### Testiranje OCR-a na označenim isječcima

`ocr.py` ima testni način koji pokreće `read_plate` nad mapom isječaka i uspoređuje
rezultat s oznakom iz imena datoteke:
```bash
python3 ocr.py testdata/crops/
```
Za svaki isječak ispisuje ✓ ili ✗ (uz očekivani tekst kad je pogrešan), a na kraju
ukupnu točnost, npr. `labelled: 98/107 correct (92 %)`. Tekst se uspoređuje
normaliziran (velika slova, bez razmaka i crtica, `ČK` = `CK`). Neoznačeni isječci
(`entry_...`, `exit_...`, `raw_...`) se samo čitaju.

Radi u kontejneru na Jetsonu (`sudo ./run.sh python3 ocr.py testdata/crops/`) i na
bilo kojem laptopu s OpenCV-om (i onim što treba OCR-u).

Testni skup ima samo 8 različitih tablica, pa ne pokriva sva slova i znamenke. Visoka
točnost znači da OCR radi na ovom stilu tablica i ovoj kameri; za znakove koji se ne
pojavljuju na tim tablicama vrijedi isprintati i snimiti dodatne.

### Dodavanje OCR ovisnosti

Dodaj ih u `requirements.txt` i ponovno izgradi image (`sudo docker build -t alpr-dev .`).
Prije oslanjanja na neku biblioteku provjeri da se instalira na Jetson (ARM64, JetPack 6).
OCR dijeli GPU s YOLO detektorom.

## Spremljeni isječci

Uz `SAVE_CROPS=1` sprema se jedan isječak po vozilu u `crops/` (nije u gitu):
```
<kamera>_<GGGGMMDD-HHMMSS>_t<id traga>_<pouzdanost>.jpg     npr. entry_20261115-203012_t0003_0.91.jpg
```

Uz `PLATE_LABEL` isječci se spremaju u `testdata/crops/` (u gitu), s oznakom na
početku imena:
```
<oznaka>_<kamera>_<GGGGMMDD-HHMMSS>_t<id traga>_<pouzdanost>.jpg   npr. ZG1234AB_entry_20261116-153012_t0003_0.91.jpg
```
Snimanje novih testnih isječaka, jedno pokretanje po tablici (`SAVE_CROPS` se podrazumijeva):
```bash
sudo PLATE_LABEL=ZG1234AB ./run.sh
# nekoliko prolaza autićem, Ctrl+C, pregledaj nove isječke, sljedeća tablica
```
Svaki prolaz vozila daje jedan isječak. Nakon svake tablice vrijedi pregledati nove
isječke i obrisati one koji ne prikazuju tu tablicu, jer bi inače dobili pogrešnu oznaku.

Isječci su točno one slike koje `read_plate` dobiva: puna rezolucija, 10 % margine.
Testne tablice su izmišljene, pa isječci smiju biti u repozitoriju. Ako se sustav ikad
pokrene sa stvarnim vozilima, takvi isječci sadrže tuđe tablice i ne smiju se objavljivati.

## Stanje

- Gotovo: YOLO detekcija tablica s TensorRT engineom (cijeli pipeline ~35 FPS, izmjereno
  s jednom kamerom 1280 × 720 bez podjele), praćenje s najboljim isječkom po vozilu, OCR
  (fast-plate-ocr, 98 od 107 označenih isječaka točno), slanje ThingsBoardu prema ugovoru
  2.1 (gateway, regija → rampa, nečitljivo vozilo, `present`, `left`, zdravlje), testovi
  bez kamere u `tests/`.
- Napisano, ali nije isprobano na Jetsonu: jedna kamera podijeljena na regije ulaza i
  izlaza (1920 × 1080), slanje prema ugovoru 2.1 na laboratorijski ThingsBoard.
- Preostaje: probe u maketi s autićima (granice regija, parametri praćenja), mjerenje
  praga `conf` na više isječaka.

## Stari paket `plate_detector` (referenca)

Prije odluke za YOLO i fast-plate-ocr (izmjena odluke D-008) u ovoj je mapi napravljen detektor
pločica u OpenCV-u. Pipeline gore ga ne koristi, ali ostaje u repozitoriju jer ga koriste testovi
i simulacija varijante A (`SOFTWARE/edge`, `SOFTWARE/integracija`).

| Datoteka / mapa | Što je |
|---|---|
| `plate_detector/` | OpenCV detektor, varijante slike za OCR, USB kamera, generator sintetskih pločica i scena |
| `tools/` | pločice za ispis (`generate_plates.py`), snimanje i označavanje skupa, mjerenje detekcije |
| `tablice/` | `plates.txt` i `plates_A4.pdf` (isti PDF kao `testdata/plates_A4.pdf`) |
| `dataset/`, `rezultati/` | upute za vlastiti skup slika i mjerenja na sintetskim slikama |
| `tests/`, `pyproject.toml` | unit testovi (`pytest` iz mape `SOFTWARE`) i instalacija paketa |
