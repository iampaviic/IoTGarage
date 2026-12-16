# 3. Korisničke upute

Za **operatera** garaže (osoba koja prati dashboard) i za **tehničara** koji sustav pokreće.

## 3.1 Pokretanje sustava

1. Uključi maketu sklopkom (5 V adapter) – na LED traci zasvijetli ledica svakog mjesta, rampe se zatvore.
2. Uključi edge računalo (Jetson Orin Nano) s obje kamere. Servisi (Mosquitto, edge servis, ThingsBoard bridge) se pokreću sami
   (Docker `restart: unless-stopped` ili systemd). Provjera: `docker compose -f docker-compose.edge.yml ps`.
3. Na laptopu pokreni ThingsBoard (`docker compose up -d` u `SOFTWARE/thingsboard`) i otvori
   `http://localhost:8080` → *Dashboards* → **Garaža – nadzor**.
4. Nakon ~30 s: sva mjesta imaju boju (zeleno/crveno), rampe "zatvorena", broj slobodnih mjesta je točan.

## 3.2 Dashboard "Garaža – nadzor"

| dio | značenje |
|---|---|
| tlocrt | zeleno = slobodno, crveno = zauzeto, **sivo = nepoznato** (senzor ne radi – ne broji se kao slobodno) |
| ULAZ / IZLAZ | stanje rampe, vidi li kamera vozilo pred rampom ("vozilo"), zadnja očitana registracija i pouzdanost |
| plavi kvadrat | broj slobodnih mjesta |
| Odluke pristupa | svaka odluka: smjer, registracija, odluka (zeleno odobreno, crveno odbijeno, žuto ponovno snimanje, ljubičasto ručno), razlog, pouzdanost |
| Alarmi | aktivni i ugašeni alarmi; potvrdi (*acknowledge*) kad ih riješiš |
| gumbi | Otvori ulaz / Otvori izlaz / Ručno odobri ulaz / Ručno odobri izlaz / Odbij vozilo na ulazu |

## 3.3 Što učiniti kada...

| situacija | na dashboardu | što učiniti |
|---|---|---|
| pločica se ne može pročitati | odluka `MANUAL_REQUIRED`, alarm "Potrebna ručna intervencija", rampa zatvorena | provjeri vozilo (kamerom/vizualno) → **Ručno odobri ulaz** (otvara sesiju s zadnjom očitanom registracijom) ili **Odbij** |
| garaža je puna | `DENIED GARAGE_FULL`, alarm "Garaža puna" | vozilo se vraća; ili pričekaj izlazak |
| vozilo već "unutra" | `DENIED ALREADY_INSIDE` | provjeri je li prethodni izlaz propušten; tehničar može zatvoriti staru sesiju (`parking-sessions close <REG>`) |
| izlaz bez sesije | `DENIED NO_ACTIVE_SESSION` | provjeri registraciju; **Ručno odobri izlaz** (bilježi se "izlaz bez sesije") |
| rampa ne odgovara | alarm "Rampa ne potvrđuje naredbe" | provjeri napajanje/Wi-Fi ESP32 rampi; tipka na rampi radi i bez mreže |
| vozilo čeka, a ništa se ne događa | nema "vozilo" kod rampe, nema nove odluke | kamera ne vidi pločicu: **Otvori ulaz/izlaz** ili tipka na rampi; tehničar provjerava kameru |
| rampa se spušta dok vozilo još prolazi | – | **Otvori ulaz/izlaz**; rampa nema senzor, zatvara se 2 s nakon što kamera izgubi vozilo |
| senzor mjesta ne radi | mjesto sivo, alarm "Senzor mjesta ne radi" | provjeri kabel senzora (oznaka `S-P0x`) |
| ThingsBoard ne radi | dashboard se ne osvježava | **garaža i dalje radi**; podaci će se pojaviti kad se ThingsBoard vrati |

Svaka ručna radnja zapisuje se u bazu s vremenom, operaterom i napomenom (`parking-sessions events`).

## 3.4 Naredbe za tehničara

```bash
parking-sessions --db data/garage.db list --active          # tko je trenutno u garaži
parking-sessions --db data/garage.db list --plate ZG1234AB  # povijest vozila
parking-sessions --db data/garage.db show <ID sesije>       # detalji, trenutna cijena
parking-sessions --db data/garage.db stats --days 7         # statistika, ulasci po satu
parking-sessions --db data/garage.db events --limit 20      # zapis odluka i ručnih radnji
python -m edge_service manual approve-entry --plate ZG1234AB --note "razlog"
python -m garage_contract.monitor                           # sve MQTT poruke uživo
```

## 3.5 Gašenje
Ugasi edge računalo (`sudo shutdown now`), zatim maketu sklopkom. Aktivne sesije ostaju u bazi.
