# Scenarij završne demonstracije

Trajanje ~10 min + pitanja. Uloge: **voditelj** (priča), **operater** (dashboard), **vozač** (pomiče autiće),
**tehničar** (ThingsBoard s rule chainom u drugoj kartici, spreman za plan B).

## Kontrolna lista (dan prije i 30 min prije)

- [ ] maketa uključena, na LED traci sve ledice mjesta zelene, rampe zatvorene
- [ ] laboratorijski ThingsBoard dostupan iz mreže makete; `esp32-spots`, `esp32-gates` i `alpr-service` aktivni
- [ ] Jetson Orin Nano: ALPR kontejner `running` (`docker ps`); kamera spojena (`cameraOk` `true`), na streamu
  regije ulaza i izlaza obuhvaćaju svoje trake, prazne trake ne daju očitanje
- [ ] ThingsBoard otvoren: dashboard "Garaža – nadzor" (puni zaslon) + "Garaža – analitika" u drugoj kartici
- [ ] atributi asseta `Garage`: `acceptThreshold` 0,95, `policy`, `activeSessions` prazan (`{}`)
- [ ] fiktivna povijest obrisana: `python SOFTWARE/thingsboard/tools/seed_history.py --clear` (prikazujemo **stvarne** podatke)
- [ ] atribut `pricingProfile` = `demo` (1 min = 1 h → vidi se cijena)
- [ ] 3 autića s pločicama (npr. `ZG1234AB`, `ST555B`, i jedan s prljavom pločicom: znakovi zamrljani, okvir vidljiv)
- [ ] u drugoj kartici rule chain s uključenim *Debug mode* (za pitanja "kako je odlučeno")
- [ ] rezervni video (`demo.mp4`) na laptopu i USB-u; rezervni ESP32, kabel, punjač
- [ ] plan B: varijanta A (Mosquitto + edge servis na Jetsonu, firmware varijante A) ili simulacija
  `python SOFTWARE/integracija/simulacija.py --tb --interactive` (R-21)

## Glavni scenarij

| # | radnja | što se vidi | tko |
|---|---|---|---|
| 1 | pokaži dashboard | sva mjesta zelena, "6 slobodnih mjesta" (ili koliko ih je) | operater |
| 2 | autić `ZG1234AB` dolazi do ulaza, staje na graničnik | kamera vidi pločicu u regiji ulaza, ALPR uzme najbolji isječak i pročita ga | vozač |
| 3 | ALPR | `ALPR-Entrance` šalje očitanje; na tlocrtu kod ULAZA: `ZG 1234-AB`, pouzdanost ≥ 95 % | operater |
| 4 | odluka | tablica odluka: `ENTRY ZG1234AB GRANTED AUTHORIZED` | voditelj objašnjava odluku u rule chainu (prag, slobodna mjesta, nije već unutra) |
| 5 | rampa se otvara | servo, dashboard "otvorena" | – |
| 6 | autić prolazi, rampa se zatvara | kamera ~2 s ne vidi pločicu → `left` → `close` (`VEHICLE_PASSED`) (voditelj: na rampi nema senzora) | vozač |
| 7 | parkiranje na P03 | P03 crveno, broj slobodnih −1, ledica P03 na LED traci crvena | vozač |
| 8 | pokaži aktivnu sesiju | widget "Aktivne sesije" ili atribut `activeSessions` asseta `Garage` | operater |
| 9 | analitika | graf zauzetosti skočio, "ulasci po satu" +1 | operater |
| 10 | (nakon ~2 min) autić napušta P03 i dolazi na izlaz | P03 zeleno | vozač |
| 11 | ALPR na izlazu, pronađena sesija | tablica: `EXIT ZG1234AB GRANTED` | – |
| 12 | trajanje i cijena | analitika / tablica sesija: npr. 2,3 min → **3,00 €** (demo naplata) | voditelj objašnjava pravilo naplate |
| 13 | rampa se otvara, autić izlazi, sesija zatvorena | sesija nestaje iz "Aktivne sesije", u povijesti s trajanjem i cijenom | operater |

## Kontrolirana greška (odabrati jednu ili dvije)

**A – nečitljiva pločica:** autić s prljavom pločicom → kamera vidi pločicu, ali je ne može pouzdano pročitati
(ALPR čita najbolji isječak) → pouzdanost ispod praga ili prazan `plate` → `MANUAL_REQUIRED`, alarm "Potrebna ručna intervencija",
rampa **ostaje zatvorena**. Operater klikne "Ručno odobri ulaz" → `GRANTED` (ručno), sesija s `entryMode = MANUAL`
i zapis tko i zašto (`manual`, `operator`). Ako kamera pločicu uopće ne vidi, ništa se ne pokreće; operater upiše registraciju i
odobri ulaz s dashboarda (rampa se sama zatvori nakon 10 s).

**B – ThingsBoard ne radi:** prekini vezu makete s ThingsBoardom (isključi izlaz routera na mrežu) → autić dođe, rampa se **ne** otvara (nema odluke).
Vozač pritisne tipku na rampi → rampa se otvori i sama zatvori nakon 10 s (voditelj: degradirani rad, D-014).
`docker compose start` → uređaji se sami spoje; ovaj ulaz nema sesiju.

**C – izlaz bez sesije:** autić koji nije ušao dođe na izlaz → `DENIED NO_ACTIVE_SESSION`.

**D – senzor ne radi:** odspoji jedan HC-SR04 → mjesto sivo `UNKNOWN`, ne broji se kao slobodno, alarm.

## Rezervni video

Snimiti cijeli glavni scenarij + grešku A u fazi 4, do KT7 (17.1.2027.) (mobitel na stativu + snimka zaslona dashboarda),
montirati jedno do drugog. Trajanje ≤ 4 min.

## Šest kriterija uspjeha (pokazati eksplicitno)

1. Maketa radi pouzdano → koraci 1–13 bez zastoja
2. Senzori ispravno prikazuju zauzetost → koraci 7, 10 + testni zapis 20x (Toma)
3. ALPR čita testne registracije → korak 3 + tablica točnosti (Sven, Lukas)
4. Rampe reagiraju na odluke (ThingsBoard u lokalnoj mreži) → koraci 5, 6, 11 + greška A
5. ThingsBoard prikazuje stvarno stanje i povijest → koraci 1, 9, 12
6. Potpuna parkirna sesija → koraci 8, 12, 13
