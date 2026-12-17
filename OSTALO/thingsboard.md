## ThingsBoard CE (Community Edition)

Za pokretanje instance ThingsBoard CE, preporučuje se instalirati platformu Docker kao što navodi i dokumentacija.

> Docker je platforma otvorenog koda za razvoj, isporuku i izvođenje aplikacija. Omogućuje pakiranje i pokretanje aplikacije u izoliranom okruženju koje se naziva kontejner. Kontejner je pokrenuta instanca Docker slike (engl. _Docker image_), dok je slika predložak koji sadrži aplikacijski kod i izvršno okruženje potrebno za njegovo ispravno izvođenje, uključujući biblioteke, sistemske alate, varijable okoline i sl. Time se aplikacija oslanja samo na sadržaj slike kontejnera, čime se postiže konzistentno izvođenje aplikacijskog koda te se olakšava skaliranje na različitim sustavima. [Docker Overview](https://docs.docker.com/get-started/docker-overview/)

Instalacija platforme Docker: [Install documentation](https://docs.docker.com/desktop/setup/install/), [Docker Desktop](https://www.docker.com/products/docker-desktop/)

Nakon instalacije Dockera, potrebno je [konfigurirati ThingsBoard CE](https://thingsboard.io/docs/installation/), odnosno napraviti `docker-compose.yaml`, inicijalizirati sheme u bazi podataka te pokrenuti platformu (Steps 1-3).
<br>

Nakon pokretanja instance, web sučelje sluša na http://localhost:8080/ te se je moguće prijaviti s administrativnim korisnikom:
|Email|Password|
|---|---|
| sysadmin@thingsboard.org | sysadmin |
<br>

Pomoću njega, potrebno je kreirati novi _tenant_ (tj. organizaciju/projekt):

> Left sidebar > Tenant > Add tenant > Enter title > Add

Te kreirajte _tenant_ administratora/e za taj projekt:

> Click on created tenant > Manage tenant admins > Add user > Enter email (can be random), use Activation method: Display activation link > activate the account

sysadmin@thingsboard.org je _system_ administrator koji upravlja cijelom platformom. On kreira _tenante_ i _tenant_ administratore, ali ne upravlja izravno uređajima, nadzornim pločama i sl. Zato se nadalje prijavljujte kao kreirani _tenant_ administrator koji vidi i upravlja svime vezano uz vaš kreirani projekt.
<br>

[Learn ThingsBoard in 10 Minutes](https://www.youtube.com/watch?v=GzBy2ke8wwc&list=PLZFJBGWrNYO9SC2gZl60qzt_hPoAg0xyN)