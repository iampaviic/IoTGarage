# Kada ALPR ne radi (ograničenja)

ALPR na Jetsonu: YOLO detektor pločica (`models/plate.pt` / TensorRT engine), praćenje po kameri, fast-plate-ocr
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

Zato je pouzdanost čitanja (`ocrConfidence`) najmanja vjerojatnost znaka, a ne prosjek, i početni prag je 0,95.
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

Vozilo pred rampom javlja ALPR (`presenceEvent` u ThingsBoard, vidi
[komunikacijski ugovor](../sustav/komunikacijski-ugovor.md#uređaji-i-telemetrija)): trag postaje pravi nakon
`MIN_HITS` = 3 detekcije u ROI-ju (`ARRIVED`), dok je vidljiv šalje `PRESENT` svake 4 s, a `LEFT` kad pločica 2 s
nije viđena. **Izmjeriti na stvarnim slikama makete.** ⬜ Javljanje dolaska/odlaska i ROI još nisu u kodu ALPR-a.

| situacija | što se događa | mjera |
|---|---|---|
| pločica prljava, zaklonjena ili je nema | dolazak se ne javi, ništa se ne pokreće | operater: tipka na rampi ili gumb na dashboardu |
| kamera vidi parkirane autiće, susjednu traku ili pločicu na stolu | lažni dolazak, pokreće se čitanje (i rampa se može otvoriti) | ROI po kameri, kadar samo na zaustavnu crtu |
| autić zastane ispod rampe, a kamera više ne vidi pločicu | rampa se spusti ~2 s nakon gubitka | gurati bez zastajanja; zaustavna crta i kadar (R-17) |
| kratki gubitak pločice (ruka, odsjaj) | ignorira se ako traje kraće od 2 s | vrijeme do `LEFT` u ALPR-u |
| kamera ne radi | nema dolazaka; `readPlate` vraća `CAMERA_ERROR` | provjeriti kabel; ručno otvaranje |
| ALPR ili Jetson ne radi | `alpr-service` nije aktivan, alarm u ThingsBoardu, nema dolazaka | ručno otvaranje (gumb ili tipka) |
