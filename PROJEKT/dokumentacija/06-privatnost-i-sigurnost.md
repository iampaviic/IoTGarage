# 6. Privatnost i sigurnost

Registarske oznake, slike vozila i vremena ulaska/izlaska mogu se povezati s osobama (osobni podaci prema
GDPR-u). Iako maketa ne obrađuje stvarne osobe, sustav je napravljen prema načelima zaštite podataka
(smjernice EDPB-a za povezana vozila – lokalna obrada; AZOP – svrha, zaštita, označavanje videonadzora).

| načelo | provedba u sustavu |
|---|---|
| minimizacija | slike se obrađuju u memoriji i ne spremaju; opcionalno samo izrez pločice (`privacy.save_crops`) |
| lokalna obrada | slike obrađuje samo ALPR na edge računalu; u ThingsBoard (laptop u lokalnoj mreži makete) idu samo rezultati (registracija, pouzdanost) |
| ograničeno čuvanje | ThingsBoard TTL 30 dana (`SQL_TTL_TS_TS_KEY_VALUE_TTL`) za odluke i završene sesije; aktivna sesija se briše pri izlasku; izrezi pločica (samo za otklanjanje grešaka) brišu se nakon 30 dana |
| izmišljeni podaci | sve pločice generira `generate_plates.py`; stvarne registracije zabranjene u repozitoriju i izvještaju |
| ograničen pristup | ThingsBoard samo u lokalnoj mreži makete, s promijenjenom lozinkom; svaki gateway uređaj ima svoj tajni token |
| sljedivost | svaka ručna radnja zapisuje operatera, vrijeme i razlog (telemetrija `manual`, `operator` asseta `Garage`) |
| označavanje | na maketi natpis "Prostor pod videonadzorom" kao u stvarnoj garaži |

## Sigurnosne mjere (za demonstraciju)
- ESP32: Wi-Fi lozinka i token uređaja samo u `secrets.h` (ne komita se)
- ThingsBoard: promijeniti `tenant@thingsboard.org` lozinku; tokeni uređaja `esp32-spots`, `esp32-gates` i
  `alpr-service` tajni; za aplikaciju korisnik samo za čitanje
- Wi-Fi: zasebna mreža za maketu (WPA2)
- Fizička sigurnost rampe: nema senzora; dok kamera vidi pušteno vozilo, rule chain drži rampu gore, a zatvara je
  tek kad ALPR 2 s ne vidi vozilo. Na maketi je to dovoljno (slab servo), u stvarnoj garaži treba petlja ili fotoćelija
