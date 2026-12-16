# 7. Zaključak i buduća poboljšanja

## 7.1 Što radi
_(šest kriterija uspjeha iz plana – za svaki dokaz: test, mjerenje, slika)_

## 7.2 Poznata ograničenja
- OCR (fast-plate-ocr, opći model) ponekad grb pročita kao „1“; prag na najmanjoj vjerojatnosti znaka sprječava
  automatsko prihvaćanje krivog čitanja, ali više vozila ide na ručno odobrenje
- odluke donosi ThingsBoard na laptopu: bez njega ili bez Wi-Fi-ja rampe rade samo tipkom (varijanta B, D-014)
- rampa nema senzor vozila: dolazak i prolazak javlja kamera, pa vozilo s nečitljivom ili zaklonjenom pločicom
  treba pustiti ručno; rampa nema sigurnosni senzor (stvarna garaža treba induktivnu petlju ili fotoćeliju)
- HC-SR04 osjetljiv na kut i jeke; mjesto bez kalibracije može griješiti
- _(dopuniti rezultatima s makete)_

## 7.3 Buduća poboljšanja
- detektor vozila (ne samo pločice) na GPU-u Jetson Orin Nana, koji bi prepoznao i vozilo bez pločice
- lokalna rezerva odluka na edge računalu kad ThingsBoard ne radi (kod varijante A već postoji)
- online plaćanje / rezervacija mjesta, mobilno prilagođen dashboard
- sinkronizacija sesija u oblak, više garaža
- TLS na MQTT-u, autentikacija uređaja certifikatima
