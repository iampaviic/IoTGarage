# Zapisnik sastanka - 5.11.2026.

**Datum održavanja:** 5.11.2026. (četvrtak)  
**Sljedeći sastanak:** 12.11.2026. (za tjedan dana)  
**Prisutni:** Svi članovi tima, svi mentori osim prof. Ivane Podnar Žarko i svi asistenti  

## Rasprave i zaključci

- **Pogledali video koji prikazuje rad senzora i rampe**
  Potrebno ispitati i pripaziti na kut pod kojim senzor registrira objekt. Na rampu je potrebno dodati senzor da namo kada bi trebalo spustiti rampu

- **Koliko ESP-ova će biti potrebno?**  
  Jedan ESP može pokriti 4 parkirna mjesta. Dogovoriti broj parkirnih mjesta i broj ESP-ova koji će biti potreban za izradu sustava.

- **Prikazali demo Thingsboarda**  
  Thingsboard je dignut lokalno u labosu. Upute za pristup Thingsboard instanci se nalazi u OSTALO/thingsboard-pristup.txt.
  Ne zaboraviti dodati autorizaciju na Thingsboardu.

- **MQTT ili MQTTS?**  
  Ako želimo sigurnu komunikaciju, kao opcija se nameće i uporaba protokola MQTTS (MQTT sa TLS enkripcijom). Nije ustanovljeno na sastanku podržava li ESP32 MQTTS protokol.

- **ALPR i OCR**  
  Za ALPR je prijedlog YOLO, za OCR asistentica preporučila FastPlateOCR ili EasyOCR. Mi smo još rekli da u obzir uzimamo i TesseractOCR.

- **Kamera/kamere**
  Prof. Kušek predložio uporabu jedne kamere koju bismo podijelili na dvije regije - ulaz/izlaz. Asistentica Ana naglasila da pazimo na threshold za prepoznavanje tablica jer je moguće da ih je više vidljivo na kameri pa je potrebno gledati onu najveću (najbližu kameri).

## TODO za sljedeći tjedan
- završiti inicijalnu verziju plana projekta
- poslati mail za 3 modela za 3D printanje

- 