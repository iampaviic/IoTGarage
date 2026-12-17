# Model podataka

U odabranoj varijanti B ([D-014](../upravljanje/odluke.md#d-014-odluke-donosi-thingsboard-varijanta-b)) podatke
čuva ThingsBoard, na assetu `Garage` (ključevi u [komunikacijskom ugovoru](komunikacijski-ugovor.md#asset-garage)):

| podatak | gdje | oblik |
|---|---|---|
| aktivne sesije | atribut (server) `activeSessions` | JSON objekt: registracija → `sessionId`, `entryTime` (ms, UTC), `entryMode`, `entryConfidence` |
| završene sesije | telemetrija asseta pri izlasku | `sessionId`, `plate`, `durationMin`, `price`, `entryMode`, `exitMode` |
| odluke i ručne radnje | telemetrija asseta | `decision`, `decisionReason`, `direction`, `plate`, `confidence`, `manual`, `operator` |
| allow-lista | atribut `allowlist` | JSON niz registracija |
| postavke | atributi `policy`, `acceptThreshold`, `pricingProfile`, `totalSpots` | – |

Pravila koja je čuvala baza varijante A rule chain mora čuvati sam:
- **jedno vozilo može biti unutra samo jednom**: ulaz s registracijom koja je već u `activeSessions` → `DENIED ALREADY_INSIDE`;
- aktivna sesija se briše iz `activeSessions` samo pri izlasku ili ručnom zatvaranju;
- izmjene `activeSessions` idu jedna za drugom (rizik R-22).

Telemetrija starija od 30 dana briše se sama (`SQL_TTL_TS_TS_KEY_VALUE_TTL` u
`SOFTWARE/thingsboard/docker-compose.yml`), pa povijest sesija na dashboardu pokriva zadnjih 30 dana.

## Varijanta A: SQLite (referenca)

Kod varijante A ([varijanta-a.md](varijanta-a.md)) čuva sesije u SQLite bazi na edge računalu (`GARAGE_DB`,
zadano `data/garage.db`), shema u
[SOFTWARE/baza/parking_sessions/store.py](../../SOFTWARE/baza/parking_sessions/store.py) (verzija 1).
Sva vremena su tekst **UTC ISO 8601** (`2026-10-19T08:31:12Z`). Novac u **centima** (cijeli broj, bez grešaka
zaokruživanja).

```mermaid
erDiagram
  sessions {
    TEXT id PK "S-20261019-083112-4F2A"
    TEXT plate "ZG1234AB (normalizirano)"
    TEXT status "ACTIVE | CLOSED | CANCELLED"
    TEXT entry_time
    TEXT exit_time
    INTEGER duration_s
    INTEGER price_cents
    TEXT currency "EUR"
    REAL entry_confidence
    REAL exit_confidence
    TEXT entry_mode "AUTO | MANUAL"
    TEXT exit_mode "AUTO | MANUAL"
    TEXT spot_id "P03 (koje je mjesto zauzeo)"
    TEXT note
  }
  allowed_plates {
    TEXT plate PK
    TEXT label "samo izmišljeni opis"
    TEXT valid_from
    TEXT valid_until
  }
  events {
    INTEGER id PK
    TEXT ts
    TEXT type "DECISION_GRANTED, MANUAL_APPROVE_ENTRY, ALERT_GATE_NO_ACK, ..."
    TEXT plate
    TEXT session_id
    TEXT details "JSON"
  }
  sessions ||--o{ events : "session_id"
  allowed_plates ||--o{ sessions : "plate (ako je policy: allowlist)"
```

Pravila koja čuva baza:
- **jedno vozilo može biti unutra samo jednom**: djelomični jedinstveni indeks `ux_sessions_active_plate`
  na `plate WHERE status = 'ACTIVE'`
- aktivne sesije se nikad ne brišu (`purge` briše samo završene)
- WAL način: CLI može čitati dok servis piše

## Pravilo naplate

| trajanje | cijena (profil `real`) |
|---|---|
| 0 – 15:00 min | 0,00 € |
| 15:01 min – 1 h | 1,50 € |
| svaki daljnji započeti sat | +1,50 € |
| najviše po započetom danu (24 h) | 15,00 € |

Profil **`demo`**: vrijeme × 60 (1 minuta se naplaćuje kao 1 sat, prvih 15 s besplatno) – da se u demonstraciji
od par minuta vidi cijena. U varijanti B odabir je atribut `pricingProfile` asseta `Garage`, a cijenu računa TBEL
skripta u rule chainu; mora dati iste rezultate kao `pricing.py` na svim graničnim slučajevima iz testova.
U varijanti A odabir je `PRICING_PROFILE=demo|real`. Implementacija i testovi graničnih slučajeva:
[pricing.py](../../SOFTWARE/baza/parking_sessions/pricing.py), [test_sessions.py](../../SOFTWARE/baza/tests/test_sessions.py).

## API varijante A (servisne funkcije)

```python
from parking_sessions import SessionStore, PricingPolicy
store = SessionStore("data/garage.db", PricingPolicy.demo())
s = store.open_session("ZG1234AB", confidence=0.93)          # ActiveSessionExists ako je već unutra
store.find_active("ZG1234AB")                                  # aktivna sesija ili None
s = store.close_session(s.id, confidence=0.91)                 # trajanje + cijena
store.quote_cents(s.id)                                        # koliko bi koštalo sada
store.history(plate="ZG1234AB", since=..., limit=50)           # povijest
store.stats(since=...)                                         # broj, prosječno trajanje, prihod, ulasci po satu
store.allow("ZG1234AB", label="Testno vozilo 1"); store.is_allowed("ZG1234AB")
store.log_event("MANUAL_APPROVE_ENTRY", plate="ZG1234AB", operator="dezurni", note="...")
store.purge(older_than_days=30)                                # privatnost
```
