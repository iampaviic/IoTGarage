# Sigurnosni testovi rampi

Provesti za **obje** rampe, rezultat upisati ovdje i u [testni zapisnik](testni-zapisnik.md).
Logika je već pokrivena unit testovima (`firmware/test`, `simulator/test_gate_sim.py`,
`edge/tests/test_access_control.py`, `edge/tests/test_presence.py`); ovdje se provjerava stvarni hardver (servo,
montaža, kamera). Rampa nema senzor vozila: dolazak i prolazak vozila javlja kamera, pa testovi TC-R04, TC-R05 i
TC-R11 trebaju edge računalo s kamerom.

| ID | test | koraci | očekivano | ulaz | izlaz |
|---|---|---|---|---|---|
| TC-R01 | otvaranje na naredbu | `open` preko MQTT-a | `OPENING` s istim `requestId` < 1 s, zatim `OPEN` | | |
| TC-R02 | zatvaranje na naredbu | `close` | `CLOSING` → `CLOSED` | | |
| TC-R03 | automatsko zatvaranje (firmware) | `open`, zatim ništa | nakon 10 s `CLOSING` (`source: AUTO_CLOSE`) | | |
| TC-R04 | zatvaranje kad vozilo prođe | autić na crtu, čekaj `GRANTED`, gurni ga kroz rampu bez zastajanja | `alpr/<gate>/presence` `false`, 2 s kasnije `CLOSE` (`VEHICLE_PASSED`); ruka ne dodirne autić | | |
| TC-R05 | ne spušta se na vozilo koje kamera vidi | nakon `GRANTED` ostavi autić na crti 30 s | rampa ostaje `OPEN`; svake 4 s `OPEN` (`HOLD_OPEN`) | | |
| TC-R06 | ručna tipka | kratko pritisni tipku | otvara se i bez Wi-Fi-ja, sama se zatvori nakon 10 s | | |
| TC-R07 | tipka dok se zatvara | pritisni tipku dok se rampa spušta | odmah `OPENING` (`source: BUTTON`) | | |
| TC-R08 | dvostruka naredba | pošalji isti `requestId` dvaput | drugi put `DUPLICATE`, nema dvostrukog pomaka | | |
| TC-R09 | nevaljana naredba | `{"requestId":"x","command":"FLY"}` i `"command":"RESET"` | `success:false`, `INVALID_COMMAND`, rampa miruje | | |
| TC-R10 | ispad MQTT-a | zaustavi Mosquitto, pritisni tipku | otvaranje lokalno radi, zatvaranje nakon 10 s; nakon povratka broker dobiva stanje | | |
| TC-R11 | ispad edge-a | edge ugašen, autić dođe | rampa ostaje zatvorena (nema odluke), tipka radi | | |
| TC-R12 | restart ESP32 | reset tipka na ESP32 | rampa se zatvori/ostane zatvorena, `online:true`, `source: BOOT` < 10 s | | |
| TC-R13 | struja servo | oba servo istovremeno | ESP32 se ne resetira (napajanje odvojeno, kondenzator) | | |

Rampa nema sigurnosni senzor (D-012, R-17). Ako u TC-R04 ruka dodirne autić, pomakni zaustavnu crtu ili kameru tako
da kamera gubi pločicu tek kad autić prođe ispod rampe, ili povećaj `access.close_after_pass_s` u `edge.yaml`.
