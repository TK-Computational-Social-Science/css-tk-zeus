"""Open-access full texts, shared by all steps. Port of R/fulltext.R.

CORE first, then the open copies Semantic Scholar and OpenAlex know of (PDFs) and Europe PMC.
Texts are cached in <output>/fulltext/ (one .txt per paper; .none marks papers where nothing could
be had, .core papers already asked of CORE, .db papers tried without PDFs).
"""
from __future__ import annotations

import os
import re
import tempfile
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
import requests

from . import core, openalex as oa, util
from .util import message

PARALLEL = 4
UA = "Mozilla/5.0 (X11; Linux x86_64) academic-literature-review (Python)"
FT_DIR = Path(os.environ.get("LIT_OUTPUT", "output")) / "fulltext"


def set_output(out) -> None:
    global FT_DIR
    FT_DIR = Path(out) / "fulltext"


def ft_file(pid: str, ext: str) -> Path:
    return FT_DIR / (re.sub(r"[^A-Za-z0-9._-]", "_", str(pid)) + ext)


def pdf_text(url: str) -> str | None:
    try:
        import fitz                       # PyMuPDF
    except ImportError:
        return None
    util.rate_gate("downloads")
    try:
        r = requests.get(url, headers={"User-Agent": UA}, timeout=45)
    except requests.RequestException:
        return None
    if r.status_code != 200 or len(r.content) < 1000 or not r.content.startswith(b"%PDF"):
        return None
    with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
        f.write(r.content)
        f.flush()
        try:
            with fitz.open(f.name) as doc:
                txt = "\n".join(p.get_text() for p in doc)
        except Exception:                   # noqa: BLE001
            return None
    return None if len(txt) < 3000 else txt


def europepmc_text(pmcid: str) -> str | None:
    m = re.search(r"PMC[0-9]+", pmcid or "")
    if not m:
        return None
    util.rate_gate("europepmc")
    try:
        r = requests.get(f"https://www.ebi.ac.uk/europepmc/webservices/rest/{m.group(0)}/fullTextXML",
                         headers={"User-Agent": UA}, timeout=45)
        x = ET.fromstring(r.content) if r.status_code == 200 else None
    except (requests.RequestException, ET.ParseError):
        return None
    if x is None:
        return None
    body = x.find(".//body")
    secs = body.findall("./sec") if body is not None else []
    if not secs:
        return None
    txt = "\n\n".join(((s.findtext("./title") or "") + "\n" + "".join(s.itertext())) for s in secs)
    return None if len(txt) < 3000 else txt


def sources(d: pd.DataFrame) -> dict:
    src = {r.paperId: dict(pdf=[r.pdf] if util.s(r.pdf) else [], pmcid=None) for r in d.itertuples()}
    dois = [x for x in d["doi"] if not util.na(x)]
    w = oa.oa_try(lambda: oa.lookup(dois, "doi,ids,locations"), []) if dois else []
    low = d["doi"].map(lambda x: util.s(x).lower())
    for x in w or []:
        for pid in d.loc[low == oa.norm_doi(x.get("doi") or ""), "paperId"]:
            pdfs = [l.get("pdf_url") for l in x.get("locations") or [] if l.get("pdf_url")]
            src[pid]["pdf"] = list(dict.fromkeys(src[pid]["pdf"] + pdfs))
            if (x.get("ids") or {}).get("pmcid"):
                src[pid]["pmcid"] = x["ids"]["pmcid"]
    return src


PUBLISHERS = re.compile(r"sagepub|tandfonline|wiley\.com|springer|elsevier|sciencedirect|jstor")


def get(d: pd.DataFrame, pdf: bool = True) -> pd.DataFrame:
    """Full texts for the papers in d: paperId, ft_source (CORE, Europe PMC, PDF or NA), ft_path."""
    FT_DIR.mkdir(parents=True, exist_ok=True)
    d = d.drop_duplicates("paperId")
    if util.offline():
        todo_core = d.iloc[0:0]
    else:
        todo_core = d[[not ft_file(p, ".txt").exists() and not ft_file(p, ".core").exists() and not util.na(x)
                       for p, x in zip(d["paperId"], d["doi"])]]
    if len(todo_core) and core.available():
        texts = core.fulltexts(list(todo_core["doi"]))
        for p, x in zip(todo_core["paperId"], todo_core["doi"]):
            t = texts.get(str(x).lower())
            if t:
                ft_file(p, ".txt").write_text("# source: CORE\n" + t + "\n", encoding="utf-8")
                ft_file(p, ".none").unlink(missing_ok=True)
            ft_file(p, ".core").touch()
        message(f"  CORE: full text for {len(texts)} of {len(todo_core)} papers asked")
    elif len(todo_core):
        message("  CORE skipped (no key in .core_key)")
    done = [ft_file(p, ".txt").exists() or ft_file(p, ".none").exists() or (not pdf and ft_file(p, ".db").exists())
            for p in d["paperId"]]
    todo = d[[not x for x in done]]
    message(f"  {'Europe PMC and PDF downloads' if pdf else 'Europe PMC'}: {sum(done)} papers have a text or were tried "
            f"before, {len(todo)} to try")
    if len(todo) and not util.offline():
        src = sources(todo)

        def one(pid):
            s, txt, how = src[pid], None, None
            if s["pmcid"]:
                txt, how = europepmc_text(s["pmcid"]), "Europe PMC"
            urls = sorted(s["pdf"], key=lambda u: bool(PUBLISHERS.search(u))) if pdf else []
            for u in urls[:5]:
                if txt is not None:
                    break
                txt, how = pdf_text(u), "PDF"
            if txt is None:
                ft_file(pid, ".none" if pdf else ".db").touch()
            else:
                ft_file(pid, ".txt").write_text(f"# source: {how}\n{txt}\n", encoding="utf-8")

        with ThreadPoolExecutor(PARALLEL) as ex:
            list(ex.map(one, todo["paperId"]))
    have = [ft_file(p, ".txt").exists() for p in d["paperId"]]
    how = [ft_file(p, ".txt").open(encoding="utf-8").readline().strip().replace("# source: ", "") if h else None
           for p, h in zip(d["paperId"], have)]
    message(f"  full text available for {sum(have)} of {len(d)} papers")
    return pd.DataFrame(dict(paperId=list(d["paperId"]), ft_source=how,
                             ft_path=[str(ft_file(p, ".txt")) if h else None for p, h in zip(d["paperId"], have)]))


def _lines(path) -> list[str]:
    lines = Path(path).read_text(encoding="utf-8", errors="replace").splitlines()[1:]
    return [l for l in lines if l.strip()]


def closing(path, max_chars: int = 14000) -> str:
    """Discussion, limitations, future research, conclusion: from the first such heading in the second half
    of the text to the references, shortened to about max_chars."""
    lines = _lines(path)
    n = len(lines)
    if not n:
        return ""
    ref = [i for i, l in enumerate(lines) if re.match(r"^\s*([0-9]+\.?\s*)?(references|bibliography|works cited|literature cited|notes)\s*$", l, re.I)
           and i + 1 > n * 0.5]
    if ref:
        lines = lines[:ref[0]]
        n = len(lines)
    head = re.compile(r"^\s*([0-9IVX]+(\.[0-9]+)*\.?\s*)?(general\s+)?(discussion|conclusions?|concluding remarks|limitations|"
                      r"future (research|directions|work)|implications)", re.I)
    h = [i for i, l in enumerate(lines) if head.match(l) and i + 1 > n * 0.4 and len(l.strip()) < 90]
    start = h[0] if h else max(0, int(n * 0.7) - 1)
    out = re.sub(r"[ \t]+", " ", "\n".join(lines[start:]))
    if len(out) > max_chars:
        out = out[:int(max_chars * 0.4)] + "\n[...]\n" + out[len(out) - int(max_chars * 0.6) - 1:]
    return out


def body(path, max_chars: int = 40000) -> str:
    """The body without references, shortened: the start and, from the first results heading on, the findings."""
    lines = _lines(path)
    n = len(lines)
    if not n:
        return ""
    ref = [i for i, l in enumerate(lines) if re.match(r"^\s*([0-9]+\.?\s*)?(references|bibliography|works cited|literature cited)\s*$", l, re.I)
           and i + 1 > n * 0.4]
    if ref:
        lines = lines[:ref[0]]
        n = len(lines)
    txt = lambda x: re.sub(r"[ \t]+", " ", "\n".join(x))         # noqa: E731
    if len(txt(lines)) <= max_chars:
        return txt(lines)
    h = [i for i, l in enumerate(lines) if re.match(r"^\s*([0-9IVX]+(\.[0-9]+)*\.?\s*)?(results?|findings|analys[ie]s|empirical results)\b", l, re.I)
         and n * 0.15 < i + 1 < n * 0.9 and len(l.strip()) < 80]
    frm = h[0] if h else max(0, int(n * 0.4) - 1)
    return txt(lines[:frm + 1])[:int(max_chars * 0.3)] + "\n[...]\n" + txt(lines[frm:])[:int(max_chars * 0.7)]


def group_by_size(n_chars, max_chars) -> list[int]:
    g, cur, tot = [], 1, 0
    for n in n_chars:
        if tot > 0 and tot + n > max_chars:
            cur, tot = cur + 1, 0
        g.append(cur)
        tot += n
    return g
