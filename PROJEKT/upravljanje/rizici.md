# Popis rizika

Vjerojatnost (V) i utjecaj (U): 1 = nizak, 3 = visok. Prioritet = V × U. Pregled na svakom tjednom sastanku.

| ID | rizik | V | U | P | mjera | vlasnik | status |
|---|---|---|---|---|---|---|---|
| R-01 | OCR nepouzdan na stvarnim fotografijama makete (odsjaj, mutno, kut) ili prihvati krivo očitanje (grb pročitan kao „1“) | 2 | 3 | 6 | kontrolirano osvjetljenje, mat papir, graničnik kotača, kalkulator kamere; YOLO + fast-plate-ocr, najbolji isječak po vozilu; pouzdanost = najmanja vjerojatnost znaka (na 107 isječaka uz prag 0,95: 0 od 9 krivih prihvaćeno), prag potvrditi na ≥ 300 isječaka iz obje regije kadra (cilj: 0 krivo prihvaćenih) | Sven, Lukas | otvoren |
| R-02 | Kamera ne može izoštriti na maloj udaljenosti | 2 | 3 | 6 | provjeriti minimalni fokus kamere u 1. tjednu; udaljenost ≥ 20 cm; po potrebi kamera s autofokusom | Patrik, Sven | otvoren |
| R-03 | Ruka rampe zaklanja pločicu | 2 | 2 | 4 | geometrija iz `kamera_kalkulator.py`; ruka na 50–58 mm | Patrik, Luka | otvoren |
| R-04 | HC-SR04 jeke u maloj maketi / nestabilna mjerenja | 2 | 2 | 4 | senzor iznad mjesta, kalibracija (`kalibracija.py`), filtar; rezerva: IR ili ToF senzor | Toma | otvoren |
| R-05 | 5 V ECHO uništi ESP32 ulaz | 2 | 3 | 6 | djelitelj 1k/2k na svakom ECHO; provjera multimetrom prije spajanja | Lovro, Toma | otvoren |
| R-06 | Servo resetira ESP32 (pad napona) | 2 | 2 | 4 | servo iz zasebnog 5 V napajanja, zajednička masa, 470–1000 µF kondenzator | Lovro, Luka | otvoren |
| R-07 | Wi-Fi na fakultetu (portal, izolacija klijenata) blokira ESP32, Jetson ili laptop | 3 | 3 | 9 | vlastiti router / hotspot za maketu, fiksne adrese laptopa i Jetsona; bez Wi-Fi-ja nema automatskih odluka (R-19) | Patrik | otvoren |
| R-10 | Integracija ostavljena za kraj | 2 | 3 | 6 | simulatori od 1. dana, tjedni integracijski korak, e2e test u CI-u | Patrik | u tijeku |
| R-11 | Član tima nedostupan / kasni | 2 | 2 | 4 | svaki podsustav ima simulator i README; parovi za zamjenu: Toma↔Lovro, Luka↔Lukas, Sven↔Lukas, Anja↔Leo | Patrik | otvoren |
| R-12 | Kvar na dan demonstracije | 2 | 3 | 6 | rezervni video, rezervni ESP32 i kabeli, kontrolna lista; plan B: kod varijante A sa `simulacija.py` (radi bez ThingsBoarda) | Patrik | otvoren |
| R-13 | Stvarne registracije u repozitoriju / izvještaju | 1 | 3 | 3 | samo generirane pločice, `.gitignore` za `dataset/real`, pregled PR-ova | Sven, Lovro | otvoren |
| R-15 | Mobilna aplikacija odvlači vrijeme od glavnog sustava ili ne bude gotova | 2 | 1 | 2 | aplikacija samo čita ThingsBoard (REST API), garaža ne ovisi o njoj; MVP do KT6, nakon KT7 samo popravci; analitički dashboard kao rezerva | Leo | otvoren |
| R-16 | Blagdani, kolokviji i ispiti (prosinac – siječanj) smanjuju vrijeme za rad | 3 | 2 | 6 | integracija s hardverom radi se prije blagdana i zaključuje do KT6 (11.1.); blagdanska stanka je rezerva; u siječnju samo testiranje i dokumentacija; termini nedostupnosti u planu projekta | Patrik | otvoren |
| R-17 | Rampa nema sigurnosni senzor i spusti se na autić koji stoji ispod nje, a kamera ga više ne vidi | 2 | 2 | 4 | dok kamera vidi pušteno vozilo, ALPR svake 4 s javlja `present` i rule chain drži rampu gore; ALPR javlja `left` tek ~2,3 s nakon što izgubi pločicu; autić se gura kroz rampu bez zastajanja; zaustavna crta i kadar tako da kamera gubi pločicu tek kad autić prođe; SG90 je preslab da ošteti autić; u izvještaju navesti da stvarna garaža treba induktivnu petlju ili fotoćeliju (D-012) | Luka, Patrik | otvoren |
| R-18 | Kamera ne primijeti vozilo (prljava ili zaklonjena pločica, svjetlo) ili javi lažno vozilo (parkirani autić, susjedna traka) | 2 | 2 | 4 | potvrda tracka na 3 slike, područje `roi` po kameri u konfiguraciji ALPR-a, osvjetljenje kao za OCR; test 10 dolazaka po rampi; ručno: tipka na rampi i gumb na dashboardu | Lukas, Sven | otvoren |
| R-19 | ThingsBoard, laptop ili Wi-Fi ne rade, pa nema automatskog ulaza ni izlaza (D-014) | 2 | 3 | 6 | vlastiti router, laptop na napajanju, ThingsBoard s `restart: unless-stopped`; tipke na rampama i automatsko zatvaranje nakon 10 s; provjera sustava prije demonstracije | Anja, Patrik | otvoren |
| R-20 | Rule chain nema automatskih testova; greška u TBEL skripti otkrije se tek na maketi | 3 | 2 | 6 | rule chain se izvozi kao JSON u repozitorij; skripta preko MQTT-a (tokeni uređaja) i REST API-ja pušta slučajeve iz testova `decisions.py` i `pricing.py`; *debug* način čvorova | Anja, Luka | otvoren |
| R-21 | Prelazak na varijantu B (firmware, ALPR, rule chain, dashboardi) ne stigne do KT6 (11.1.) | 3 | 3 | 9 | rule chain se razvija odmah s emuliranim uređajima (`mosquitto_pub` s tokenima), firmware i ALPR paralelno; varijanta A (radi i testirana je) ostaje rezerva za demonstraciju | Patrik | otvoren |
| R-22 | Istovremeni ulaz i izlaz mijenjaju isti atribut `activeSessions` pa se jedna izmjena izgubi | 1 | 2 | 2 | sve odluke idu kroz asset `Garage` (*change originator*) i red sa slijednom obradom po izvoru (*sequential by originator*); test istovremenog ulaza i izlaza | Anja | otvoren |

Riješeni: R-08 ThingsBoard pretežak za edge računalo (ThingsBoard je na laptopu, D-014), R-09 star Python 3.6 na
Jetson Nanu (edge je Jetson Orin Nano s Pythonom 3.10, D-004) i R-14 nema NTP-a bez interneta (ThingsBoard bilježi
vrijeme primitka, D-014).
