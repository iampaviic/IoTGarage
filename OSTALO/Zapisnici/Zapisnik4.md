# Zapisnik sastanka - 12.11.2026.

**Datum održavanja:** 12.11.2026. (četvrtak)  
**Sljedeći sastanak:** 19.11.2026. (za tjedan dana)  
**Prisutni:** Svi članovi tima, svi mentori i svi asistenti  

## Rasprave i zaključci

- **Pregled inicijalnog plana projekta**
  Mobilnu aplikaciju možemo napraviti samo ako baš želimo i ako bude vremena za to (to je kao add-on). Sve je vidljivo na Thingsboardu. 
  Za ALPR i OCR možemo koristiti i kamere (Ana donijela 3 kamere) ili uslikati autiće s tablicama i to koristiti za testiranje.
  Napraviti s kamerama testni skup fotografija za testiranje ALPR i OCR.
  Devijacija: pomak kamere od standardnog položaja za čitanje tablica.
  Bilo bi dobro fiksirati fokus na kamerama da se fokusira uvijek na autiće (u smislu konfiguracije kamera).
  Točnost detekcije registarskih pločica ne mora i teško da će biti >= 90%, prof. Ivana navodi 60% kao zadovoljavajuće.
  Ledice koje je prof. Kušek naručio su RGB (stižu kroz 2 tjedna).
  Testni plan i testni zapisnik -> koji autići s kojim registarskim oznakama, precizirati kako ćemo mjeriti 3s - to treba biti u testnom planu, ovakvi detalji trebaju biti specificirani.
  Upravljanje projektom u WBS nije komponenta koju je potrebno integrirati s ostatkom sustava -> ispraviti.
  Zapisnik svakog sastanka treba biti na kraju plana projekta.
  Sada se fizički ne predaje plan projekta, samo digitalna verzija.

- **Demo - detekcija zauzetosti parkirnih mjesta**

- **ALPR & OCR**  
  Svenov prijedlog - Docker image staviti na Gitlab koji se onda skida na Jetson.
  Preporuka da provjerimo jel se model izvršava na GPU.
  Dvije opcije: 1) jedna kamera, 2) dvije kamere - vidjet ćemo šta je lakše. Ako koristimo 1), fokus može biti problem.
  Preporuka je koristiti dvije kamere, jednu na ulazu, drugu na izlazu zbog preciznosti i točnosti.
  fast-plate-ocr konačno izabran kao model za OCR.
  Provjeriti kako se ponaša taj model zajedno sa YOLO na Jetsonu.

- **3D printanje**  
  Bit će riješeno.

- **Kamera/kamere**
  Dobili smo tri kamere. Uzeli jednu kameru za testiranje i rad.

- **Autići**
  Prof. Ivana donijela autiće.

## TODO za sljedeći tjedan
- Promijeniti broj kamera u planu projekta.
- Gitlab repo nije javan, nego privatan.
- Pokušati napraviti nešto za slj. tjedan vezano uz ALPR i OCR.