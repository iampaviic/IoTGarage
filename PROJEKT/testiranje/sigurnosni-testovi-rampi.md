# Sigurnosni testovi rampi

Provesti za **obje** rampe, rezultat upisati ovdje i u [testni zapisnik](testni-zapisnik.md).
Logika firmwarea pokrivena je unit testovima (`firmware/test`, `simulator/test_gate_sim.py`); ovdje se provjerava
stvarni hardver (servo, montaža, kamera). Naredbe šalje ThingsBoard kao RPC `open`/`close` (D-014,
[komunikacijski ugovor](../sustav/komunikacijski-ugovor.md#rpc-metode)); za ručno slanje vidi
[Alati](../sustav/komunikacijski-ugovor.md#alati). Rampa nema senzor vozila: dolazak i prolazak vozila javlja ALPR,
pa testovi TC-R04, TC-R05 i TC-R11 trebaju Jetson s kamerom i rule chain.

> Stupac „očekivano” opisuje varijantu B. Dok firmware ne prijeđe na ThingsBoard RPC, TC-R01 – TC-R10 izvode se po
> [ugovoru varijante A](../sustav/komunikacijski-ugovor-v1.md#naredba-rampi-i-odgovor) (Mosquitto, `requestId`).

| ID | test | koraci | očekivano | ulaz | izlaz |
|---|---|---|---|---|---|
| TC-R01 | otvaranje na naredbu | RPC `open` (`MANUAL`) | odgovor `success:true` s istim `id` < 1 s; `state` `OPENING`, zatim `OPEN` | | |
| TC-R02 | zatvaranje na naredbu | RPC `close` | `CLOSING` → `CLOSED` | | |
| TC-R03 | automatsko zatvaranje (firmware) | RPC `open`, zatim ništa | nakon 10 s `CLOSING` (`source: AUTO_CLOSE`) | | |
| TC-R04 | zatvaranje kad vozilo prođe | autić na crtu, čekaj `GRANTED`, gurni ga kroz rampu bez zastajanja | ALPR šalje `left` (~2,3 s bez pločice), rule chain odmah šalje `close` (`VEHICLE_PASSED`); ruka ne dodirne autić | | |
| TC-R05 | ne spušta se na vozilo koje kamera vidi | nakon `GRANTED` ostavi autić na crti 30 s | rampa ostaje `OPEN`; na svaki `present` (4 s) rule chain šalje `open` (`HOLD_OPEN`) | | |
| TC-R06 | ručna tipka | kratko pritisni tipku | otvara se i bez Wi-Fi-ja, sama se zatvori nakon 10 s | | |
| TC-R07 | tipka dok se zatvara | pritisni tipku dok se rampa spušta | odmah `OPENING` (`source: BUTTON`) | | |
| TC-R08 | dvostruka naredba | dva RPC `open` zaredom | rampa ostaje `OPEN`, nema dvostrukog pomaka; vrijeme do automatskog zatvaranja kreće iznova | | |
| TC-R09 | nevaljana naredba | RPC metoda `fly` i `reset` | `success:false`, `reason: INVALID_COMMAND`, rampa miruje | | |
| TC-R10 | ispad ThingsBoarda | zaustavi ThingsBoard (`docker compose stop`), pritisni tipku | otvaranje lokalno radi, zatvaranje nakon 10 s; nakon povratka ThingsBoard dobiva stanje | | |
| TC-R11 | ispad ALPR-a | Jetson ugašen, autić dođe | rampa ostaje zatvorena (nema odluke), alarm "Uređaj nije aktivan", tipka radi | | |
| TC-R12 | restart ESP32 | reset tipka na ESP32 | rampa se zatvori/ostane zatvorena, `online:true`, `source: BOOT` < 10 s | | |
| TC-R13 | struja servo | oba servo istovremeno | ESP32 se ne resetira (napajanje odvojeno, kondenzator) | | |

Rampa nema sigurnosni senzor (D-012, R-17). Ako u TC-R04 ruka dodirne autić, pomakni zaustavnu crtu ili kameru tako
da kamera gubi pločicu tek kad autić prođe ispod rampe, ili povećaj vrijeme do `left` u ALPR-u (`LEAVE_GRACE`).
