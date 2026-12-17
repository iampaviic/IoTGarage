# Izvršne verzije

Popunjava se na kraju projekta, kad je rad gotov. Naredbe se pokreću iz mape `SOFTWARE`.

| datoteka | kako nastaje |
|---|---|
| `firmware-senzori.bin` | `pio run -d senzori/firmware`, zatim kopirati `senzori/firmware/.pio/build/esp32dev/firmware.bin` |
| `firmware-rampe.bin` | isto za `rampe/firmware` |
| `alpr-dev.tar` | Docker slika ALPR-a za Jetson: `docker build -t alpr-dev alpr`, zatim `docker save alpr-dev -o izvrsne-verzije/alpr-dev.tar` (ako je prevelika za repozitorij, navesti gdje je spremljena; TensorRT engine se gradi na Jetsonu) |
| rule chain i dashboardi | izvoz iz ThingsBoarda u `thingsboard/rule-chains/` i `thingsboard/dashboards/` (JSON), uvoz preko *Import* |
| mobilna aplikacija | APK (Android) ili uputa za instalaciju, kad bude gotova |

Upload `.bin` datoteke na ESP32 bez PlatformIO-a (bootloader i particije već postoje na ESP32 koji je jednom
flashan PlatformIO-om):

```bash
esptool.py --chip esp32 write_flash 0x10000 firmware-senzori.bin
```
