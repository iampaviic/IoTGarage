# 3. Korisničke upute

Za **operatera** garaže (osoba koja prati dashboard) i za **tehničara** koji sustav pokreće.
Odluke donosi ThingsBoard (rule chain) na laptopu u lokalnoj mreži makete ([D-014](../upravljanje/odluke.md#d-014-odluke-donosi-thingsboard-varijanta-b)).

## 3.1 Pokretanje sustava

1. Na laptopu pokreni ThingsBoard (`docker compose up -d` u `SOFTWARE/thingsboard`) i pričekaj ~1 min da se podigne.
   Otvori `http://localhost:8080` → *Dashboards* → **Garaža – nadzor**.
2. Uključi maketu sklopkom (5 V adapter): na LED traci zasvijetli ledica svakog mjesta, rampe se zatvore,
   ESP32 se spoje na ThingsBoard (laptop, port 1884).
3. Uključi edge računalo (Jetson Orin Nano) s kamerom. ALPR se pokreće sam (systemd servis `garage-alpr`,
   postavlja se jednom: [Automatsko pokretanje](../../SOFTWARE/alpr/README.md#automatsko-pokretanje-plug-and-play))
   i spaja na ThingsBoard kao uređaj `alpr-service`. Ako kamera nije spojena, ALPR čeka i krene čim je spojiš.
4. Nakon ~30 s: na dashboardu su `esp32-spots`, `esp32-gates` i `alpr-service` aktivni, sva mjesta imaju boju
   (zeleno/crveno), rampe "zatvorena", broj slobodnih mjesta je točan.

## 3.2 Dashboard "Garaža – nadzor"

| dio | značenje |
|---|---|
| tlocrt | zeleno = slobodno, crveno = zauzeto, **sivo = nepoznato** (senzor ne radi – ne broji se kao slobodno) |
| ULAZ / IZLAZ | stanje rampe, vidi li kamera vozilo pred rampom ("vozilo"), zadnja očitana registracija i pouzdanost |
| plavi kvadrat | broj slobodnih mjesta |
| Odluke pristupa | svaka odluka: smjer, registracija, odluka (zeleno odobreno, crveno odbijeno, ljubičasto ručno), razlog, pouzdanost |
| Aktivne sesije | registracija, vrijeme ulaska, način ulaska (automatski/ručno) |
| Alarmi | aktivni i ugašeni alarmi; potvrdi (*acknowledge*) kad ih riješiš |
| gumbi | Otvori ulaz / Otvori izlaz / Ručno odobri ulaz / Ručno odobri izlaz / Odbij vozilo na ulazu |

## 3.3 Što učiniti kada...

| situacija | na dashboardu | što učiniti |
|---|---|---|
| pločica se ne može pročitati ili je pouzdanost ispod praga | odluka `MANUAL_REQUIRED`, alarm "Potrebna ručna intervencija", rampa zatvorena | provjeri vozilo (kamerom/vizualno) → **Ručno odobri ulaz** (otvara sesiju sa zadnjom očitanom registracijom ili upisanom) ili **Odbij** |
| garaža je puna | `DENIED GARAGE_FULL`, alarm "Garaža puna" | vozilo se vraća; ili pričekaj izlazak |
| vozilo već "unutra" | `DENIED ALREADY_INSIDE` | provjeri je li prethodni izlaz propušten; tehničar briše staru sesiju iz atributa `activeSessions` asseta `Garage` |
| izlaz bez sesije | `DENIED NO_ACTIVE_SESSION` | provjeri registraciju; **Ručno odobri izlaz** (bilježi se "izlaz bez sesije") |
| rampa ne odgovara | alarm "Rampa ne potvrđuje naredbe" | provjeri napajanje/Wi-Fi ESP32 rampi; tipka na rampi radi i bez mreže |
| vozilo čeka, a ništa se ne događa | nema "vozilo" kod rampe, nema nove odluke | kamera ne vidi pločicu ili ALPR nije aktivan: **Otvori ulaz/izlaz** ili tipka na rampi; tehničar provjerava kameru i `alpr-service` |
| rampa se spušta dok vozilo još prolazi | – | **Otvori ulaz/izlaz**; rampa nema senzor, zatvara se kad kamera 2 s ne vidi vozilo |
| senzor mjesta ne radi | mjesto sivo, alarm "Senzor mjesta ne radi" | provjeri kabel senzora (oznaka `S-P0x`) |
| uređaj nije aktivan | alarm "Uređaj nije aktivan" (`esp32-*` ili `alpr-service`) | provjeri napajanje i Wi-Fi uređaja te radi li laptop |
| ThingsBoard, laptop ili Wi-Fi ne radi | dashboard se ne osvježava ili se ne otvara | **nema automatskih odluka**: rampe otvaraj tipkom (zatvaraju se same nakon 10 s); sesije i naplata se ne bilježe dok se ThingsBoard ne vrati |

Svaka ručna radnja zapisuje se kao telemetrija asseta `Garage` s vremenom, operaterom i razlogom (`manual`, `operator`).

## 3.4 Za tehničara

U ThingsBoardu (laptop, `http://localhost:8080`):

| što | gdje |
|---|---|
| tko je trenutno u garaži | *Assets* → `Garage` → *Attributes* (server) → `activeSessions` |
| povijest odluka, sesija i ručnih radnji | *Assets* → `Garage` → *Latest telemetry* / widget "Odluke pristupa" |
| prag, politika, popis dopuštenih | atributi `acceptThreshold`, `policy`, `allowlist` asseta `Garage` |
| zašto je odluka takva | *Rule chains* → glavni rule chain → *Debug mode* na čvorovima, pa *Events* |
| je li uređaj spojen | *Devices* → `esp32-spots`, `esp32-gates`, `alpr-service` → atribut `active` |

Emulacija uređaja i ručni RPC (detalji u [komunikacijskom ugovoru](../sustav/komunikacijski-ugovor.md#alati)):

```bash
mosquitto_pub -h <laptop> -p 1884 -u <TOKEN> -t v1/gateway/telemetry -m '<JSON>'   # pošalji telemetriju kao uređaj
mosquitto_sub -h <laptop> -p 1884 -u <TOKEN> -t v1/gateway/rpc -v                  # što ThingsBoard šalje uređaju
```

Na Jetsonu: `systemctl status garage-alpr` i `journalctl -u garage-alpr -f` (stanje i zapis ALPR-a). Prije ručnog
pokretanja ALPR-a (`run.sh`) zaustavi servis: `sudo systemctl stop garage-alpr`.

## 3.5 Gašenje
Ugasi edge računalo (`sudo shutdown -h now`), zatim maketu sklopkom, na kraju ThingsBoard (`docker compose down`).
I kad se Jetson ugasi samo isključenjem napajanja, ALPR se pri sljedećem uključenju digne sam, ali uredno gašenje
čuva podatkovni disk Jetsona.
Aktivne sesije ostaju u atributu `activeSessions` asseta `Garage`.
