# Zeus Lab telepítése a TK gépeire (lépésről lépésre)

Ez a leírás a 08-as ütemterv 2.7-es (telepítés) és 2.8-as (sandbox) lépéséhez tartozik. Minden lépés a saját
felhasználóddal fut, **sudo nélkül**, csak Dockerrel. A gépek címei szándékosan nincsenek itt (a repó
nyilvános): a `<faramir>`, `<orc>` és `<elrond>` helyére a belső dokumentációs oldalon (css-tk-mkdocs,
reference / machines) szereplő címet írd. Címek, jelszavak és kulcsok **csak** a gépeken lévő
`~/zeus/secrets/` mappába kerülnek, gitbe soha.

Ha még nincs fiókod a gépeken, de Portainerben eléred őket, a [PORTAINER_HU.md](PORTAINER_HU.md) ugyanezt
telepíti fiók és SSH nélkül.

## 0. Mi hova kerül

| Gép | Mi fut rajta | Port | Ki éri el |
|---|---|---|---|
| Faramir | Zeus Lab oldalak és API (Caddy bejelentkezéssel), worker, modell-gateway, szakirodalmi HTTP cache | 8100 (felület), 8200 (gateway), 15100 (cache) | 8100 és 8200: VPN-ről is; 15100: csak a gépteremből |
| Orc | Postgres 16 (trace store és job tábla), az adatok a RAID-en | 15432 | csak a gépteremből (Faramir) |
| Elrond | Gena sandboxa: a gateway-t és a cache-t használja saját tokennel | - | - |

Miért ezek a portok: VPN-ről csak a 8000-15000 tartomány érhető el (gépleírás, „General”). A felület és a
gateway ezen belül van, a Postgres és a cache kívül, így ezeket csak a gépterem gépei látják.

Faramir „eldobható” gép: semmi tartós nem él csak ott. Az adatbázis Orcon van, a run mappák mentése is
Orcra megy (9. lépés).

## 1. Felmérés (egyszer)

A saját gépeden, VPN-en:

```bash
ssh balint@<faramir> 'bash -s' < ~/zeus_survey.sh > ~/zeus_survey_faramir.txt
ssh balint@<orc>     'bash -s' < ~/zeus_survey.sh > ~/zeus_survey_orc.txt
ssh balint@<elrond>  'bash -s' < ~/zeus_survey.sh > ~/zeus_survey_elrond.txt
```

A script csak olvas. Ebből derül ki a szabad lemez, a magok száma, a Docker és a foglalt portok. Ha
valamelyik port (8100, 8200, 15100, 15432) foglalt, a `compose.env`-ben és a `db.env`-ben másikat adj meg.

## 2. Orc: az adatbázis

```bash
ssh balint@<orc>
git clone -b balint-integration https://github.com/TK-Computational-Social-Science/css-tk-zeus.git ~/zeus/src
mkdir -p ~/zeus/secrets && chmod 700 ~/zeus/secrets
cp ~/zeus/src/deploy/env/db.env.example ~/zeus/secrets/db.env
```

Töltsd ki a `~/zeus/secrets/db.env`-et (`nano ~/zeus/secrets/db.env`):

- `UID=` és `GID=`: az `id -u` és az `id -g` kimenete.
- `ZEUS_DB_HOME=`: egy mappa a RAID-en, ahová írni tudsz (a felmérés `df` része mutatja, hol van a RAID).
  Ha nincs írható helyed a RAID-en, egyelőre maradhat `/home/balint/zeus-db`.
- `ZEUS_DB_PASSWORD=`: egy hosszú véletlen jelszó, pl. ennek a kimenete:
  `python3 -c 'import secrets; print(secrets.token_hex(24))'`. Jegyezd fel, a 4. lépésben kell.

Indítás és ellenőrzés:

```bash
mkdir -p "$(grep ^ZEUS_DB_HOME ~/zeus/secrets/db.env | cut -d= -f2)/pgdata"
cd ~/zeus/src
docker compose -f deploy/orc/docker-compose.yml --env-file ~/zeus/secrets/db.env up -d
docker compose -f deploy/orc/docker-compose.yml --env-file ~/zeus/secrets/db.env ps     # STATUS: healthy
```

Ha az intézet meglévő Postgrese tud adni egy adatbázist, ez a lépés kimarad, és annak a címét írod a
4. lépésben a `platform.env`-be.

## 3. Faramir: a kód és az image

```bash
ssh balint@<faramir>
git clone -b balint-integration https://github.com/TK-Computational-Social-Science/css-tk-zeus.git ~/zeus/src
mkdir -p ~/zeus/secrets ~/zeus/runs ~/zeus/cache/home ~/zeus/cache/llm ~/zeus/cache/http \
         ~/zeus/cache/caddy/data ~/zeus/cache/caddy/config
chmod 700 ~/zeus/secrets
cd ~/zeus/src
docker build -f deploy/Dockerfile -t zeus-lab:$(git rev-parse --short HEAD) .
```

A mappákat **a compose indítása előtt** hozd létre: ha a Docker hozza létre őket, root lesz a tulajdonos, és
sudo nélkül nem tudod javítani. Az image címkéje a commit rövid azonosítója: egy újabb push nem változtat meg
egy futó rendszert, csak ha új image-et építesz és átállsz rá (10. lépés).

## 4. Faramir: a titkos fájlok

```bash
cd ~/zeus/src/deploy/env
for f in compose platform gateway cache; do cp $f.env.example ~/zeus/secrets/$f.env; done
cp gateway.yaml.example ~/zeus/secrets/gateway.yaml
cp httpcache.yaml.example ~/zeus/secrets/httpcache.yaml
chmod 600 ~/zeus/secrets/*
```

Mit írj bele:

- `compose.env`: `ZEUS_RELEASE=` a 3. lépés címkéje (`git -C ~/zeus/src rev-parse --short HEAD`),
  `UID=` és `GID=` (`id -u`, `id -g`). A `ZEUS_UI_HASH` az 7. lépésben jön.
- `platform.env`: a `ZEUS_LAB_DB` sorban a `<orc>` helyére Orc címe. A `BIFROST_VIRTUAL_KEY` és a
  `ZEUS_SCORER_KEY` a 6. lépésben jön.
- `.pgpass` (új fájl, az adatbázis jelszava csak itt van):

  ```bash
  echo '<orc>:15432:zeus_lab:zeus:<a 2. lépés jelszava>' > ~/zeus/secrets/.pgpass
  chmod 600 ~/zeus/secrets/.pgpass
  ```

- `gateway.env`: **az egyetlen hely, ahol szolgáltatói kulcs van.** `BIFROST_BASE_URL` (a Bifrost címe a
  belső dokumentációból, `/v1`-gyel a végén), `BIFROST_VIRTUAL_KEY` (a saját Bifrost virtuális kulcsod),
  ha van scorer szolgáltatás, `ZEUS_SCORER_URL` és `ZEUS_SCORER_KEY`. Az OpenAI, Anthropic és Gemini
  kulcs csak akkor kell, ha ilyen modellt is használtok.
- `cache.env`: a Semantic Scholar, OpenAlex és CORE kulcs, ha van, és a Crossrefhez egy e-mail cím
  (`CROSSREF_MAILTO`). Üresen is működik, csak lassabb rate limittel.

## 5. Faramir: a táblák

```bash
cd ~/zeus/src
alias zc='docker compose -f deploy/docker-compose.yml --env-file ~/zeus/secrets/compose.env'
zc run --rm lab zeus-lab init
```

Ha itt kapcsolódási hibát kapsz: Orcon fut-e a konténer (2. lépés), jó-e a cím a `platform.env`-ben és a
`.pgpass`-ban, és azonos-e a jelszó a `db.env`-ben lévővel.

## 6. Faramir: gateway tokenek

A tokent a parancs **csak egyszer** írja ki; az adatbázisban csak a lenyomata marad.

```bash
zc run --rm lab zeus-lab token create worker --kind service      # a platform saját futásainak
zc run --rm lab zeus-lab token create balint --kind person       # neked, a laptopodról futtatott zeus-runhoz
zc run --rm lab zeus-lab token list
```

A `worker` tokent írd a `platform.env`-be a `BIFROST_VIRTUAL_KEY=` és a `ZEUS_SCORER_KEY=` után. A sajátodat
a laptopod `.env`-jébe: `BIFROST_BASE_URL=http://<faramir>:8200/bifrost/v1` és
`BIFROST_VIRTUAL_KEY=<a token>`. Így a laptopos futásaid is a gateway-en mennek át, és látszanak a
felületen. Visszavonás: `zc run --rm lab zeus-lab token revoke <név>`.

## 7. Faramir: bejelentkezés a felületre

```bash
docker run --rm -it caddy:2 caddy hash-password
```

Kétszer beírod a jelszót (nem kerül a shell historyba), a kapott `$2a$...` kezdetű sort **egyszeres
idézőjelek között** írd a `compose.env`-be: `ZEUS_UI_HASH='$2a$14$...'`. Idézőjel nélkül a compose a `$`
jeleket változónak nézi. A felhasználónév a `ZEUS_UI_USER` (alapból `zeus`).

## 8. Faramir: indítás és ellenőrzés

```bash
zc up -d
zc ps                                                     # mind az öt szolgáltatás: running
curl -s -o /dev/null -w '%{http_code}\n' http://localhost:8100/           # 401: kéri a jelszót
curl -s -u zeus http://localhost:8100/api/health                          # jelszót kér, utána az adatbázis típusa és a runok száma
curl -s http://localhost:15100/health                                     # a cache
curl -s -H 'Authorization: Bearer <a balint token>' http://localhost:8200/v1/models   # a gateway modelljei
```

A laptopodról, VPN-en: böngészőben `http://<faramir>:8100`. Első próbának a Launch oldalon indíts egy
futást az alapértelmezett mock konfigurációval (`examples/zeus_mock.yaml`): ez modellhívás nélkül végigmegy
az elemzésig. Utána egy valódi konfigurációval: a hívások a Calls oldalon és a gateway sorai között is
megjelennek.

Naplók: `zc logs -f worker` (vagy `lab`, `gateway`, `httpcache`, `caddy`). Leállítás: `zc down` (az adatok
megmaradnak).

## 9. Mentések (crontab, sudo nélkül)

**Adatbázis, Orcon** (`crontab -e`):

```
15 2 * * *  $HOME/zeus/src/deploy/backup.sh db >> $HOME/zeus-db/backups/backup.log 2>&1
```

Ez minden éjjel `pg_dump`-ot készít a konténerből a `~/zeus-db/backups/` mappába, és 14 napig tartja meg.
Visszaállítás egy mentésből:

```bash
docker exec -i zeus-db pg_restore -U zeus -d zeus_lab --clean --if-exists < ~/zeus-db/backups/zeus_lab-<dátum>.dump
```

**Run mappák, Faramirról Orcra.** Ehhez egyszer SSH kulcs kell Faramir és Orc között (a jelszót csak ennél az
egy lépésnél kéri, te írod be a terminálba):

```bash
ssh balint@<faramir>
ssh-keygen -t ed25519            # Enter, Enter (jelmondat nélkül, hogy a cron tudja használni)
ssh-copy-id balint@<orc>
ssh balint@<orc> mkdir -p zeus-db/runs
echo 'BACKUP_TARGET=balint@<orc>:zeus-db/runs/' > ~/zeus/secrets/backup.env
```

Majd Faramiron `crontab -e`:

```
45 2 * * *  $HOME/zeus/src/deploy/backup.sh runs >> $HOME/zeus/backups.log 2>&1
```

A mentés nem töröl: amit Faramiron törölsz, az Orcon megmarad.

## 10. Új verzió és visszaállás

```bash
cd ~/zeus/src && git pull
docker build -f deploy/Dockerfile -t zeus-lab:$(git rev-parse --short HEAD) .
zc run --rm lab zeus-lab init          # új táblák, ha vannak (a meglévőket nem bántja)
# a compose.env-ben: ZEUS_RELEASE=<az új címke>
zc up -d
```

Ha baj van: a `ZEUS_RELEASE`-t vissza a régi címkére, és újra `zc up -d`. A régi image addig megmarad, amíg
`docker image rm`-mel ki nem törlöd.

**Második (dev) példány** ugyanazon a gépen: másold a `~/zeus/secrets` mappát `~/zeus-dev/secrets`-be, és
abban a `compose.env`-ben állítsd át: `COMPOSE_PROJECT_NAME=zeus-dev`, `ZEUS_HOME=/home/balint/zeus-dev`,
`ZEUS_UI_PORT=8101`, `ZEUS_GATEWAY_PORT=8201`, `ZEUS_CACHE_PORT=15101`. Saját adatbázist kap:
`docker exec zeus-db createdb -U zeus zeus_lab_dev` Orcon, és a dev `platform.env`-ben a `ZEUS_LAB_DB`
végén `zeus_lab_dev` legyen (a `.pgpass` sorában is). Indítás:
`docker compose -f deploy/docker-compose.yml --env-file ~/zeus-dev/secrets/compose.env up -d`.

## 11. Gena sandboxa Elrondon (2.8)

Faramiron készíts neki egy sandbox tokent napi kerettel:

```bash
zc run --rm lab zeus-lab token create gena --kind sandbox --daily-cap 3000
```

A sandbox token a `sandbox` sorba kerül: a platform futásai elsőbbséget kapnak, és egy modell párhuzamos
helyeinek legfeljebb a felét (`gateway.yaml`: `sandbox_share`) foglalhatja. Ha a napi keretet eléri, a
gateway 429-et ad másnapig.

Gena Elrondon ezt állítja be (a saját `.env`-jében):

```bash
BIFROST_BASE_URL=http://<faramir>:8200/bifrost/v1   # a zeus kód és minden, ami a models.yaml-t használja
BIFROST_VIRTUAL_KEY=<a gena token>
OPENAI_BASE_URL=http://<faramir>:8200/v1            # OpenAI SDK-s kód; a modell neve a models.yaml-ból (pl. tk-mistral)
OPENAI_API_KEY=<a gena token>
ZEUS_HTTP_CACHE=http://<faramir>:15100              # szakirodalmi API-k a cache-en át (Elrond a gépteremben van)
```

Így Gena ügynökei soha nem látnak szolgáltatói kulcsot, minden hívásuk megjelenik a felületen (a token neve
szerint szűrhető), és nem tudják kiéheztetni a platform futásait.

Amit a sandbox még kap:

- **Az eredmények csak olvasható másolata**: a 9. lépés run mentése Orcon van; Gena innen másolhat
  (`rsync -a balint@<orc>:zeus-db/runs/ ~/zeus-runs-ro/`), vagy ha kell, kap egy saját olvasási jogú
  Postgres felhasználót.
- **Piszkozat evidence mappa**: `~/zeus-sandbox/evidence-draft/` Elrondon. Ami innen a platformra kerül,
  azt egy ember nézi át és importálja (`zeus-lab import`); a sandbox közvetlenül nem ír a platform
  adatbázisába.

## Ha valami nem megy

- `permission denied` egy mappára: a Docker hozta létre rootként. Nevezd át (`mv ~/zeus/x ~/zeus/x.old`),
  hozd létre magad, és indítsd újra.
- A felület nem érhető el VPN-ről, de Faramiron a `curl` működik: a port nincs a 8000-15000 tartományban,
  vagy más használja (felmérés).
- A gateway 502-t ad: rossz a `BIFROST_BASE_URL` vagy a kulcs a `gateway.env`-ben; `zc logs gateway`.
- Egy futás hívásai nem jelennek meg a gateway alatt: a worker `platform.env`-jében nincs token, vagy a
  konfiguráció nem `bifrost`/`tk-*` modellt használ. A közvetlen OpenAI/Anthropic modellekhez a worker
  konténer nem kap kulcsot (a kulcsok csak a gateway-nél vannak), ezért a platformon egyelőre a TK modellek
  (Bifrost) és a scorer futnak; a kereskedelmi modellek gateway-en át vezetése a következő bővítés.
