# Kada ALPR ne radi (ograničenja)

ALPR na Jetsonu: YOLO detektor pločica (`models/plate.pt` / TensorRT engine), praćenje po regiji kadra (ulaz, izlaz), fast-plate-ocr
(odluka D-008). Odluku o pristupu donosi ThingsBoard prema pragu `acceptThreshold` (D-014). Parametri u nastavku su
iz `SOFTWARE/alpr/main.py` (konstante i varijable okoline, npr. `PLATE_CONF`). **Dopuniti stvarnim primjerima**
nakon snimanja makete.

## Mjerenje OCR-a (16.12.2026.)

fast-plate-ocr na 107 označenih isječaka iz `SOFTWARE/alpr/testdata/crops` (8 izmišljenih hrvatskih pločica):

| | broj |
|---|---|
| točno pročitano | 98 / 107 (91,6 %) |
| krivo pročitano | 9: `VK308J` → `VK1308J` (6×), `KC601L` → `KC1601L`, `PU993DS` → `PU983BS`, `ST016CH` → `ST016OH` |
| prag 0,95 na **najmanjoj** vjerojatnosti znaka | prihvaćeno 87/98 točnih, **0/9 krivih** |
| prag 0,85 na **prosječnoj** vjerojatnosti znaka | prihvaćeno 98/98 točnih, ali i 8/9 krivih |

Zato je pouzdanost čitanja (`conf`) najmanja vjerojatnost znaka, a ne prosjek, i početni prag je 0,95. Sadašnji
`ocr.py` još vraća prosjek i odbacuje očitanja ispod 0,50, što propušta svih 9 krivih; treba ga promijeniti
([ugovor, stanje u kodu](../sustav/komunikacijski-ugovor.md#stanje-u-kodu-alpr-a)).
Grb između slova i brojki model ponekad pročita kao „1“; to je najčešća greška. Ispod praga odluka je
`MANUAL_REQUIRED`, nikad automatsko otvaranje.

## Detekcija i čitanje

| situacija | što se događa | zašto | mjera |
|---|---|---|---|
| jak bočni kut ili vrlo mala pločica | pločica nije pronađena ili je OCR nesiguran | detektor treniran na stvarnim vozilima; pločice uže od `MIN_W` = 40 px se ignoriraju | kamera u osi trake, bliže pločici; graničnik kotača |
| mrak / jako presvijetlo | niža pouzdanost detekcije i OCR-a | slab kontrast | difuzna LED rasvjeta iznad zone kamere |
| zamućenje (pokret, fokus) | lošiji isječak, niža pouzdanost OCR-a | praćenje bira najoštriji isječak (Laplacian), ali ako su svi mutni, OCR griješi | autić stoji na crti; provjera fokusa |
| odsjaj na sjajnoj pločici | znak se ne vidi ili se pročita krivo | prezasićeni pikseli | mat papir, svjetlo ne u osi kamere |
| grb pročitan kao „1“ | krivo čitanje s visokom prosječnom pouzdanošću | opći model nije učen na našem grbu | prag na najmanjoj vjerojatnosti znaka; provjera formata registracije |
| dvije pločice u kadru | dva traga, dva čitanja | praćenje je po pločici | područje interesa (ROI) po rampi, kadar samo na zaustavnu crtu |
| pločica djelomično izvan kadra / zaklonjena rukom rampe | nema detekcije | kutovi nisu vidljivi | geometrija kamere |
| GPU/engine ne odgovara | servis ne krene ili radi sporo | TensorRT engine vezan je uz GPU i verziju TensorRT-a | ponovno izgraditi engine na Jetsonu (`SOFTWARE/alpr/README.md`) |

## Dolazak vozila (kamera umjesto senzora na rampi)

Vozilo pred rampom javlja ALPR samim očitanjem (vidi
[komunikacijski ugovor](../sustav/komunikacijski-ugovor.md#poruke-alpr-a)): trag postaje pravi nakon `MIN_HITS` = 3
detekcije u regiji rampe, ALPR čeka najbolji isječak (najviše 1,5 s od pojave) i šalje očitanje. Dok je vozilo
vidljivo šalje `present` svake 4 s, a `left` kad pločica ~2,3 s nije viđena (`MAX_AGE` 1,3 s i `LEAVE_GRACE` 1 s).
**Izmjeriti na stvarnim slikama makete.** Očitanje, nečitljivo vozilo, `present`, `left` i regije su u kodu
(`main.py`, `gate.py`); ⬜ još nisu isprobani na maketi.

| situacija | što se događa | mjera |
|---|---|---|
| pločica nije pronađena (prljava, zaklonjena ili je nema) | dolazak se ne javi, ništa se ne pokreće | operater: tipka na rampi ili gumb na dashboardu |
| pločica pronađena, ali je OCR ne pročita | očitanje s praznim `plate` → `MANUAL_REQUIRED` | operater odobrava gumbom |
| kamera vidi parkirane autiće, susjednu traku ili pločicu na stolu | lažni dolazak, šalje se očitanje (i rampa se može otvoriti) | uska regija po rampi (`REGIONS`), kadar samo na zaustavnu crtu |
| pločica na granici regija ulaza i izlaza | ne čita se ni u jednoj regiji | razmak ili pregrada između traka |
| autić zastane ispod rampe, a kamera više ne vidi pločicu | rampa se spusti ~2,3 s nakon gubitka | gurati bez zastajanja; zaustavna crta i kadar (R-17) |
| kratki gubitak pločice (ruka, odsjaj) | ignorira se ako traje kraće od ~2,3 s | `MAX_AGE` i `LEAVE_GRACE` u ALPR-u |
| kamera ne radi | nema očitanja; `alpr-service` javlja `cameraOk: false` | provjeriti kabel; ručno otvaranje |
| ALPR ili Jetson ne radi | `alpr-service` nije aktivan, alarm u ThingsBoardu, nema dolazaka | ručno otvaranje (gumb ili tipka) |
