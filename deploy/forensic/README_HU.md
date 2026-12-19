# Forensic audit konténer (zeus-forensic) – telepítés lépésről lépésre

Ez a konténer futtatja a Forensic Metascience AI Toolkit determinisztikus statisztikai ellenőrzéseit
(GRIM, GRIMMER, statcheck, p-újraszámolás, CI-ellenőrzés) a `python -m zeus.audit` parancsnak. Nem hív
modellt, nem kell neki hálózat, kulcs vagy kötet. Részletek és licenc: `docs/audit/FORENSIC.md`.

## 1. A toolkit forrása

A toolkit nincs benne a repóban (licenc). Csomagold ki a zipet egy mappába a repón kívül, például:

```bash
mkdir -p ~/src && cd ~/src
unzip ~/Downloads/forensic-metascience-ai-toolkit-main.zip
# -> ~/src/forensic-metascience-ai-toolkit-main
```

(Ha a GitHub-repó elérhető, a mappa helyett git URL is megadható a 2. lépésben:
`--build-context toolkit=https://github.com/The-Metascience-Observatory/forensic-metascience-ai-toolkit.git#<commit>`.)

## 2. Az image építése

A repó gyökeréből (a balint-integration branchen):

```bash
docker build -f deploy/forensic/Dockerfile -t zeus-forensic \
  --build-context toolkit=$HOME/src/forensic-metascience-ai-toolkit-main .
```

Kb. 400 MB lesz (torch és docling nélkül). Próba:

```bash
echo '{"id": "x", "tool": "grim_check", "args": {"mean": 5.51, "n": 30, "decimals": 2, "data_type": "likert"}}' \
  | docker run --rm -i zeus-forensic
```

Két sort kell kiírnia: egy `meta` sort a toolkit verziójával, és egy eredményt `"severity": "suspicious"`-szal.

## 3. Egy futás auditja

```bash
cd python
python -m zeus.audit ../runs/<run> --plan          # mit ellenőrizne (nem fut, nem számít bele a limitbe)
ZEUS_FORENSIC_CMD="docker run --rm -i zeus-forensic" python -m zeus.audit ../runs/<run>
```

Az eredmény: `runs/<run>/audit/forensic.jsonl`, `audit/forensic_summary.json`, spanek a `spans.jsonl`-ben,
és a Zeus Lab run oldalán a „Forensic audit” szakasz (újraimportálás után).

Ha minden futás végén automatikusan menjen, a run settings YAML-be:

```yaml
audit: true
forensic_command: docker run --rm -i zeus-forensic
```

Ez nem változtatja meg a futás fingerprintjét, és ha a toolkit nem indul el, a futás nem áll le: a
manifestben az `audit.status` `failed` lesz, az okkal együtt.

## 4. Licenc, amire figyelni kell

- Csak nem kereskedelmi (TK-s kutatási) használat.
- Legfeljebb 500 „cikk” írásos engedély nélkül. A Zeus minden auditált szöveget és minden futás
  számeredményeit egy-egy cikknek számolja egy naplóban (`~/.zeus/forensic_ledger.json`, vagy amit a
  `ZEUS_FORENSIC_LEDGER` megad). Csapatszinten érdemes egy közös naplót használni (pl. a platform
  gépén). 400 fölött figyelmeztet, 500 fölött megtagadja a futást, amíg a `ZEUS_FORENSIC_PERMISSION`
  nincs beállítva (az engedély hivatkozására).
- Ha az audit eredménye bármilyen nyilvános munkába bekerül (cikk, előadás, poszt), hivatkozni kell
  rá: a pontos szöveg a summary `credit` mezőjében és a run oldalon van.
