# Rampe, aktuatori i pravila odluke

Zadužen: Luka Oslić, za rampe i aktuatore te za pravila odluke. Pravila su odlukom
[D-014](../../PROJEKT/upravljanje/odluke.md#d-014-odluke-donosi-thingsboard-varijanta-b) prešla iz
`SOFTWARE/edge/edge_service/decisions.py` (varijanta A) u rule chain ThingsBoarda, koji Luka **[PRIJEDLOG]** radi s
Anjom. Zamjena: Lukas Davorija.

Rampa samo izvršava naredbe: diže se na `open`, spušta na `close`, a bez naredbe se sama zatvori nakon 10 s.
Na rampi nema senzora vozila ni svjetla. Vozilo pred rampom vidi kamera (ALPR na Jetsonu), a rule chain u
ThingsBoardu odlučuje smije li ući i kada se rampa zatvara (kad ALPR javi da vozilo više nije u kadru).

Firmware je napisan za varijantu A (Mosquitto, teme `garage/gate/...`). Za varijantu B treba ga prebaciti na
ThingsBoard: ESP32 rampi spaja se kao gateway `esp32-gates` za uređaje `EntranceGate` i `ExitGate`, prima RPC
`open`/`close` na `v1/gateway/rpc` i odgovara u 3 s, a stanje šalje na `v1/gateway/telemetry`
([ugovor 2.1](../../PROJEKT/sustav/komunikacijski-ugovor.md)). Stroj stanja ostaje isti.

## Što je već napravljeno

| | sadržaj |
|---|---|
| [firmware/](firmware) | PlatformIO projekt za ESP32: 2 servo rampe, tipke, zujalica, MQTT naredbe i potvrde, Last Will, heartbeat |
| [firmware/lib/GateLogic](firmware/lib/GateLogic) | stroj stanja rampe (`CLOSED/OPENING/OPEN/CLOSING`), čisti C++ |
| [firmware/test/](firmware/test/test_gate/test_main.cpp) | unit testovi stroja stanja na PC-u |
| [simulator/](simulator) | Python blizanac istog stroja stanja i MQTT simulator obje rampe, s testovima |
| [sigurnosni-testovi-rampi.md](../../PROJEKT/testiranje/sigurnosni-testovi-rampi.md) | sigurnosni testovi s koracima i očekivanim rezultatom |

Firmware je preveden i testovi prolaze, ali na hardveru još nije isproban.

## Stroj stanja

```mermaid
stateDiagram-v2
  [*] --> CLOSED
  CLOSED --> OPENING: open (RPC) / tipka
  OPENING --> OPEN: nakon 1 s
  OPEN --> OPEN: OPEN (produlji otvorenost)
  OPEN --> CLOSING: close (RPC)<br/>ili 10 s nakon zadnjeg open
  OPENING --> CLOSING: CLOSE
  CLOSING --> CLOSED: nakon 1 s
  CLOSING --> OPENING: OPEN / tipka
```

- Rule chain šalje `close` (`VEHICLE_PASSED`) kad ALPR javi `left` (pločica nije viđena ~2,3 s). Dok kamera vidi
  pušteno vozilo, ALPR svake 4 s javlja `present` i rule chain šalje `open` (`HOLD_OPEN`), pa se rampa ne spušta na
  vozilo koje stoji ispod nje.
- Varijanta A: svaka naredba ima `requestId`; isti `requestId` drugi put dobiva potvrdu `DUPLICATE`. Varijanta B:
  RPC ima `id` koji dodjeljuje ThingsBoard, a odgovor nosi isti `id`. Nepoznata naredba dobiva
  `success:false, reason:"INVALID_COMMAND"`.
- Sve radi lokalno: bez Wi-Fi-ja i MQTT-a tipka i dalje otvara, a rampa se i dalje sama zatvara nakon 10 s.
- Rampa nema sigurnosni senzor. Na maketi to nije opasno (SG90 je slab, autić je od plastike), a u stvarnoj
  garaži rampa bi trebala induktivnu petlju ili fotoćeliju.

RPC metode i rok od 3 s za odgovor opisani su u [komunikacijskom ugovoru 2.1](../../PROJEKT/sustav/komunikacijski-ugovor.md#rpc-metode);
naredbe varijante A u [ugovoru 1.1](../../PROJEKT/sustav/komunikacijski-ugovor-v1.md#naredba-rampi-i-odgovor).

## Brzi start

1. Kopiraj `firmware/include/secrets.example.h` u `secrets.h` (Wi-Fi, IP edge računala).
2. Spoji jedan SG90 (napajanje iz 5 V adaptera, ne iz ESP32) i tipku prema
   [shemi](../../PROJEKT/maketa/shema-spajanja.md).
3. `pio run -t upload -d firmware`, zatim `pio device monitor -d firmware`.
4. Serijske naredbe: `open e`, `close e`, `status` (`x` = izlaz).
5. Preko MQTT-a (varijanta A, dok se firmware ne prebaci): `python -m edge_service manual open --gate entrance` ili
   `python -m garage_contract.monitor --pub garage/gate/entrance/command '{"requestId":"t1","command":"OPEN"}'`.
6. Kalibriraj kutove u `config.h` (`closedAngle`, `openAngle`): zatvorena ruka stoji ravno preko trake, a otvorena je
   okrenuta uz otok (isprintana ruka se okreće vodoravno, vidi [3D sklop](../maketa/3d/sklop)).

Unit testovi: `pio test -e native -d firmware` i `pytest simulator`.

## Simulator (za ostale članove)

```bash
python simulator/gate_simulator.py                 # "be" / "bx" = tipka ulaza / izlaza, "s" = stanja
python simulator/gate_simulator.py --no-ack exit   # izlazna rampa ne odgovara -> test alarma
```

Python simulator i C++ firmware imaju isti stroj stanja. Ako mijenjaš jedan, promijeni i drugi, zajedno s testovima.

## Zadaci

- ✅ firmware i definirana MQTT sučelja varijante A (ugovor 1.1 i simulator)
- ⬜ firmware na ThingsBoard: Gateway API (`esp32-gates`), RPC `open`/`close` s odgovorom u 3 s, telemetrija stanja,
  token u `secrets.h`; isto u Python simulatoru
- ⬜ s Anjom: pravila odluke u rule chainu (slučajevi iz `edge/tests/test_decisions.py`)
- ✅ ručno upravljanje kad ALPR ne radi: tipka i serijske naredbe; gumb na dashboardu treba ići kroz rule chain
- ✅ plan sigurnosnih testova · ⬜ provedba
- ⬜ jedan servo pokrenut s ESP32-a (KT2)
- ⬜ montaža obje rampe s Patrikom, kalibracija kutova, tipke
- ⬜ s Lukasom: zaustavna crta tako da kamera vidi pločicu dok autić čeka i da je izgubi kad autić prođe ispod rampe
- ⬜ [sigurnosni testovi](../../PROJEKT/testiranje/sigurnosni-testovi-rampi.md) na hardveru, rezultate predati Lovri
- ⬜ test bez mreže: isključi router, tipka i automatsko zatvaranje (10 s) moraju raditi; nakon uključivanja stanje se ponovno objavi
  (bez ThingsBoarda ovo je jedini način rada rampi, R-19)
