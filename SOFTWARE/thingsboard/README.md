# ThingsBoard: odluke, digitalni blizanac i dashboardi

Zaduženi: Anja (vlasnica: instalacija, provisioning, rule chain, nadzorni dashboard, alarmi i obavijesti) i Leo
Hreljanović (analitički dashboard i pristup podacima za [mobilnu aplikaciju](../mobilna-aplikacija), koja podatke
čita preko ThingsBoard REST API-ja). Na rule chainu pomažu **[PRIJEDLOG]** Luka (pravila odluke), Lovro (sesije i
naplata) i Lukas (poruke ALPR-a).

Odabrana je varijanta B ([D-014](../../PROJEKT/upravljanje/odluke.md#d-014-odluke-donosi-thingsboard-varijanta-b)):
ThingsBoard donosi sve odluke o ulasku i izlasku, vodi parkirne sesije i naplatu te šalje RPC rampama. Oba ESP32 i
ALPR spajaju se izravno na njegov MQTT kao gateway uređaji. ThingsBoard je laboratorijski (MQTT preko TLS-a, port 8883,
[D-017](../../PROJEKT/upravljanje/odluke.md#d-017-laboratorijski-thingsboard)); lokalni iz `docker-compose.yml` (port 1884) je za razvoj. Bez ThingsBoarda rampe rade samo tipkom. Ključevi i
RPC metode: [komunikacijski ugovor 2.1](../../PROJEKT/sustav/komunikacijski-ugovor.md);
tokovi: [arhitektura](../../PROJEKT/sustav/arhitektura.md).

## Što je već napravljeno (isprobano na ThingsBoard CE 4.2.1)

| | sadržaj |
|---|---|
| [docker-compose.yml](docker-compose.yml) | ThingsBoard CE i PostgreSQL u jednom kontejneru, podaci u imenovanim volumenima (preživljavaju restart) |
| [provision/provision.py](provision/provision.py) | jednom naredbom napravi sve: profile uređaja s pravilima alarma, uređaje, asset "Garage" s relacijama, atribute, uvoz dashboarda; smije se pokretati više puta |
| [bridge/](bridge) | varijanta A: most Mosquitto → ThingsBoard s lokalnim međuspremnikom; u varijanti B se ne koristi |
| [dashboards/](dashboards) | 2 dashboarda (JSON) i generator `build_dashboards.py` |
| [tools/seed_history.py](tools/seed_history.py) | fiktivna povijest za razvoj analitike (`--clear` prije prave demonstracije!) |
| [entiteti-i-alarmi.md](../../PROJEKT/sustav/entiteti-i-alarmi.md) | popis uređaja, telemetrijskih ključeva i pravila alarma |
| [tests/](tests) | testovi mapiranja, međuspremnika i RPC-a |

`provision.py` i dashboardi napravljeni su za varijantu A, u kojoj podatke šalje bridge kao gateway `Garage-Edge`.
Za varijantu B treba ih doraditi (zadaci dolje); imena podređenih uređaja ostaju ista.

### Glavni dashboard "Garaža – nadzor"
![nadzor](../../PROJEKT/slike/dashboard-nadzor.jpg)

### Analitički dashboard "Garaža – analitika" (ovdje s fiktivnom poviješću)
![analitika](../../PROJEKT/slike/dashboard-analitika.jpg)

## Pokretanje

Instalacija i provisioning su u [INSTALL.md §4](../INSTALL.md#4-thingsboard-laptop-ili-server-s--4-gb-ram).
MQTT lokalnog ThingsBoarda je na portu 1884 (mapiranje u `docker-compose.yml`); na njega se spajaju ESP32 i ALPR s tokenima
gateway uređaja `esp32-spots`, `esp32-gates` i `alpr-service`. Za demonstraciju promijeni lozinku tenanta.

## Alarmi i obavijesti

Pravila alarma su u profilima uređaja koje stvara `provision.py` (popis je u
[entiteti-i-alarmi.md](../../PROJEKT/sustav/entiteti-i-alarmi.md)). Alarmi se propagiraju na asset Garage i vide se
u tablici na dashboardu.

ThingsBoard CE već ima uključeno pravilo *New alarm*, koje šalje obavijest u aplikaciji (zvonce). Za ostale kanale:

- e-mail: *Settings → Mail server* (npr. Gmail SMTP s app-lozinkom), zatim u *Notification center → Rules → New alarm*
  dodaj dostavnu metodu Email;
- webhook (Slack, Discord, vlastiti servis): u *Rule chains → Root* nakon "Device Profile Node" (izlaz *Alarm Created*)
  dodaj čvor REST API Call s URL-om webhooka.

## Zadaci

- ✅ ThingsBoard instanca (compose), uređaji i asseti (`provision.py`), dva dashboarda, 7 pravila alarma
- ✅ izvoz dashboarda u `dashboards/*.json`
- ⬜ `provision.py` za varijantu B: gateway uređaji `esp32-spots`, `esp32-gates`, `alpr-service` (oznaka *Is gateway*),
  atributi asseta `Garage` (`policy`, `allowlist`, `acceptThreshold`, `pricingProfile`, `activeSessions`), bez `Garage-Edge`
- ⬜ rule chain (TBEL): očitanje `plate`/`conf` s `ALPR-Entrance` ili `ALPR-Exit` → odluka (prag, format, slobodna
  mjesta, `ALREADY_INSIDE`, allow-lista) → sesija → RPC `open`; `present` → `open` (`HOLD_OPEN`); `left` → `close`;
  izlaz s trajanjem i cijenom;
  presretanje `approve`/`deny`; alarmi `ackTimeout`, `alprFailing`, `manualRequired`, `full`
- ✅ filter za otvaranje rampe na laboratorijskom ThingsBoardu: neprazan `plate`, format, prag `conf`
  ([rule-chains/README.md](rule-chains/README.md#filter-za-otvaranje-rampe))
- ⬜ sve izmjene `activeSessions` kroz asset `Garage` i red sa slijednom obradom (rizik R-22)
- ⬜ izvesti rule chain kao JSON u `rule-chains/` nakon svake promjene (prvi izvoz 17. 12. 2026) i dodati ga u
  `provision.py`
- ⬜ skripta koja kroz MQTT s tokenima pušta slučajeve iz testova `edge/tests/test_decisions.py` i
  `baza/tests/test_sessions.py` i provjerava odluke i cijene (rizik R-20)
- ⬜ dashboarde prebaciti s uređaja `Garage-Edge` na asset `Garage`; gumbi šalju RPC `approve`/`deny`/`open`/`close` rampama
- ⬜ pokrenuti ThingsBoard i `provision.py` na laptopu koji ide na demonstraciju
- ⬜ prilagoditi dashboarde (boje, raspored, mobilni prikaz) i izvesti promjene (*Export dashboard*) u `dashboards/*.json`
- ⬜ obavijest e-mailom ili webhookom (opcionalno)
- ⬜ provjera: promjena mjesta vidljiva za manje od 3 s, a nakon `docker compose restart` ništa ne nestaje (TC-T06)
- ⬜ prije demonstracije `python tools/seed_history.py --clear`
