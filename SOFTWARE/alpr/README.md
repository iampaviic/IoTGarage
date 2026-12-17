# ALPR – detekcija tablica, praćenje i predaja OCR-u

Automatsko prepoznavanje registarskih tablica na ulazu i izlazu modela garaže, na
Jetson Orin Nano. Ova mapa sadrži **dio za detekciju** (kamera → YOLO detekcija
tablica → praćenje → najbolji isječak po vozilu), **sučelje prema OCR dijelu** i
**skup označenih testnih isječaka**. Sam OCR ide u `ocr.py`.

```
kamera ulaz  ─┐
kamera izlaz ─┤
              ▼
   YOLO detekcija tablica    sve kamere zajedno, u jednom batchu
              │
              ▼
   praćenje (po kameri)      jedan najbolji isječak po vozilu
              │
              ▼
   OCRWorker.on_plate()      stavlja vozilo u red čekanja i odmah se vraća
              │
              ▼
   ocr.read_plate(crop)      u zasebnoj radnoj dretvi; OCR je u ocr.py
              │
              ▼
   handle_result()           šalje tablicu dalje: rampa / backend (TODO)
```

## Datoteke

| Datoteka | Što je |
|---|---|
| `main.py` | Cijeli pipeline: konfiguracija, kamere, detektor, praćenje, predaja OCR-u, MJPEG stream, glavna petlja |
| `ocr.py` | OCR dio: `load()` i `read_plate(crop)`, plus testni način s mjerenjem točnosti. **`read_plate` je trenutno stub – ovdje ide OCR.** |
| `run.sh` | Pokreće Docker kontejner `alpr-dev` s kamerom/kamerama i pokreće `main.py` (ili zadanu naredbu) |
| `deploy/garage-alpr.service`, `deploy/install_autostart.sh` | Automatsko pokretanje pri uključenju Jetsona (systemd servis) i jednokratno postavljanje, vidi Automatsko pokretanje |
| `Dockerfile`, `requirements.txt` | Image `alpr-dev` (temeljen na `ultralytics/ultralytics:latest-jetson-jetpack6`) |
| `models/plate.pt` | YOLO detektor tablica – **nije u gitu**, vidi Postavljanje |
| `models/plate.engine` | TensorRT verzija detektora (brža) – **nije u gitu**, gradi se na Jetsonu, vidi Postavljanje |
| `compare_models.py` | Usporedba `plate.pt` i `plate.engine`: iste detekcije? koliko brže? |
| `testdata/plates_a4.pdf` | 8 izmišljenih hrvatskih tablica, svaka u prednjoj i stražnjoj verziji (60 × 12,7 mm, za autiće u modelu) |
| `testdata/crops/` | 106 označenih testnih isječaka tih tablica, za razvoj i evaluaciju OCR-a |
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
   `batch=2 dynamic=True` je potrebno jer detektor dobiva 1 ili 2 framea, ovisno o tome
   koje kamere imaju novi frame.

   **Engine je vezan uz točan GPU i verziju TensorRT-a:** treba ga ponovno izgraditi
   nakon promjene Docker imagea ili JetPacka, ili na drugom Jetsonu. Ako se ne učita,
   obriši ga i ponovi export (ili privremeno pokreni s `PLATE_MODEL=models/plate.pt`).

   Usporedba s originalnim modelom (zaustavi `main.py` prije toga):
   ```bash
   sudo ./run.sh python3 compare_models.py
   ```
4. **Kamere:** kamere se adresiraju stabilnom putanjom u `/dev/v4l/by-id/`
   (prema serijskom broju, pa nije bitno u kojem su USB portu). Popis:
   ```bash
   ls /dev/v4l/by-id/
   ```
   i postavi `ENTRY_CAM` (i `EXIT_CAM`) u `run.sh`. Unutar kontejnera vide se kao
   `/dev/video-entry` i `/dev/video-exit`.

   **Dodavanje izlazne kamere:** postavi `EXIT_CAM` u `run.sh` i odkomentiraj redak
   `"exit"` u `CAMERAS` u `main.py`.
5. **Automatsko pokretanje:** `sudo bash deploy/install_autostart.sh`, vidi
   Automatsko pokretanje.

## Pokretanje

```bash
sudo ./run.sh                              # pokreni pipeline
sudo ./run.sh bash                         # umjesto toga otvori shell u kontejneru
sudo ./run.sh python3 ocr.py testdata/crops/   # ili pokreni bilo koju naredbu u kontejneru
```

Zaustavljanje s **Ctrl+C** (ili `docker stop`); sve se uredno gasi. Ulazna kamera
mora biti spojena i kad se pokreće skripta koja je ne koristi, jer je `run.sh`
uvijek dodaje kontejneru; ako nije, `run.sh` ispiše spojene kamere i izađe.

Ako je uključeno automatsko pokretanje, ALPR već radi u pozadini i drži kameru. Prije
ručnog pokretanja zaustavi ga (`sudo systemctl stop garage-alpr`), a na kraju ponovno
pokreni (`sudo systemctl start garage-alpr`).

Kontejner radi kao root, pa `run.sh` nakon zaustavljanja vraća datoteke koje je
stvorio (`crops/`, `testdata/`, `models/`) korisniku koji je pokrenuo `sudo`, kako bi
se mogle brisati i premještati bez `sudo`.

**Pregled uživo:** označeni stream poslužuje se na portu 8000. S laptopa spojenog
preko USB-C kabela:
```bash
ssh -L 8000:localhost:8000 <korisnik>@192.168.55.1
```
pa otvori <http://localhost:8000>. S dvije kamere prikazi su jedan pored drugog.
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

## Automatsko pokretanje (plug and play)

Nakon jednokratnog postavljanja ALPR se pokreće sam pri svakom uključenju Jetsona, bez
tipkovnice, prijave i SSH-a. Pokreće ga systemd servis `garage-alpr`
(`deploy/garage-alpr.service`), koji poziva isti `run.sh`.

Postavljanje, jednom, nakon koraka 1–4 iz Postavljanja:
```bash
sudo bash deploy/install_autostart.sh
```
Skripta provjeri Docker (i uključi ga pri pokretanju), NVIDIA runtime, image `alpr-dev`
(izgradi ga ako ne postoji), model, kameru i GPU u kontejneru, `gate.py` i `tb.env` te
spaja li se Jetson sam na mrežu, a zatim instalira i pokrene servis. Smije se pokrenuti
ponovno, npr. nakon premještanja mape ili promjene kamere.

Što servis radi:
- pri uključenju čeka Docker i mrežu, pa pokrene `run.sh`
- ako kamera još nije spojena, `run.sh` izađe, a servis pokušava ponovno svakih 5 s
- ako se `main.py` sruši ili kamera 10 s ne šalje slike (`CAMERA_TIMEOUT`, npr. izvučen
  USB kabel), servis ga nakon 5 s ponovno pokrene
- ispis ide u journal

| Naredba | Što radi |
|---|---|
| `systemctl status garage-alpr` | radi li ALPR |
| `journalctl -u garage-alpr -f` | ispis uživo (`Running.`, `[camera:entry] first frame`, očitanja) |
| `sudo systemctl stop garage-alpr` | zaustavi do sljedećeg uključenja (npr. prije `./run.sh`) |
| `sudo systemctl start garage-alpr` | ponovno pokreni |
| `sudo systemctl disable --now garage-alpr` | isključi automatsko pokretanje |

Nakon promjene koda (`main.py`, `ocr.py`) dovoljno je `sudo systemctl restart garage-alpr`,
jer se mapa montira u kontejner. Nakon promjene `requirements.txt` ponovno izgradi image.
Opcije iz tablice gore servis ne dobiva od `sudo`; postavljaju se s
`sudo systemctl edit garage-alpr`, npr. `[Service]` i ispod `Environment=PLATE_CONF=0.5`.

Jetson se mora sam spojiti na mrežu makete: spremljena Wi-Fi mreža s automatskim
spajanjem (`nmcli connection modify <ime> connection.autoconnect yes`). Skripta upozori
ako takve nema. Ako se TensorRT engine ne učita (npr. nakon nadogradnje JetPacka),
`main.py` se ruši pri svakom pokretanju; tada ga obriši i ponovi export (Postavljanje,
korak 3).

Provjera (TC-A05): isključi i uključi napajanje Jetsona i ne diraj ništa. Kad se digne,
`journalctl -u garage-alpr` pokazuje `Running.` i `first frame`, a stream na portu 8000
radi. Zatim izvuci USB kameru na 15 s i vrati je: ALPR se sam ponovno pokrene.

## Kako rade detekcija i praćenje

1. Svaka kamera ima dretvu za snimanje koja čuva samo najnoviji frame.
2. Najnoviji frameovi svih kamera prolaze kroz YOLO zajedno, u jednom batchu. Svaki
   okvir tablice proširi se za 10 % i izreže iz framea pune rezolucije.
3. Svaka kamera ima vlastiti tracker koji prati tablice kroz frameove (preklapanje
   okvira) i čuva **najbolji isječak** svakog vozila, ocijenjen prema pouzdanosti
   detektora, veličini tablice i oštrini (isječci koji dodiruju rub slike dobivaju
   nižu ocjenu).
4. Budući da se vozila zaustavljaju na rampi, vozilo se šalje OCR-u **jednom**: kad se
   isječak prestane poboljšavati (~0,5 s), najkasnije 1,5 s nakon pojave, ili kad
   nestane prije toga.
5. Ako je tablica na trenutak zaklonjena i ponovno se pojavi na istom mjestu unutar
   5 s, smatra se istim vozilom i ne šalje se ponovno.

Parametri praćenja (`IOU_MATCH`, `MIN_HITS`, `MAX_AGE`, `SETTLE_TIME`, `MAX_WAIT`,
`REEMIT_WINDOW`, ...) nalaze se na vrhu `main.py`, s komentarima. Zadani su u
sekundama, a ne u frameovima, jer FPS kamere ovisi o osvjetljenju.

## OCR sučelje (za OCR dio)

Sve vezano uz OCR ide u **`ocr.py`**. `main.py` poziva točno dvije funkcije:

```python
def load() -> None
    # Poziva se jednom pri pokretanju, u OCR radnoj dretvi. Ovdje učitaj model.

def read_plate(crop) -> tuple[str, float] | None
    # crop: BGR numpy slika (uint8, H x W x 3) jedne tablice, najbolji isječak jednog
    #       vozila, puna rezolucija s ~10 % margine oko tablice
    # vraća (tekst, pouzdanost 0..1), npr. ("ZG1234AB", 0.97), ili None ako se ne može pročitati
```

Kako se poziva:
- Tracker emitira jedan `PlateDetection` po vozilu; `OCRWorker.on_plate()` ga stavlja
  u ograničeni red čekanja (8 vozila) i odmah se vraća, tako da OCR nikad ne usporava
  detekciju. Ako je red pun, vozilo se odbacuje i to se zapisuje u log.
- Zasebna radna dretva poziva `ocr.read_plate(det.crop)` i rezultat predaje funkciji
  `handle_result()` u `main.py`.
- Iznimke u `load()` / `read_plate()` hvataju se i zapisuju u log; pipeline nastavlja raditi.
- `read_plate` smije potrajati (ima svoju dretvu), ali ne smije zapeti zauvijek.

**Kamo rezultat ide dalje:** `handle_result(det, result, ocr_time)` u `main.py`
trenutno samo ispisuje rezultat. `TODO` ondje je mjesto gdje se
`(det.camera, tekst, det.timestamp)` prosljeđuje rampi / backendu.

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
ukupnu točnost, npr. `labelled: 98/106 correct (92 %)`. Tekst se uspoređuje
normaliziran (velika slova, bez razmaka i crtica), pomoću funkcije `normalize()`
koja se može koristiti i u `read_plate`. Neoznačeni isječci (`entry_...`, `exit_...`,
`raw_...`) se samo čitaju.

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

- Gotovo: automatsko pokretanje pri uključenju Jetsona (systemd), snimanje s više kamera, YOLO detekcija tablica s TensorRT engineom
  (cijeli pipeline ~35 FPS), praćenje po kameri s najboljim isječkom po vozilu, predaja
  OCR-u (red čekanja + radna dretva), stub `ocr.py` s testnim načinom, 106 označenih
  testnih isječaka.
- Preostaje: implementacija OCR-a u `ocr.py`, obrada rezultata u `handle_result()`,
  testovi u modelu garaže s autićima i izlaznom kamerom (možda podešavanje parametara
  praćenja prema tome kako se autići kreću).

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
