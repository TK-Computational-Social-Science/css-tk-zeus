# Zeus Lab telepítése Portainerrel (felhasználói fiók nélkül)

Ez az út akkor kell, ha a gépeken még nincs saját fiókod: Orcot és Faramirt Portainerben kezelitek, és a
Portainer a stacket egyenesen a GitHubról, a `balint-integration` ágról telepíti. Nem kell hozzá SSH, sudo vagy
mappa a gépeken. Ha később lesz fiókod, a [INSTALL_HU.md](INSTALL_HU.md) a parancssoros út, és ugyanazt
telepíti.

A gépek címei szándékosan nincsenek itt (a repó nyilvános). A `<orc>` és `<faramir>` helyére a belső
gépleírásban szereplő címet írd. Jelszavak és kulcsok **csak** a Portainerben, a stack változói között
vannak. Aki a Portainerben látja a stacket, az a változókat is látja.

## 0. Mi hova kerül

| Portainer környezet | Stack | Fájl a repóban | Port | Ki éri el |
|---|---|---|---|---|
| Orc | `zeus-db` | `deploy/portainer/orc.yml` | 14432 | a TK gépek (VPN-ről is elérhető, de jelszó kell) |
| Faramir | `zeus-lab` | `deploy/portainer/faramir.yml` | 8100 felület, 8200 gateway, 15100 cache | 8100 és 8200 VPN-ről is, 15100 csak a gépteremből |

VPN-ről csak a 8000-15000 portok érhetők el: a felület és a gateway ezen belül van, a cache
kívül. A gépek közt, ha más switchen vannak, szintén csak a 8000-15000 portok mennek át (Faramirról Orc 15432-es
portja timeoutolt), ezért az adatbázis a 14432-es porton van. A belső gépleírás címei elavultak lehetnek: a pontos címet
a Portainer Home oldala mutatja (az agentek címe), vagy a rendszergazda tudja.
Az adatok named volume-okban vannak (Orcon `zeus-pgdata` és `zeus-pgbackups`, Faramiron `zeus-runs`
és `zeus-cache`).

## 1. Előkészítés a saját gépeden

Négy értéket kell előre elkészíteni. Mindet egy jelszókezelőbe vagy biztonságos jegyzetbe tedd, chatbe
ne.

```bash
python3 -c 'import secrets; print(secrets.token_hex(24))'    # 1) az adatbázis jelszava
python3 -c 'import secrets; print(secrets.token_hex(24))'    # 2) a worker gateway-tokenje
zeus-lab hash-password                                        # 3) a felület jelszavának hash-e
zeus-lab secret-key                                           # 4) ezzel titkosítja a Models oldalon megadott API kulcsokat
```

A harmadikhoz a saját venv-edben kell lennie a `zeus-lab` parancsnak (`pip install -e platform`). Kétszer
kéri a jelszót, és egy `pbkdf2:...` kezdetű sort ír ki: ez megy a Portainerbe, a jelszó maga nem. A hash-ben
nincs `$`, úgyhogy idézőjel nélkül beírható.

## 2. Orc: az adatbázis stack

Portainerben: válaszd az **Orc** környezetet, majd **Stacks → + Add stack**.

1. **Name:** `zeus-db`
2. **Build method:** Repository
3. **Repository URL:** `https://github.com/TK-Computational-Social-Science/css-tk-zeus`
4. **Repository reference:** `refs/heads/balint-integration`
5. **Compose path:** `deploy/portainer/orc.yml`
6. Authentication: ki (a repó nyilvános)
7. **Environment variables → Add an environment variable:** `ZEUS_DB_PASSWORD` = az 1. lépés első értéke
8. **Deploy the stack**

Ellenőrzés: **Containers** alatt a `zeus-db` állapota *healthy*, és fut egy `zeus-db-backup-1` is. Ez
induláskor, majd 24 óránként `pg_dump`-ot készít, és 14 napig megtartja.

Kérdezd meg a rendszergazdát, hogy Orcon a Docker volume-ok a RAID-en vannak-e. Ha nem, mondja meg, melyik
mappát használd helyettük.

## 3. Faramir: a Zeus Lab stack

Portainerben: a **Faramir** környezet, majd **Stacks → + Add stack**.

1. **Name:** `zeus-lab`
2. **Build method:** Repository; az URL és a reference ugyanaz, mint fent
3. **Compose path:** `deploy/portainer/faramir.yml`
4. **Environment variables** (az **Advanced mode** gombbal egyben is beillesztheted):

   ```
   ZEUS_LAB_DB=postgresql+psycopg://zeus:<az adatbázis jelszava>@<orc>:14432/zeus_lab
   ZEUS_WORKER_TOKEN=<az 1. lépés második értéke>
   ZEUS_UI_USER=zeus
   ZEUS_UI_PASSWORD_HASH=<a pbkdf2:... sor>
   ZEUS_LAB_SECRET_KEY=<a zeus-lab secret-key kimenete>
   BIFROST_BASE_URL=<a Bifrost címe a belső dokumentációból, /v1-gyel a végén>
   BIFROST_VIRTUAL_KEY=<a saját Bifrost virtuális kulcsod>
   ```

   Nem kötelező: `ZEUS_SCORER_URL`, `ZEUS_SCORER_KEY` (ha fut a scorer szolgáltatás), `GENAI4SCI_BASE_URL`
   és `GENAI4SCI_API_KEY` (GenAI4Science), `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, `S2_API_KEY`,
   `OPENALEX_API_KEY`, `CORE_API_KEY`, `CROSSREF_MAILTO` (a szakirodalmi cache-nek), illetve
   `ZEUS_UI_PORT`, `ZEUS_GATEWAY_PORT`, `ZEUS_CACHE_PORT`, ha az alapportok foglaltak.
5. **Deploy the stack.** Image-et nem kell építeni, mert a TK Portainer-agentjein keresztül az építés nem
   megy. Helyette a `setup` konténer letölti a kódot a GitHubról, és telepíti egy volume-ba. Ez az első
   alkalommal 2-4 percig tart, utána `Exited (0)` állapotban marad, és ez így rendben van.

Ellenőrzés: **Containers** alatt a `setup` kilépett (0), és négy konténer fut: `lab` (*healthy*), `worker`, `gateway` és `httpcache`.
A `lab` naplójának elején ez a két sor áll: `tables ready in ...` és `token worker (service): created`.

A laptopodon, VPN-en: böngészőben `http://<faramir>:8100`, felhasználó `zeus`, és a jelszavad. Első
próbának a **Launch** oldalon indítsd el az alapértelmezett mock konfigurációt. Ez modellhívás nélkül
végigmegy az elemzésig, és a **Jobs** oldalon `done` lesz.

## 4. Saját végpontok és API kulcsok: a Models oldal

A felület **Models** oldalán bárki felvehet egy OpenAI-kompatibilis végpontot (név, cím `/v1`-gyel a végén,
hogyan megy a kulcs: `bearer`, `x-bf-vk` vagy `x-api-key`, és maga a kulcs), majd modellneveket rajta. A kulcs
titkosítva kerül az adatbázisba (a `ZEUS_LAB_SECRET_KEY`-jel), és az oldal soha többé nem mutatja meg, csak
az utolsó négy karakterét. A gateway néhány másodpercen belül használja, egy futás konfigurációjában pedig
a megadott névvel (`generators: [elte-llama-70b]`) vagy `<végpont>:<modell id>` alakban hivatkozhatsz rá.
A GenAI4Science modelljei (`sci-glm` = GLM 5.3, `sci-qwen`, `sci-gemma`, `sci-gpt-oss`, `sci-mistral`)
és a TK modelljei (`tk-*`, Bifrost) eleve ott vannak, nekik csak a stack változói kellenek.

## 5. További tokenek (a konténer konzoljából)

**Containers → `zeus-lab-lab-1` → Console** (>_), `/bin/sh`, **Connect**:

```sh
zeus-lab token create balint --kind person                   # neked, a laptopos futásokhoz
zeus-lab token create gena --kind sandbox --daily-cap 3000    # Gena sandboxa (6. lépés)
zeus-lab token list
zeus-lab token revoke <név>                                   # visszavonás
```

A tokent a parancs csak egyszer írja ki. A laptopod `.env`-jébe ez kerül:
`ZEUS_GATEWAY_URL=http://<faramir>:8200` és `ZEUS_GATEWAY_TOKEN=<a token>`. Így a laptopos
futásaid is a gateway-en mennek át, és látszanak a felületen.

## 6. Gena sandboxa Elrondon

Gena a saját környezetében (Elrondon) ezt állítja be:

```bash
ZEUS_GATEWAY_URL=http://<faramir>:8200               # a zeus kód: minden szolgáltató a gateway-en át
ZEUS_GATEWAY_TOKEN=<a gena token>
BIFROST_BASE_URL=http://<faramir>:8200/bifrost/v1   # más, Bifrostra írt kód
BIFROST_VIRTUAL_KEY=<a gena token>
OPENAI_BASE_URL=http://<faramir>:8200/v1        # OpenAI SDK-s kód; modellnév a models.yaml-ból, pl. tk-mistral
OPENAI_API_KEY=<a gena token>
ZEUS_HTTP_CACHE=http://<faramir>:15100          # Elrond a gépteremben van, eléri
```

A sandbox token a leglassabb sorba kerül, egy modell párhuzamos helyeinek legfeljebb a felét foglalhatja, és a
napi keret után a gateway másnapig 429-et ad. Gena nem lát szolgáltatói kulcsot, és minden hívása megjelenik
a felületen. Hogy a Docker-konténerek rootként futnak, és ez Elrondon mit jelent, azt a rendszergazdával kell
rendezni, nem ennek a stacknek a dolga.

## 7. Frissítés

Új commit után a balint-integrationön: **Stacks → zeus-lab → Pull and redeploy**. A `setup` minden
telepítéskor újra letölti a kódot, a többi konténer utána újraindul. Ha egy adott verziót akarsz rögzíteni,
add meg a `ZEUS_REF` változót (egy commit azonosítóját vagy egy taget). Alapból a `balint-integration`
ág legfrissebb állapotát telepíti.

## 8. Mentések és visszaállítás

- **Adatbázis**: Orcon a `zeus-db-backup-1` konténer naponta ment a `zeus-pgbackups` volume-ba. A
  visszaállítás a `zeus-db` konténer konzoljából:
  `pg_restore -U zeus -d zeus_lab --clean --if-exists /backups/zeus_lab-<dátum>.dump`
- **Run mappák**: Faramiron a `zeus-runs` volume-ban vannak. Ennek a mentése Orcra még nincs megoldva:
  ehhez fiók vagy egy közös tárhely kell, ezt a fiókok után rakjuk össze. Addig a run mappák csak Faramiron
  vannak meg, de az adatbázisban minden futás, hívás és fájllenyomat benne van.

## Ha valami nem megy

- A `lab` újraindul, a naplóban kapcsolódási hiba van: rossz a cím vagy a jelszó a `ZEUS_LAB_DB`-ben, vagy
  az Orc stack nem fut. A jelszóban csak betű és szám legyen, mert más karakter elronthatja az URL-t.
- `401` a felületen: a felhasználónév a `ZEUS_UI_USER`, a jelszó az, amiből a hash-t készítetted.
- A gateway 502-t ad: rossz a `BIFROST_BASE_URL` vagy a `BIFROST_VIRTUAL_KEY` (**Containers → gateway →
  Logs**).
- VPN-ről nem érhető el, de a konténer fut: a port nincs a 8000-15000 tartományban, vagy foglalt (a
  **Containers** lista mutatja a publikált portokat).
