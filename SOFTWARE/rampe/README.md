# Rampe, aktuatori i lokalna kontrola pristupa

Zadužen: Luka Oslić, za rampe i aktuatore te, s Lukasom, za pravila lokalne kontrole pristupa (`decisions.py` i
`access_control.py` u [SOFTWARE/edge/edge_service](../edge/edge_service)). Zamjena: Lukas Davorija.

Rampa samo izvršava naredbe: diže se na `OPEN`, spušta na `CLOSE`, a bez naredbe se sama zatvori nakon 10 s.
Na rampi nema senzora vozila ni svjetla. Vozilo pred rampom vidi kamera na edge računalu, a access control
odlučuje smije li ući i kada se rampa zatvara (2 s nakon što kamera više ne vidi vozilo).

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
  CLOSED --> OPENING: OPEN (MQTT) / tipka
  OPENING --> OPEN: nakon 1 s
  OPEN --> OPEN: OPEN (produlji otvorenost)
  OPEN --> CLOSING: CLOSE (MQTT)<br/>ili 10 s nakon zadnjeg OPEN
  OPENING --> CLOSING: CLOSE
  CLOSING --> CLOSED: nakon 1 s
  CLOSING --> OPENING: OPEN / tipka
```

- Access control šalje `CLOSE` (`VEHICLE_PASSED`) 2 s nakon što kamera više ne vidi vozilo. Dok kamera vidi
  pušteno vozilo, svake 4 s šalje `OPEN` (`HOLD_OPEN`), pa se rampa ne spušta na vozilo koje stoji ispod nje.
- Svaka naredba ima `requestId`. Isti `requestId` drugi put dobiva potvrdu `DUPLICATE` i ne izvršava se ponovno.
  Nepoznata naredba dobiva `success:false, reason:"INVALID_COMMAND"`.
- Sve radi lokalno: bez Wi-Fi-ja i MQTT-a tipka i dalje otvara, a rampa se i dalje sama zatvara nakon 10 s.
- Rampa nema sigurnosni senzor. Na maketi to nije opasno (SG90 je slab, autić je od plastike), a u stvarnoj
  garaži rampa bi trebala induktivnu petlju ili fotoćeliju.

Naredbe, potvrde i rok od 3 s za potvrdu opisani su u
[komunikacijskom ugovoru](../../PROJEKT/sustav/komunikacijski-ugovor.md#naredba-rampi-i-odgovor).

## Brzi start

1. Kopiraj `firmware/include/secrets.example.h` u `secrets.h` (Wi-Fi, IP edge računala).
2. Spoji jedan SG90 (napajanje iz 5 V adaptera, ne iz ESP32) i tipku prema
   [shemi](../../PROJEKT/maketa/shema-spajanja.md).
3. `pio run -t upload -d firmware`, zatim `pio device monitor -d firmware`.
4. Serijske naredbe: `open e`, `close e`, `status` (`x` = izlaz).
5. Preko MQTT-a: `python -m edge_service manual open --gate entrance` ili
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

- ✅ firmware i definirana MQTT sučelja (ugovor i simulator)
- ✅ ručno upravljanje kad ALPR ne radi: tipka, serijske naredbe, gumb na dashboardu, `edge_service manual`
- ✅ plan sigurnosnih testova · ⬜ provedba
- ⬜ jedan servo pokrenut s ESP32-a (KT2)
- ⬜ montaža obje rampe s Patrikom, kalibracija kutova, tipke
- ⬜ s Lukasom: zaustavna crta tako da kamera vidi pločicu dok autić čeka i da je izgubi kad autić prođe ispod rampe
- ⬜ [sigurnosni testovi](../../PROJEKT/testiranje/sigurnosni-testovi-rampi.md) na hardveru, rezultate predati Lovri
- ⬜ test bez mreže: isključi router, tipka i automatsko zatvaranje (10 s) moraju raditi; nakon uključivanja stanje se ponovno objavi
