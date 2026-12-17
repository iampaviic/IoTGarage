# Prototip: dva senzora i HTTP prema ThingsBoardu

Zadužen: Toma Burgund. Izvor: službeni GitLab repozitorij, `SOFTWARE/senzori/2senzora.ino`.

[2senzora.ino](2senzora.ino) je prva verzija čvora senzora (Arduino skica za ESP32):

- dva HC-SR04 (TRIG na GPIO 0 i 4, ECHO na GPIO 1 i 5), mjerenje svakih 0,5 s po senzoru;
- mjesto je zauzeto kad je udaljenost manja od 5 cm;
- kad se stanje promijeni, šalje HTTP POST na ThingsBoard
  (`http://<THINGSBOARD_IP>:8080/api/v1/<token>/telemetry`) s porukom `{"state": <bitmaska>}`,
  gdje bit `i` znači da je mjesto `i` zauzeto.

Ovdje je bez podataka za prijavu: prije prevođenja upiši Wi-Fi, IP ThingsBoarda i *access token* uređaja
(`WIFI_SSID`, `WIFI_PASSWORD`, `THINGSBOARD_IP`, `DEVICE_ACCESS_TOKEN`), ali ih ne komitaj.

Razlike od [firmwarea](../firmware) i [komunikacijskog ugovora](../../../PROJEKT/sustav/komunikacijski-ugovor.md):
prototip ima dva mjesta umjesto šest, šalje HTTP umjesto MQTT-a, jednu bitmasku umjesto stanja po mjestu
(`ParkingSpot-0x`) i nema filtar (medijan, histereza) ni LED traku.
