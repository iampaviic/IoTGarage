# 3D sklop cijele makete

Cijela maketa u 3D-u: baza s oznakama, zidovi, most sa 6 HC-SR04 senzora i LED trakom, rampe sa SG90
servima, mostovi kamera s USB kamerama, ESP32 čvorovi, tipkala, Jetson Orin Nano, napajanje i autići
1:24 s pločicama. Isprintani dijelovi (narančasto) su isti `.scad` dijelovi iz [3d/](..). Sklop ih samo
postavlja na mjesto, pa se svaka promjena dijela odmah vidi i u sklopu.

Scena: auto čeka na ulazu (rampa zatvorena), auto izlazi kroz otvorenu izlaznu rampu, mjesta P02 i P05 su
zauzeta. Na LED traci uz rub mosta svijetli po jedna ledica na sredini svakog mjesta: crvena za zauzeto, zelena za
slobodno.

![pregled](slike/sklop_pregled.png)

| | |
|---|---|
| ![ulaz](slike/sklop_ulaz.png) ulaz: auto čeka na zaustavnoj crti, rampa zatvorena | ![izlaz](slike/sklop_izlaz.png) izlaz: rampa otvorena, auto na graničniku |
| ![senzori](slike/sklop_senzori.png) most sa senzorima mjesta i LED traka (zauzeto = crvena ledica) | ![kamera](slike/sklop_kamera.png) kamera na nagibnoj pločici, M3 vijak kao os |
| ![pogled iz ulazne kamere](slike/pogled_kamere_ulaz.png) **pogled iz ulazne kamere** | ![pogled iz izlazne kamere](slike/pogled_kamere_izlaz.png) **pogled iz izlazne kamere** |
| ![tlocrt](slike/sklop_tlocrt.png) tlocrt | ![bez zidova](slike/sklop_bez_zidova.png) bez zidova, sa sjeverozapada |

## Kako otvoriti

- U pregledniku, bez instalacije: [sklop_makete.stl](sklop_makete.stl). GitHub i GitLab STL prikazuju kao
  jednobojni 3D model koji se može okretati.
- U boji: [sklop_makete.glb](sklop_makete.glb) u Windows 3D Vieweru, Blenderu ili na
  <https://gltf-viewer.donmccurdy.com> (povuci datoteku u prozor).
- Za mijenjanje: `sklop_makete.scad` u [OpenSCAD-u](https://openscad.org) (F5 = brzi pregled u boji).

## Parametri (vrh `sklop_makete.scad`)

| parametar | zadano | značenje |
|---|---|---|
| `car_scale` | 24 | mjerilo autića, isto kao `alati/tlocrt.py --scale` |
| `spots` | 6 | broj mjesta (`tlocrt.py --spots`) |
| `occupied` | `[2, 5]` | zauzeta mjesta (autić + crvena ledica na traci) |
| `exit_open` | `true` | izlazna rampa otvorena |
| `show_walls`, `show_cars` | `true` | prikaz zidova i autića |

Raspored se računa istim formulama kao u `alati/tlocrt.py`, pa se 3D model, tlocrt 1:1 i kalkulator kamere uvijek
slažu (za 1:24 i 6 mjesta baza je 688 × 821 mm). OpenSCAD u konzoli ispisuje dimenzije baze i položaj kamere.

## Izvoz slika i 3D datoteka

```bash
python izvoz.py            # sve: slike/*.png + sklop_makete.stl + sklop_makete.glb (~1,5 min)
python izvoz.py --slike    # samo slike (~20 s)
python izvoz.py --3d       # samo STL i GLB
```

Potrebni su samo OpenSCAD (2021.01 ili noviji) i Python, bez dodatnih paketa. STL i GLB nastaju tako da se svaka
grupa boja (tablica `BOJE` u `komponente.scad`) izrenderira zasebno (`-D grupa=...`) i zatim se sve spoji.

| datoteka | sadržaj |
|---|---|
| `sklop_makete.scad` | cijela maketa: raspored, postavljanje dijelova, scena |
| `komponente.scad` | pojednostavljeni modeli kupljenih komponenti (mjere iz tablica proizvođača); otvoren sam za sebe prikazuje katalog ispod |
| `izvoz.py` | slike, STL i GLB |

![komponente](slike/komponente.png)

## Što je sklop provjerio

Kamera 129 mm iznad poda i 200 mm iza crte rampe, s nagibom 24,4°, vidi pločicu auta na zaustavnoj crti preko ruke
rampe; isto pokazuje `alati/kamera_kalkulator.py --cam-behind 200 --cam-height 129 --plate-height 20`, a pogled iz
OpenSCAD-a je "zumiran" jer ima uži kut gledanja od prave kamere. Autić (~56 mm) prolazi ispod mosta senzora (113 mm)
i mosta kamere (prečka na 110 mm), a graničnik kotača drži pločicu točno na zaustavnoj crti.
