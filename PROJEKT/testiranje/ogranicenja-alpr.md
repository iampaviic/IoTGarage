# Kada detekcija pločice ne radi (ograničenja)

Početna verzija iz mjerenja na sintetskim scenama (`rezultati/detekcija_synthetic_hard.md`) i iz poznatih
svojstava metode. **Dopuniti stvarnim primjerima** iz `rezultati/debug/` nakon snimanja makete.

| situacija | što se događa | zašto | mjera |
|---|---|---|---|
| jak bočni kut (> 35–40°) | pločica nije pronađena ili je izrez kriv | omjer stranica izlazi iz raspona 2,3–7,5; znakovi preuski | kamera u osi trake, graničnik kotača |
| vrlo mala pločica (< 6 % širine slike) | ignorira se | donja granica u `DetectorConfig.min_plate_width_frac` | kamera bliže / veća pločica (kalkulator) |
| mrak / jako presvijetlo | slab kontrast, bjelina pločice ne prolazi ocjenu | ocjena traži svijetlu, nezasićenu pozadinu i tamne znakove | difuzna LED rasvjeta iznad zone kamere |
| zamućenje (pokret, fokus) | znakovi se stapaju, broj "znakova" pogrešan | ocjena broji povezane komponente | autić stoji na graničniku; provjera fokusa |
| odsjaj na sjajnoj pločici | bijela mrlja preko znakova | prezasićeni pikseli | mat papir, svjetlo ne u osi kamere |
| bijeli natpis/znak bez plave trake sličnih proporcija | moguća lažna detekcija (conf 0,55–0,75) | izgleda kao pločica bez EU trake | OCR + format registracije ga odbija |
| pločica bez plave EU trake (crno-bijeli ispis) | niža pouzdanost (najviše ~0,85) | plava traka je 15 % ocjene | ispis u boji |
| dvije pločice u kadru | uzima se ona s najboljom ocjenom | jedna detekcija po slici | ROI po rampi (`edge.yaml`) |
| pločica djelomično izvan kadra / zaklonjena rukom rampe | nema detekcije | kutovi nisu vidljivi | geometrija iz `kamera_kalkulator.py` |

Promašaji sintetskog "teškog" skupa (7/150) spremaju se kao slike u `rezultati/debug/` (zeleno = oznaka,
crveno = detekcija) nakon `python tools/evaluate_detection.py dataset/synthetic/hard` (u mapi `SOFTWARE/alpr`) – pregledaj ih i
usporedi sa stvarnim promašajima.

## Dolazak vozila (kamera umjesto senzora na rampi)

Isti detektor 4 puta u sekundi javlja vidi li pločicu (`alpr.presence` u `edge.yaml`). Mjereno na sintetskim
slikama prazne trake i trake s autićem (`edge/tests/test_presence.py`): prazna traka daje ocjenu najviše ~0,72, a
dobro vidljiva pločica barem ~0,9. Zato je prag 0,75 i traži se 3 slike zaredom za dolazak, a 6 slika bez pločice
za odlazak. **Ponoviti na stvarnim slikama makete.**

| situacija | što se događa | mjera |
|---|---|---|
| pločica prljava, zaklonjena ili je nema | dolazak se ne javi, ništa se ne pokreće | operater: tipka na rampi ili gumb na dashboardu |
| kamera vidi parkirane autiće, susjednu traku ili pločicu na stolu | lažni dolazak, pokreće se čitanje (i rampa se može otvoriti) | `roi` po kameri u `edge.yaml`, kadar samo na zaustavnu crtu |
| autić zastane ispod rampe, a kamera više ne vidi pločicu | rampa se spusti 2 s + ~1,5 s nakon gubitka | gurati bez zastajanja; zaustavna crta i kadar; `access.close_after_pass_s` (R-17) |
| kratki gubitak pločice (ruka, odsjaj) | ignorira se ako traje kraće od 6 slika (~1,5 s) | `presence.off_frames` |
| kamera ne radi | nema dolazaka; servis zadrži zadnje stanje i javlja grešku u zapisu | provjeriti kabel; ručno otvaranje |
| jedna kamera premještena na drugu rampu | rampa bez kamere ne javlja dolazak | `presence: false` za tu rampu, vozilo se pušta ručno |

