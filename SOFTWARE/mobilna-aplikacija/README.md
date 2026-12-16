# Mobilna aplikacija – analitika garaže

**Zadužen:** Leo Hreljanović. Zamjena za ThingsBoard dio: Anja.

Aplikacija prikazuje analitiku garaže – zauzetost, ulaske po satu, prosječno trajanje parkiranja i povijest
sesija. Podatke **samo čita** iz ThingsBoarda preko REST API-ja; garaža nikad ne ovisi o njoj (vidi rizik R-15
u [planu projekta](../../PROJEKT/plan-projekta)).

## Kako dohvatiti podatke

- ThingsBoard pokreni prema [thingsboard/README.md](../thingsboard/README.md); podaci bez hardvera:
  `python integracija/simulacija.py --broker --tb` (iz mape `SOFTWARE`).
- Za aplikaciju napravi korisnika **samo za čitanje** (customer user), ne koristi tenant račun.
- Prijava: `POST /api/auth/login` → JWT token; telemetrija: `GET /api/plugins/telemetry/{entityType}/{entityId}/values/timeseries?keys=...`
  ([REST API](https://thingsboard.io/docs/reference/rest-api/)).
- Odlukom [D-014](../../PROJEKT/upravljanje/odluke.md#d-014-odluke-donosi-thingsboard-varijanta-b) analitika (ulasci,
  izlasci, trajanje, cijena, slobodna mjesta) nalazi se na assetu `Garage` (`entityType` = `ASSET`), a ne na uređaju
  `Garage-Edge`. Simulacija iznad je kod varijante A i šalje podatke na `Garage-Edge`.
- Koji uređaji i telemetrijski ključevi postoje: [entiteti-i-alarmi.md](../../PROJEKT/sustav/entiteti-i-alarmi.md);
  što prikazuje analitički dashboard: [thingsboard/dashboards](../thingsboard/dashboards).

## Tvoji zadaci

- [ ] odabrati tehnologiju (npr. Flutter ili React Native) i ovdje opisati kako se projekt otvara i pokreće
- [ ] dizajn ekrana i dohvat podataka (7.12. – 20.12.2026., nakon međuispita)
- [ ] prva verzija s ključnim brojkama do KT6 (11. 1. 2027.), nakon KT7 (17. 1. 2027.) samo popravci
- [ ] izvrsna verzija (APK) u [izvrsne-verzije](../izvrsne-verzije) na kraju projekta
