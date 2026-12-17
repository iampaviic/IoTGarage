# Rule chainovi (laboratorijski ThingsBoard)

Izvoz rule chainova s laboratorijskog ThingsBoarda (CE 4.3.1). Nakon svake promjene na ThingsBoardu izvezi
promijenjeni rule chain (*Rule chains* → ⋮ → *Export rule chain*) i zamijeni datoteku ovdje.

| datoteka | rule chain | što radi |
|---|---|---|
| [root_rule_chain.json](root_rule_chain.json) | Root Rule Chain | sprema telemetriju i atribute; telemetriju šalje u ostala tri rule chaina |
| [parking_-_vrijeme_trajanja.json](parking_-_vrijeme_trajanja.json) | Parking - vrijeme trajanja | uređajima `ParkingSpot*` sprema atribute `lastState` i `occupiedSince` |
| [jetson_lpr_open_ramp.json](jetson_lpr_open_ramp.json) | Jetson LPR Open Ramp | pouzdano očitanje registracije → RPC `otvori` uređaju `ESP32-C6 DevKit-1-rampe` |
| [jetson_close_ramp.json](jetson_close_ramp.json) | Jetson Close Ramp | `left` s Jetsona ili rampe ALPR-a → RPC `zatvori` |

## Filter za otvaranje rampe

Prvi čvor rule chaina *Jetson LPR Open Ramp* propušta poruku samo ako vrijedi sve:

- poruka dolazi od `Jetson-Nano`, `ALPR-Entrance` ili `ALPR-Exit`;
- `plate` nije prazan (prazan `plate` znači da registracija nije pročitana);
- registracija ima hrvatski format: 2 slova poznate oznake grada, 3–4 znamenke, 1–2 slova (dijakritike, razmaci
  i crtice se prije provjere uklanjaju, npr. `ČK 4323-T` → `CK4323T`);
- `conf` ≥ prag: atribut `acceptThreshold` ako ga prethodni čvor stavi u metadata (`ss_acceptThreshold` ili
  `acceptThreshold`), inače 0,95.

Prag 0,95 vrijedi za `conf` = najmanja vjerojatnost znaka ([ugovor](../../../PROJEKT/sustav/komunikacijski-ugovor.md#poruke-alpr-a)).
Na 107 testnih isječaka uz najmanji znak filter otvara za 87 od 98 točnih očitanja i ni za jedno od 9 pogrešnih.
Dok `ocr.py` šalje prosjek znakova, otvara za 94 od 98 točnih i 3 od 9 pogrešnih. Stari filter otvarao je za svako
očitanje.

Promjena na ThingsBoardu: otvori rule chain *Jetson LPR Open Ramp*, dvoklik na prvi čvor, zamijeni skriptu onom
iz `jetson_lpr_open_ramp.json` (ključ `jsScript` prvog čvora), *Apply*, pa spremi rule chain. Uvoz cijele
datoteke napravio bi novi rule chain, pa bi u rootu trebalo preusmjeriti čvor *Ramp Control* na njega.

## Filter za zatvaranje rampe

Prvi čvor rule chaina *Jetson Close Ramp* propušta poruku s nepraznim `left` od `Jetson-Nano`, `ALPR-Entrance` ili
`ALPR-Exit`. Prije je prihvaćao samo `Jetson-Nano`; kad ALPR šalje kao gateway (ugovor 2.1), originator poruke je
uređaj rampe, pa bez ove izmjene rampa ne bi zatvarala. Prazan `left` (nečitljivo vozilo) ne zatvara, kao ni dosad.
Na ThingsBoardu se mijenja isto kao filter za otvaranje: skripta prvog čvora iz `jetson_close_ramp.json`.

Test: `pytest thingsboard/tests/test_rule_chains.py` (iz mape `SOFTWARE`, treba Node.js) pokreće skriptu filtera
na 20 slučajeva za otvaranje i 7 za zatvaranje.
