#!/usr/bin/env python3
"""The wiki of a map: pages that a model writes, and changes each time a paper comes in.

After Andrej Karpathy's note "LLM wiki" (https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f): the sources stay as they
are, the model keeps the pages, and the rules for the pages (wiki/SCHEMA.md) are part of the wiki and may grow with use.

    python3 wiki.py <map> build [--dream <folder>]   # the first version: plan the pages, write them from the map's records
    python3 wiki.py <map> take_in papers.json        # new papers: each one is read and changes every page it affects
    python3 wiki.py <map> ask "a question"           # index, pages, searches, answer; the answer becomes a page and is linked
    python3 wiki.py <map> check                      # no model: dead links, pages nobody links to, uncited studies, long pages

papers.json is a list of {"title", "year", "doi", "venue", "authors", "abstract"}; "text" may name a file with the full text, and
{"ref": "E12"} names a study the map already has, which is then read again. What happens to one paper:

    read      in full where a text can be had, else from the abstract. Every finding needs a quote that stands in the text.
    look over the model sees the text once more beside its own notes and corrects them
    route     from the index and the closest statements of the wiki: which pages does this paper change, and how?
    change    page by page: exact sentences are replaced, never the whole page; a page takes its papers one after another
    second look   each changed sentence is compared with what the paper found; a wrong one is corrected or taken back

Nobody checks the pages by hand, so a script guards every change (see `apply`): the sentence to change must stand on the page, no study may
fall off the page, every study named must exist, every new number must be printed in the paper, and the change must name its source.
"""
import concurrent.futures as cf, json, re, sys
from collections import Counter, defaultdict
from datetime import date, datetime
from pathlib import Path

import numpy as np

import derive_structure as DS
import lit_search as LS
from map_records import numbers, printed, quoted, short as short_name, squash
from publish_map import mark_twins

try:
    from zeus import map_search, memory_map
except ImportError:                       # in a work folder the two files lie next to this one
    import map_search
    import memory_map

DV = DS.DV
LISTS = ("index.md", "log.md", "SCHEMA.md")
HOSTILITY = ("less", "more", "none", "mixed", "other")
DIRECTION = {"less": "reduces outcome", "more": "increases outcome", "none": "null", "mixed": "mixed/conditional", "other": "not applicable"}
DESIGN = ("survey experiment", "field experiment", "lab experiment", "natural or quasi-experiment", "panel survey", "cross-sectional survey",
          "cross-national comparison", "text or behavioural data", "measurement", "review or theory")
HOW = ("confirms", "adds", "limits", "contradicts", "corrects")
ROOM, SHORT = 60, 120                     # new words one paper may add to one page; words of "In short"
RULES = """# How this wiki is kept

- One page per question a reader would ask. Plain words, short paragraphs, at most about 900 words before the sources.
- A study is told once on a page, in one short sentence where it belongs. "In short" says what the studies show together, not one after the other.
- Every statement about the literature ends with the refs it rests on, like [E12]. No ref, no statement.
- When a new study disagrees with the page, the page says so and gives both sides. Nothing is quietly averaged.
- Say who was studied and where when it matters, and whether treatment was randomized.
- Pages link to each other as [[page-name]].
- Guesses are marked as guesses. Dreams are never cited as evidence.
- Sections: In short / What the studies show / Where they disagree / What nobody has tested / See also.

## Learned while keeping it

"""

refs = lambda t: set(re.findall(r"\bE\d+\b", str(t or "")))                                       # noqa: E731
by_number = lambda rs: sorted(rs, key=lambda r: int(r[1:]))                                      # noqa: E731
now = lambda: datetime.now().strftime("%Y-%m-%d %H:%M")                                          # noqa: E731
body = lambda t: t.split("\n## Sources")[0].rstrip()                                             # noqa: E731
title = lambda t: (re.search(r"(?m)^# (.+)$", t) or [None, "?"])[1].strip()                      # noqa: E731


def dreams(where):
    """The folders of the dreams, oldest first; the first ones have no time of day in their name."""
    return sorted((p.parent for p in Path(where).glob("dreams/*/dream.json")), key=lambda p: (p.name[:10], m[1] if (m := re.match(r".{10}-(\d{4})-", p.name)) else "0000", p.name))


def slug(t):
    """A file name of at most 60 characters that ends with a whole word."""
    s = re.sub(r"[^a-z0-9]+", "-", str(t).lower()).strip("-")
    return s if len(s) <= 60 else s[:61].rsplit("-", 1)[0][:60]


def each(fn, xs):
    with cf.ThreadPoolExecutor(LS.TEXT_THREADS) as ex:
        return list(ex.map(fn, list(xs)))


def ask_list(system, prompt, tag, max_tokens, must=False):
    """A JSON list from the model. An empty list is an answer too; only what cannot be read is asked for once more, with more room when the thinking had
    used it all up. No answer at all gives an empty list, or None with must."""
    for extra, t in (("", tag), ("\n\nReturn ONLY valid JSON.", tag + "1")):
        ans = LS.ask(system, prompt + extra, t, max_tokens)[0]
        got = LS.parse_json_list(ans)
        if got or re.search(r"\[\s*\]", ans or ""):
            return got or []
        max_tokens = max_tokens if ans else max_tokens * 3 // 2
    return None if must else []


# ------------------------------------------------------------------ changing a page
def locate(text, piece):
    """Where the piece stands in the text, as (start, end), compared by letters and digits only. None unless it stands there exactly once."""
    at = [i for i, c in enumerate(text) if c.isalnum()]
    flat = "".join(text[i].lower() if len(text[i].lower()) == 1 else text[i] for i in at)
    own = [i for i, c in enumerate(piece) if c.isalnum()]
    want = "".join(piece[i].lower() if len(piece[i].lower()) == 1 else piece[i] for i in own)
    if len(want) < 8 or flat.count(want) != 1:
        return None
    k = flat.index(want); a, b = at[k], at[k + len(want) - 1] + 1
    for c in reversed("".join(piece[:own[0]].split())):           # signs around the words belong to the piece when the text has them too
        a -= a > 0 and text[a - 1] == c
    for c in "".join(piece[own[-1] + 1:].split()):
        b += text[b:b + 1] == c
    return a, b


def short_at(text):
    """Where the text of "In short" stands, as (start, end); (0, 0) when the page has no such section."""
    m = re.search(r"(?ms)^## In short[ \t]*\n(.*?)(?=^## |\Z)", text)
    return m.span(1) if m else (0, 0)


def goes_on(before, after):
    """The point at the end of `before` belongs to U.S., vs. or et al., and the sentence goes on: "paying U.S. Twitter users"."""
    return bool(re.search(r"\b(?:U\.S|U\.K|E\.U|e\.g|i\.e|vs|et al|cf|approx|Dr|St)\.\s*$", before)) and not re.match(
        r"\s*(?:The|In|But|However|An?|This|These|Those|It|They|While|Although|Across|For|Yet|Some|Most|Among|One|Both|On|At|By|When|Whether|Nobody|Studies)\b", after)


def sentences(t, cut):
    """t cut where `cut` matches, but not inside a sentence that has an abbreviation in it."""
    out = []
    for s in re.split(cut, t):
        if out and goes_on(out[-1], s):
            out[-1] += " " + s
        else:
            out.append(s)
    return out


def whole(text, a, b):
    """Does text[a:b] begin and end where a sentence or a bullet does? Half a sentence cannot be replaced without breaking the other half."""
    before, after = text[text.rfind("\n", 0, a) + 1:a], text[b:].split("\n", 1)[0]
    ends = r"[.!?][\])\"'”’*_]*"
    return bool(re.fullmatch(r"\s*(?:(?:[*-]|#+)\s+)?", before) or re.search(r"(?:[.!?]|:)[\])\"'”’*_]*\s+$", before) and not goes_on(before, text[a:b])) and bool(
        not after.strip() or re.search(ends + "$", text[a:b].rstrip()) and not goes_on(text[a:b], after) or re.match(ends, after))


def own_lines(t):
    """Every bullet on a line of its own: models sometimes write the next one behind the last."""
    return re.sub(r"(?m)(^[ \t]*[*-] .*)$", lambda m: re.sub(r"(?<=[.!?\]]) [*-] (?=[A-Z(\[*“\"])", "\n* " if m[0].lstrip()[0] == "*" else "\n- ", m[0]), t)


def bare(t):
    """A passage without the bullet in front of it: the page keeps its own."""
    return re.sub(r"^[*-]\s+", "", str(t or "").strip())


links = lambda t: set(re.findall(r"\]\((?:\.\./)?([\w/-]+)\.md\)", t))                         # noqa: E731


def which(o, texts):
    """The place in the list of the passage that a correction is about. Models miscount, so the wording of "better" decides, and the number only where
    the wording does not."""
    words = lambda t: set(re.findall(r"\w+", str(t or "").lower()))                                 # noqa: E731
    new, n = words(o.get("better")), o["n"] - 1 if type(o.get("n")) is int and 1 <= o["n"] <= len(texts) else None
    near = [len(new & words(t)) / max(1, len(new | words(t))) + 0.05 * (i == n) for i, t in enumerate(texts)]
    best = max(range(len(texts)), key=near.__getitem__, default=None)
    return best if best is not None and near[best] > 0.2 else n


ORDER = re.compile(r"\b(?:remove|delete|drop|rewrite|rephrase|replace|move) (?:this|the|that) (?:sentence|bullet|claim|passage|statement|phrase)\b|\badd (?:it |this |them )?to (?:the|this) page\b", re.I)


def apply(text, edits, known, source="", must_name=(), room=ROOM, may_drop=0, closed=False):
    """Make the changes a model asked for, as far as they pass. edits: [{"find": <exact passage>, "replace": <new passage>, "why": ""}].
    Returns (text, made, refused): made = [{"find", "replace", "why"}] with the passages as they stood and stand, refused = [(edit, reason)].
    source = where new numbers may come from; must_name = refs of which a change has to name at least one; may_drop = how many studies may
    leave the page, each named by its edit under "drop" (the next dream files studies that no page cites); closed = "In short" is left alone."""
    made, refused, head, tail = [], [], body(text), text[len(body(text)):]
    for e in edits if isinstance(edits, list) else []:
        if not isinstance(e, dict):
            continue
        new, low = bare(e.get("replace")), short_at(head)[1] if closed else 0
        at = locate(head[low:], bare(e.get("find")))
        if not at:
            refused.append((e, "the passage to change does not stand on the page exactly once" + ', not counting "In short", which is closed' * closed)); continue
        at = [at[0] + low, at[1] + low]
        while at[0] and head[at[0] - 1] in "*_":                  # bold and italic signs go with the words they touch
            at[0] -= 1
        while head[at[1]:at[1] + 1] in ("*", "_"):
            at[1] += 1
        if not whole(head, *at):
            refused.append((e, "the passage is only a part of a sentence: copy the sentence from its first word to its last ref and full stop")); continue
        old = head[at[0]:at[1]]; label = re.match(r"\*\*([^*\n]{2,80}?):?\*\*:?\s*", old)
        if label and new and not new.startswith("**"):            # the bold words in front of a bullet stay
            new = label[0] + re.sub(rf"^{re.escape(label[1])}\s*:\s*", "", new, flags=re.I)
        if re.search(r"[.!?]$", new) and re.match(r"[.!?]", head[at[1]:]):              # one full stop, not two and not none
            new = new[:-1]
        elif re.search(r"[.!?]$", old) and re.search(r"[\w\])%]$", new):
            new += "."
        after = head[:at[0]] + new + head[at[1]:]
        after = after if new else no_empty_line(after)
        gone, alien = refs(old) - refs(after), refs(new) - set(known)
        left = gone & refs(e.get("drop")) if may_drop else set()
        gone = gone - left if len(left) + sum(len(m.get("dropped", ())) for m in made) <= may_drop else gone
        strange = sorted(n for n in numbers(new) - numbers(head) if not printed(n, source))
        (a, b), (c, d) = short_at(head), short_at(after)
        added = sum(len(m["replace"].split()) - len(m["find"].split()) for m in made) + len(new.split()) - len(old.split())
        why = (f"studies would fall off the page: {', '.join(sorted(gone))}" if gone else
               f"studies the map does not have: {', '.join(sorted(alien))}" if alien else
               f"numbers the source does not print: {', '.join(strange)}" if strange else
               "a statement would stand there without its source" if new and refs(old) and not refs(new) else
               "a bracket would stay open" if after.count("[") - after.count("]") != head.count("[") - head.count("]") else
               "a heading would change" if re.findall(r"(?m)^#+ .*$", old) != re.findall(r"(?m)^#+ .*$", new) else
               "a link to another page would be lost" if links(old) - links(after) else
               "it tells somebody to change the page instead of being the new text" if ORDER.search(new) and not ORDER.search(old) else
               "the change does not name its source" if must_name and not refs(new) & set(must_name) else
               f'"In short" has at most {SHORT} words' if len(after[c:d].split()) > max(SHORT, len(head[a:b].split())) else
               f"more than {room} new words on one page" if added > room else
               "nothing changes" if squash(old) == squash(new) else "")
        if why:
            refused.append((e, why)); continue
        head = after
        made.append({"find": old, "replace": new, "why": str(e.get("why") or "").strip(), **({"dropped": sorted(left)} if left else {})})
    return head + tail, made, refused


def no_empty_line(t):
    """No bullet and no pair of bold signs stays behind when their words are gone."""
    return re.sub(r"(?m)^[ \t]*[*-][ \t*]*(?:\n|\Z)", "", t)


def take_back(text, made):
    """Undo one change that was made; the text as it is when the passage has changed again since."""
    at = locate(body(text), made["replace"])
    if not at:
        return text
    return text[:at[0]] + made["find"] + text[at[1]:] if made["find"] else re.sub(r"\n{3,}", "\n\n", no_empty_line(text[:at[0]] + text[at[1]:]))


def one_source_list(t):
    """The script writes the list of sources; a list that a model wrote into the text goes."""
    return re.sub(r"(?m)^[ \t]*[*_#]*[ \t]*Sources?[ \t]*[:*_]*[ \t]*(?:\[?\(?E\d+\)?\]?[,;.· \t]*)+$\n?", "", t)


def see_also_list(t):
    """"See also" has one link a line, with the remark behind it, and no page twice."""
    m = re.search(r"(?ms)^## See also[ \t]*\n(.*?)(?=^## |\Z)", t)
    if not m:
        return t
    out, seen = [], set()
    for part in re.split(r"\n|(?=\[[^\]]+\]\([^)\s]+\.md\))", m[1]):
        s, to = part.strip(" *-,;·|\t"), links(part)
        if s and not (to and to <= seen):
            out.append(f"* {s}"); seen |= to
    return t[:m.start(1)] + "\n".join(out) + ("\n\n" if m.end(1) < len(t) else "") + t[m.end(1):]


# ------------------------------------------------------------------ the wiki on disk
class Wiki:
    def __init__(self, where):
        self.map = Path(where); self.dir = self.map / "wiki"; (self.dir / "sources").mkdir(parents=True, exist_ok=True)
        self.load_studies()
        self.pages = {str(p.relative_to(self.dir))[:-3]: p.read_text(encoding="utf-8") for p in sorted(self.dir.glob("*.md")) + sorted(self.dir.glob("answers/*.md"))
                      if p.name not in LISTS}
        self.lists = self.read_index()

    def load_studies(self):
        self.studies = {r["ref"]: r for r in memory_map.load_memory_map(self.map)["evidence"]}
        self.twin = {a: b for a, b in mark_twins(self.studies.values())}      # a preprint and its article are one study

    def known(self, p):
        """The record of this paper, if the map has it: by ref, DOI or title."""
        doi = (p.get("doi") or "").lower()
        return next((r for r in self.studies.values() if r["ref"] == p.get("ref") or (doi and (r.get("doi") or "").lower() == doi) or (p.get("title") and squash(r["title"]) == squash(p["title"]))), None)

    @property
    def rules(self):
        f = self.dir / "SCHEMA.md"
        return f.read_text(encoding="utf-8") if f.exists() else RULES

    @property
    def system(self):
        return "You keep a wiki about a research literature. Use ONLY the pages and the records given, never your memory.\n" + self.rules + LS.THINK_ONE

    def read_index(self):
        """The order of the pages and the lists of the index: {heading: [page, ...]}; a page in no list goes to the last one."""
        f, out = self.dir / "index.md", {}
        for part in re.split(r"(?m)^## ", f.read_text(encoding="utf-8"))[1:] if f.exists() else []:
            names = [n for n in re.findall(r"^- \*\*\[[^\]]+\]\(([^)]+)\.md\)", part, flags=re.M) if n in self.pages]
            if names:
                out[part.splitlines()[0].strip()] = names
        return out

    def in_short(self, name):
        m = re.search(r"## In short\s+(.+?)(?:\n\n|\n##|$)", self.pages[name], flags=re.S)
        return " ".join((m.group(1) if m else body(self.pages[name]).split("\n", 1)[-1]).split())

    def overview(self):
        """The index as a model reads it: every page with its name and its summary."""
        return "\n".join(f"- {n}: {title(t)}. {self.in_short(n)[:700]}" for n, t in self.pages.items())

    def source_list(self, text):
        rs = by_number(refs(body(text)))

        def item(r):
            s = self.studies[r]; name = f"[{s['short']}](sources/{r}.md)" if (self.dir / "sources" / f"{r}.md").exists() else s["short"]
            return f"- [{r}] {name}. {s['title']}" + (f" https://doi.org/{s['doi']}" if s.get("doi") else "")
        return "\n\n## Sources\n\n" + "\n".join(map(item, rs)) + "\n" if rs else "\n"

    def link(self, text, own):
        """[[page-name]] becomes a link; a name that leads nowhere stays as plain words."""
        def to(m):
            n = next((x for x in self.pages if x != own and slug(m.group(1)) in (x, slug(x), slug(title(self.pages[x])))), None)
            return f"[{title(self.pages[n])}]({'../' if '/' in own else ''}{n}.md)" if n else m.group(1)
        return re.sub(r"\[\[([^\]]+)\]\]", to, text)

    def one_study(self, text):
        """A study is cited once and by its article: the ref of a preprint or of a data deposit gives way to it."""
        def to(m):
            rs = re.findall(r"E\d+", m[0])
            return "[" + ", ".join(dict.fromkeys(self.twin.get(r, r) for r in rs)) + "]" if set(rs) & set(self.twin) else m[0]
        return re.sub(r"\bE\d+\b", lambda m: self.twin.get(m[0], m[0]), re.sub(r"\[E\d+(?:[,;]\s*E\d+)*\]", to, text))

    def save(self, pulls=None):
        """Write every page with its list of sources, and the index. pulls = the places where pages pull against each other."""
        for n, t in self.pages.items():
            t = see_also_list(self.link(self.one_study(own_lines(one_source_list(body(t)))), n))
            src = self.source_list(t)
            f = self.dir / f"{n}.md"; f.parent.mkdir(exist_ok=True)
            self.pages[n] = t + (src.replace("](sources/", "](../sources/") if "/" in n else src)
            if not f.exists() or f.read_text(encoding="utf-8") != self.pages[n]:
                f.write_text(self.pages[n], encoding="utf-8")
        old = (self.dir / "index.md").read_text(encoding="utf-8") if (self.dir / "index.md").exists() else ""
        if pulls is None:
            m = re.search(r"(?ms)^## Where pages pull against each other\n+(.*?)(?=^## |\Z)", old); pulls = m.group(1).strip() if m else "Not looked for yet."
        placed = {n for ns in self.lists.values() for n in ns}; rest = [n for n in self.pages if n not in placed]
        for n in rest:
            self.lists.setdefault("Questions that were asked" if n.startswith("answers/") else [k for k in self.lists if "asked" not in k][-1] if self.lists else "Pages", []).append(n)
        new = [f for f in sorted((self.dir / "sources").glob("E*.md"), key=lambda p: int(p.stem[1:]))]
        out = ["# Affective polarization: the wiki\n", "Written by models and changed as papers come in ([the rules](SCHEMA.md), [what happened when](log.md)). Refs like [E12] lead to the "
               "sources at the foot of each page; nobody has checked the meaning.\n"]
        for head, names in sorted(self.lists.items(), key=lambda kv: "asked" in kv[0]):
            out.append(f"## {head}\n\n" + "\n".join(f"- **[{title(self.pages[n])}]({n}.md)** ({len(refs(body(self.pages[n])))} studies): {cut(self.in_short(n), 330)}" for n in names if n in self.pages) + "\n")
        out.append("## Where pages pull against each other\n\n" + pulls.strip() + "\n")
        if new:
            out.append("## Papers read one by one\n\n" + "\n".join(f"- [{self.studies[f.stem]['short']}](sources/{f.name}): {self.studies[f.stem]['title']}" for f in new if f.stem in self.studies) + "\n")
        (self.dir / "index.md").write_text("\n".join(out), encoding="utf-8")

    def record(self, ref):
        """What the map knows about a study: its row, its quote and, when the paper came in by itself, everything it found and what it cannot show."""
        s, f = self.studies[ref], self.dir / "sources" / f"{ref}.md"; t = f.read_text(encoding="utf-8") if f.exists() else ""
        more = [(says, re.search(rf"(?ms)^## {head}\n+(.*?)(?=^## |\Z)", t)) for head, says in (("What it found", "The whole paper says"), ("What it cannot show", "Its limits"))]
        return f"{line(s)} \"{s.get('quote') or ''}\"" + "".join(f" {says}: {' '.join(m[1].split())}" for says, m in more if m)

    def see_also(self, name, to):
        """Link a page from another one, under 'See also'; nothing happens when the link is there already."""
        t = body(self.pages[name]); up = "../" if "/" in name else ""
        if name == to or f"]({up}{to}.md)" in t:
            return False
        t = t if re.search(r"(?m)^## See also", t) else t + "\n\n## See also"
        self.pages[name] = t + f"\n* [{title(self.pages[to])}]({up}{to}.md)"
        return True

    def since_last_dream(self):
        """What the log says happened since the last dream."""
        f = self.dir / "log.md"; t = f.read_text(encoding="utf-8") if f.exists() else ""
        return t[max(t.rfind("] dream |"), 0):]

    def log(self, what, about, lines=()):
        """One entry: '## [2026-12-16 18:45] take in | A paper (2024)', then what happened, one line each."""
        f = self.dir / "log.md"; old = f.read_text(encoding="utf-8") if f.exists() else ""
        f.write_text((old.rstrip() + "\n\n" if old.strip() else "") + f"## [{now()}] {what} | {about}\n" + "".join(f"\n- {x}" for x in lines) + ("\n" if lines else ""), encoding="utf-8")

    def statements(self, names=None):
        """The wiki cut into statements: (page, sentence or bullet)."""
        out = []
        for n in names or self.pages:
            for line in body(self.pages[n]).splitlines():
                if line.strip() and not line.startswith("#") and "](" not in line[:3]:
                    out += [(n, s.strip(" *-")) for s in sentences(line.strip(), r"(?<=\]\.)\s+|(?<=[.!?])\s+(?=[A-Z*\[])") if len(s.split()) > 5]
        return out

    def check(self):
        """What a script can see: links that lead nowhere, pages no page links to, studies no page cites, pages that are too long."""
        linked, dead = Counter(), []
        for n, t in self.pages.items():
            for x in set(re.findall(r"\]\((?:\.\./)?([\w/-]+)\.md\)", body(t))):
                if x in self.pages:
                    linked[x] += x != n
                elif not x.startswith("sources/"):
                    dead.append((n, x))
        cited = set().union(*(refs(body(t)) for t in self.pages.values())) if self.pages else set()
        own = set(self.studies) - set(self.twin)
        return {"dead links": dead, "pages nobody links to": [n for n in self.pages if not linked[n] and "/" not in n],
                "studies no page cites": sorted(own - cited, key=lambda r: -(self.studies[r].get("citations") or 0)),
                "long pages": sorted(((len(body(t).split()), n) for n, t in self.pages.items() if len(body(t).split()) > 900), reverse=True),
                "cited": len(cited & own), "studies": len(own)}


def cut(t, n):
    """The first n characters, ending at a whole word and never inside a list of refs."""
    if len(t) <= n:
        return t
    t = t[:n].rsplit(" ", 1)[0]
    return (t[:t.rindex("[")].rstrip() if t.count("[") > t.count("]") else t).rstrip(",;:") + " ..."


# ------------------------------------------------------------------ taking papers in
READER = "You read one paper for a wiki about a research literature and report what IT says. Use ONLY the text given, never your memory. Output only one JSON object." + LS.THINK_ONE
NOTES = f"""Report as one JSON object:
{{"answer": "<what the paper asked and what it found: two or three plain sentences that a newcomer understands>",
 "who": "<who was studied, where, when and how many, as the text states it>",
 "how": "<what was done. In an experiment: what people read, watched or did, and what the comparison group got>",
 "outcome": "<what was measured, in a few words>",
 "topic": "<EXACT copy of 6 to 40 consecutive words of the text about dislike, distrust or distance between people of different politics (parties, camps, ideologies), whether as cause, outcome or measure; "" when the text has none>",
 "design": {" | ".join(json.dumps(d) for d in DESIGN)},
 "randomized": "<EXACT copy of 6 to 40 consecutive words of the text that say that chance decided who got the treatment; "" when it does not say so. A control group alone does not say so>",
 "hostility": {" | ".join(json.dumps(h) for h in HOSTILITY)},
 "findings": [{{"finding": "<one plain sentence>", "main": true | false, "quote": "<EXACT copy of 8 to 40 consecutive words of the text that say it>"}}],
 "limits": [{{"limit": "<what the paper says it cannot show or did not test>", "quote": "<EXACT copy of 8 to 40 consecutive words>"}}]}}
findings: 3 to 8, the main ones first. Null results count, and so do groups for whom it did not work and how long an effect lasted. Give the size of an effect when the text prints it.
hostility: what happened to dislike of political opponents because of, or together with, the thing studied: "less", "more", "none" (measured, no clear change), "mixed" (only for some people,
versions or measures), "other" (the paper does not say what makes this dislike rise or fall). Judge the feeling, not the scale: more warmth is LESS hostility.
Every number must be copied from the text. limits: up to 4."""


def fetch(p):
    """The text of a paper and how it was got: (text, "full text" | "abstract")."""
    if p.get("text"):
        return Path(p["text"]).read_text(encoding="utf-8", errors="replace"), "full text"
    t, _how = DS.full_text(p)
    return (t, "full text") if t else (p.get("abstract") or "", "abstract")


def honest(o, text):
    """The notes without what the text does not bear out: a finding needs its quote and its numbers, the other fields their numbers."""
    bad = []
    for k in ("findings", "limits"):
        keep = []
        for x in o.get(k) if isinstance(o.get(k), list) else []:
            said = str((x or {}).get(k[:-1]) or "") if isinstance(x, dict) else ""
            wrong = [n for n in numbers(said) if not printed(n, text)]
            if said and quoted(x.get("quote"), text) and not wrong:
                keep.append(x)
            elif said:
                bad.append(f"{said} ({'numbers not in the text: ' + ', '.join(wrong) if wrong else 'the quote does not stand in the text'})")
        o[k] = keep
    for k in ("answer", "who", "how", "outcome"):
        o[k] = " ".join(str(o.get(k) or "").split()); wrong = [n for n in numbers(o[k]) if not printed(n, text)]
        if wrong:
            bad.append(f"{k}: numbers not in the text: {', '.join(wrong)}"); o[k] = ""
    o["hostility"] = o["hostility"] if o.get("hostility") in HOSTILITY else "other"
    o["design"] = o["design"] if o.get("design") in DESIGN else "other"
    if o.get("topic") and not quoted(o["topic"], text):
        bad.append("topic: the quote does not stand in the text")
    o["topic"] = o["topic"] if quoted(o.get("topic"), text) else ""
    o["randomized"] = o["randomized"] if quoted(o.get("randomized"), text) else "by design" if o["design"] == "survey experiment" else ""
    return bad


GIVEN = ("title", "year", "venue", "doi", "citations", "authors", "short", "ref", "abstract", "text")      # what is known of a paper; notes that name it otherwise do not change it


def read(p):
    """The notes on one paper, or None when there is nothing to read or nothing could be proved."""
    text, how = fetch(p)
    if len(text.split()) < 60:
        return None
    text = text[:120000]; head = f"PAPER: {p['title']} ({p.get('year')}). {p.get('venue') or ''}\n\nTEXT ({how}):\n{text}"
    o, _ = DS.ask_obj(READER, f"{NOTES}\n\n{head}", "wiki_read", 30000)
    if not o:
        return None
    bad = honest(o, text)
    fixed, _ = DS.ask_obj(READER, f"These are notes on the paper below. Compare them with the text. Correct what is wrong or too strong, add a finding a reader of this paper would miss"
                          + (", and repair what a script refused:\n- " + "\n- ".join(bad) if bad else "") + f".\n\nNOTES\n{json.dumps(o, ensure_ascii=False, indent=1)}\n\n"
                          f"Return the corrected notes, complete, in the same form.\n{NOTES}\n\n{head}", "wiki_reread", 30000)
    if fixed:
        honest(fixed, text)
        if len(fixed["findings"]) >= min(2, len(o["findings"])):
            o = {**fixed, **{k: fixed[k] or o[k] for k in ("answer", "who", "how", "outcome", "topic")}}
    return {**p, **{k: v for k, v in o.items() if k not in GIVEN}, "read": how, "words": len(text.split()), "body": text} if o["findings"] else None


def card(p):
    """The notes as a model reads them when it changes a page."""
    return (f"[{p['ref']}] {p['short']}, \"{p['title']}\" ({p['read']} read; {p['design']}{', randomized' if p.get('randomized') else ', not said to be randomized: do not call it so' if 'experiment' in p['design'] else ''}).\n{p['answer']}\nWho: {p['who']}\nWhat was done: {p['how']}\n"
            f"Measured: {p['outcome']}\nFindings:\n" + "\n".join(f"- {f['finding']} (\"{f['quote']}\")" for f in p["findings"]) +
            ("\nWhat it cannot show:\n" + "\n".join(f"- {x['limit']}" for x in p["limits"]) if p["limits"] else ""))


def register(w, p):
    """Give the paper its ref and its row in the map. A paper the map has keeps its ref; a reading in full replaces what was known from the abstract."""
    first = next((f for f in p["findings"] if f.get("main")), p["findings"][0])
    row = {"title": p["title"], "year": p.get("year"), "venue": p.get("venue") or "", "doi": (p.get("doi") or "").lower(), "citations": p.get("citations") or 0, "short": p["short"],
           "cite": f"{p['short']} {p['title']}. {p.get('venue') or ''}." + (f" https://doi.org/{p['doi']}" if p.get("doi") else ""), "finding": first["finding"], "mechanism": p["how"], "measures": p["outcome"],
           "design": p["design"], "data": p["who"], "effect": DIRECTION[p["hostility"]], "direction": DIRECTION[p["hostility"]], "hostility": p["hostility"], "quote": first["quote"],
           "role": "threat" if p.get("randomized") and p["hostility"] != "other" else "background", "relevance": 1 if p["hostility"] == "other" else 3, "claims": [], "sections": [], "read": p["read"]}
    old = w.known(p)
    if not old:
        p["ref"] = memory_map.add_evidence(w.map, [row], "wiki.py take_in")["added"][0]
    else:
        p["ref"] = old["ref"]
        if p["read"] == "full text" and old.get("read") != "full text":
            f = w.map / "evidence.json"; doc = json.loads(f.read_text(encoding="utf-8"))
            for r in doc["evidence"]:
                if r["ref"] == old["ref"]:
                    was = {k: r.get(k) for k in ("finding", "quote", "data", "mechanism", "measures", "design", "direction")}
                    r.update({k: row[k] for k in (*was, "hostility", "role", "read", "effect")}, from_abstract=was)
            f.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    w.load_studies()
    return p


def route(w, p):
    """The pages this paper changes: [{"page", "how", "why"}]. The model sees the index and the statements closest to each finding."""
    S = w.statements(); X = w.vectors([s for _, s in S]) if S else None
    near = {}
    if S:
        for v in w.vectors([f["finding"] for f in p["findings"]] + [p["answer"]]):
            for i in np.argsort(-(X @ v))[:7]:
                near[int(i)] = max(near.get(int(i), 0), float(X[i] @ v))
    close = "\n".join(f"- {S[i][0]}: {S[i][1]}" for i in sorted(near, key=lambda i: -near[i])[:40])
    got = ask_list(w.system, f"""A NEW PAPER
{card(p)}

THE PAGES OF THE WIKI
{w.overview()}

STATEMENTS OF THE WIKI CLOSEST TO IT
{close}

Which pages does this paper change? One paper often touches several: the page on its treatment or cause, the page on its outcome, on its country, on who reacts, on measurement, on how long effects last.
Name a page when its reader would be misled or would miss something without this paper; leave out a page that would only gain one more ref for what it already says with many.
Return a list, the most important first, at most 10: {{"page": "<name of the page as given>", "how": {"|".join(json.dumps(h) for h in HOW)}, "why": "<what should change there, one sentence>"}}
If it fits none of the pages, add {{"page": "new", "how": "adds", "why": "<the question such a page would answer>"}}.""", "wiki_route", 16000)
    out = {}
    for o in got:
        n = str(o.get("page") or "").strip().removesuffix(".md")
        if (n in w.pages or n == "new") and n not in out:
            out[n] = {"page": n, "how": o.get("how") if o.get("how") in HOW else "adds", "why": str(o.get("why") or "")}
    return list(out.values())[:10]


CHANGE = """Change the page so that a reader who never sees the paper learns what it changes.
- Where the page already says it, only add the ref to that sentence, and for whom or where it holds when that is new.
- Where the page says something that the paper shows to be wrong, too strong or true only for some, correct that sentence.
- Where it is new, say it ONCE, in the place where it belongs, in one plain sentence of at most 35 words: what was done or compared, with whom, what came out. One number at most. No praise, no second sentence about the same paper elsewhere on the page.
- "Where they disagree" is for two results about the same thing that point different ways: one sentence with both sides and what may explain it. Studies of different things do not disagree.
- Where the paper answers a line under "What nobody has tested", change or delete that line.
- Leave "In short" alone: it is written again afterwards from the whole page.
Most papers need one or two changes. At most {room} new words in all; fewer are better.
Return a JSON list of changes: {{"find": "<EXACT copy of the whole sentence or bullet to change, with its refs and full stop>", "replace": "<the new text in its place>", "why": "<what changes, 3 to 12 words>"}}
To add a sentence, find the sentence before it and repeat that sentence at the start of "replace". Every change names {ref}. An empty list if the page is right as it is."""
SUM = """Write the section "In short" of this page again, so that it sums up the page as it stands now.
- First the answer to the page's question, as far as there is one. Then what holds most widely, then for whom or where it does not hold and where studies part. Last what is open, if the page says so; if it does not, leave that out.
- At most {n} words in all, in short plain sentences. Say what the studies show together; do not go through single studies, samples or platforms, and make no rule of one study.
- Every sentence ends with the refs it rests on, the strongest ones, at most six, like [E12, E40]. Nothing that the page does not say.{keep}
Return only the text of the section, without a heading."""
SUM_LOOK = """Compare each sentence of the summary with the page. Name only sentences that say what the page does not say, say it more strongly, contradict it, or make a general rule of what the page has from one study, one country or one group.
Return a list: {"n": <number of the sentence>, "problem": "<one sentence>", "better": "<the whole sentence, corrected, as short as before, with refs>"}. An empty list when all are right."""


EMPTY = re.compile(r"\b(?:the (?:page|pages|records?|notes?)|these studies|studies here)\b[^.]*\b(?:nothing|not|no)\b|\bnot (?:identified|named|stated|said|reported) (?:by|on|in) (?:these|the|this)\b", re.I)


def without_empty(t):
    """A summary without sentences that only say that the page says nothing; they name no study."""
    return " ".join(s for s in sentences(t, r"(?<=[.!?])\s+(?=[A-Z\"“])") if refs(s) or not EMPTY.search(s))


def sum_up(w, name):
    """Write "In short" again from the page as it stands, and compare each sentence with the page. Returns "" when that worked, else why the script
    refused it: the old text stays then."""
    t = w.pages[name]; (a, b), page = short_at(t), body(t); rest = page[:a] + page[b:]
    if not b:
        return "no such section"
    only, why = by_number(refs(t[a:b]) - refs(rest)), ""

    def wrong(new):
        alien, strange, lost = refs(new) - refs(page), numbers(new) - numbers(page), set(only) - refs(new)
        return ("it was empty" if len(new.split()) < 15 else f"{len(new.split())} words instead of {SHORT}" if len(new.split()) > SHORT else f"studies that the page does not cite: {', '.join(by_number(alien))}" if alien else
                f"numbers that the page does not have: {', '.join(sorted(strange))}" if strange else f"studies that would fall off the page: {', '.join(by_number(lost))}" if lost else
                "too few refs" if len(refs(new)) < min(3, len(refs(page))) else "a bracket stays open" if new.count("[") != new.count("]") else
                "it tells somebody to change the page" if ORDER.search(new) else "")
    ask = SUM.format(n=SHORT - 20, keep=f"\n- These studies stand nowhere else on the page, so name them: {', '.join(only)}." if only else "")
    for tag in ("wiki_sum", "wiki_sum_again"):
        new = re.sub(r"(?m)^(?:```\w*|#+ .*)$", "", LS.ask(w.system, f"THE PAGE ({name})\n{page}\n\n{ask}" + (f"\n\nA script refused the last try: {why}." if why else ""), tag, 12000)[0] or "").strip()
        new = without_empty(re.sub(r"\s*\n\s*", " ", new)); why = wrong(new)
        if not why:
            break
    else:
        return why
    parts = sentences(new, r"(?<=[.!?])\s+(?=[A-Z\"“])")
    for o in ask_list(w.system, f"THE PAGE ({name}), without its summary\n{rest}\n\nITS SUMMARY\n" + "\n".join(f"{i}. {p}" for i, p in enumerate(parts, 1)) + f"\n\n{SUM_LOOK}", "wiki_sum_look", 24000):
        i = which(o, parts); better = [*parts]
        if i is not None:
            better[i] = " ".join(str(o.get("better") or "").split())
            if not wrong(" ".join(filter(None, better))):
                parts = better
    w.pages[name] = t[:a] + " ".join(filter(None, parts)) + "\n\n" + t[b:]
    return ""


def second_look(w, name, made, found, source, must=(), closed=False, ask="Compare each passage with what the studies found. Name only passages that are wrong, stronger than the studies, or hide for whom or where it holds."):
    """Each changed passage is compared with what was found; a wrong one is corrected or taken back. Returns (the changes that stay, what was wrong)."""
    looked = ask_list(w.system, f"WHAT WAS FOUND\n{found}\n\nSENTENCES CHANGED ON THE PAGE \"{title(w.pages[name])}\"\n" + "\n".join(f"{i}. {m['replace']}" for i, m in enumerate(made, 1)) + f"\n\n{ask}\n"
                      'Return a list: {"n": 1, "problem": "<one sentence>", "better": "<the whole passage, corrected, every ref kept, no longer than it must be>"}. An empty list when all are right.', "wiki_second_look", 24000, must=True) if made else []
    made, said = made[:], ["no second look: the model gave no answer"] if looked is None else []
    for o in looked or []:
        i = which(o, [m["replace"] if m else "" for m in made])
        if i is not None and made[i]:
            m = made[i]
            t, better, _ = apply(w.pages[name], [{"find": m["replace"], "replace": o.get("better"), "why": m["why"]}], w.studies, source, must, 25, closed=closed)
            w.pages[name] = t if better else take_back(w.pages[name], m)
            said.append(f"{'corrected' if better else 'taken back'}: {o.get('problem')}")
            made[i] = {**m, "replace": better[0]["replace"]} if better else None
    return [m for m in made if m], said


def change(w, name, ps, way):
    """Let one paper change one page, or a list of studies that the page does not cite yet; what was refused is tried once more with the reasons. Returns what happened."""
    what = "STUDIES THIS PAGE DOES NOT CITE YET" if isinstance(ps, list) else "A NEW PAPER"; ps = ps if isinstance(ps, list) else [ps]
    own, room, cards = {p["ref"] for p in ps}, ROOM if len(ps) == 1 else min(3 * ROOM, 30 * len(ps)), "\n\n".join(map(card, ps))
    task = (f"\n\n{what}\n{cards}\n\nWHY THIS PAGE: it {way['how']}. {way['why']}\n\n" +
            CHANGE.format(room=room, ref=ps[0]["ref"] if len(ps) == 1 else "at least one of " + ", ".join(by_number(own))))
    source = "\n".join(p["body"] for p in ps)
    edits = ask_list(w.system, f"THE PAGE ({name})\n{w.pages[name]}" + task, "wiki_change", 16000)
    w.pages[name], made, refused = apply(w.pages[name], edits, w.studies, source, own, room, closed=True)
    if refused and not all(why == "nothing changes" for _, why in refused):
        again = ask_list(w.system, f"THE PAGE ({name})\n{w.pages[name]}" + task + "\n\nA script refused these changes. Make them so that they pass, or leave them out:\n" +
                               "\n".join(f"- {json.dumps({k: e.get(k) for k in ('find', 'replace')}, ensure_ascii=False)}: {why}" for e, why in refused), "wiki_change_again", 16000)
        w.pages[name], more, refused = apply(w.pages[name], again, w.studies, source, own, room - sum(len(m["replace"].split()) - len(m["find"].split()) for m in made), closed=True)
        made += more
    made, said = second_look(w, name, made, cards, source, own, True, f"Compare what each passage says about {', '.join(by_number(own))} with what was found. Name only passages that are wrong, stronger than the paper, or hide for whom or "
                             "where it holds; the other refs are not your concern.")
    return {"page": name, **{k: way[k] for k in ("how", "why")}, "made": made, "refused": [why for _, why in refused], "second look": said}


def source_page(w, p, done):
    changed = [d for d in done if d["made"]]
    return (f"# {p['short']}: {p['title']}\n\n[{p['ref']}]" + (f" · https://doi.org/{p['doi']}" if p.get("doi") else "") + f" · {p['read']} read on {date.today().day} {date.today():%B %Y}, {p['words']:,} words\n\n{p['answer']}\n\n"
            f"**Who:** {p['who'] or 'not stated'}\n\n**What was done:** {p['how'] or 'not stated'}\n\n**What happened to hostility:** {p['hostility']}\n\n## What it found\n\n" +
            "\n".join(f"- {f['finding']} \"{f['quote']}\"" for f in p["findings"]) + ("\n\n## What it cannot show\n\n" + "\n".join(f"- {x['limit']}" for x in p["limits"]) if p["limits"] else "") +
            "\n\n## What it changed in the wiki\n\n" + ("\n".join(f"- [{title(w.pages[d['page']])}](../{d['page']}.md), {d['how']}: " + "; ".join(m["why"] or "a sentence" for m in d["made"]) for d in changed) or "Nothing.") + "\n")


def vectors(self, texts):
    """Unit vectors of the texts, each text embedded once per run."""
    self.seen = getattr(self, "seen", {}); new = [t for t in dict.fromkeys(texts) if t not in self.seen]
    if new:
        self.seen.update(zip(new, map_search.embed(new)))
    return np.array([self.seen[t] for t in texts])


Wiki.vectors = vectors


def take_in(w, papers, why="take in", found=False, together=1):
    """Papers come in: each is read, finds the pages it affects and changes all of them. Reading runs side by side; a page takes its papers one after another,
    in the order given, so that each paper meets the page as the one before left it. Nothing is written before all is done; a paper that was taken in before is left
    out. found = the dream found the papers itself: one without a passage about dislike between people of different politics stays out.
    together = how many papers a page takes in one change: more than one when very many papers come at once. Returns what happened, per paper."""
    papers = [p for p in papers if (p.get("ref") or str(p.get("title") or "").strip()) and not (w.known(p) and (w.dir / "sources" / f"{w.known(p)['ref']}.md").exists())]
    for p in papers:
        if p.get("ref"):
            p.update({k: v for k, v in w.studies[p["ref"]].items() if k in ("title", "year", "venue", "doi", "citations", "short") and not p.get(k)})
        p["short"] = p.get("short") or short_name(p)
    notes = [p for p in each(read, papers) if p]
    got = [p for p in notes if p["topic"] or not found]; off = {p["title"] for p in notes} - {p["title"] for p in got}
    for p in got:
        register(w, p)
    if w.pages:
        w.vectors([s for _, s in w.statements()])
    ways = each(lambda p: route(w, p), got)
    queue = defaultdict(list)
    for p, way in zip(got, ways):
        for x in way:
            queue[x["page"]].append((p, x))
    wanted = queue.pop("new", [])
    done = defaultdict(list)

    def fill(n):
        out = []; size = together if together == 1 else min(15, max(together, -(-len(queue[n]) // 8)))      # a page that many papers touch takes more at once: its changes wait for each other
        for i in range(0, len(queue[n]), size):
            part = queue[n][i:i + size]
            if len(part) == 1:
                out.append((part[0][0]["ref"], change(w, n, *part[0])))
                continue
            d = change(w, n, [p for p, _ in part], {"how": "is touched by each of them", "why": " ".join(f"{p['ref']} {x['how']}: {x['why']}" for p, x in part)})
            out += [(p["ref"], {**d, "how": x["how"], "why": x["why"], "made": [m for m in d["made"] if p["ref"] in refs(m["replace"]) - refs(m["find"])]}) for p, x in part]
        return out
    for rs in each(fill, queue):
        for r, d in rs:
            done[r].append(d)
    for p in got:
        (w.dir / "sources" / f"{p['ref']}.md").write_text(source_page(w, p, done[p["ref"]]), encoding="utf-8")
    fresh = [n for n in queue if any(d["page"] == n and d["made"] for ds in done.values() for d in ds)]
    each(lambda n: sum_up(w, n), fresh)
    w.save()
    for p, way in zip(got, ways):
        order = [x["page"] for x in way]; ds = sorted(done[p["ref"]], key=lambda d: order.index(d["page"]))
        w.log(why, f"{p['short']}, {p['title']}", [f"[{p['ref']}](sources/{p['ref']}.md), {p['read']} read, {len(p['findings'])} findings"] +
              [f"{d['page']}: {d['how']}. " + ("; ".join(m["why"] or "a sentence" for m in d["made"]) if d["made"] else "left as it is") +
               (f" ({'; '.join(d['second look'])})" if d["second look"] else "") + (f" Refused: {'; '.join(d['refused'])}." if d["refused"] else "") for d in ds] +
              [f"a page is wanted: {x['why']}" for q, x in wanted if q is p])
    for p in papers:
        if not any(q["title"] == p["title"] for q in got):
            w.log(why, f"{p['short']}, {p['title']}", ["not taken in: " + ("no passage about dislike between people of different politics" if p["title"] in off else "no text, or nothing in the notes could be proved")])
    return [{"ref": p["ref"], "short": p["short"], "title": p["title"], "read": p["read"], "route": way, "done": done[p["ref"]], "notes": {k: v for k, v in p.items() if k != "body"}} for p, way in zip(got, ways)]


# ------------------------------------------------------------------ the first version
def line(r):
    return f"[{r['ref']}] {r['short']}: {r['finding']} (studied: {r['mechanism']}; measured: {r['measures']}; {r['design']}; {r['data']}; hostility: {r.get('hostility') or r['direction']})"


def clean(t):
    t = re.sub(r"^```\w*\n|\n```\s*$", "", (t or "").strip())
    t = t[t.index("# "):] if "# " in t else t
    return re.sub(r"(?m)^#{3,} (?=(?:In short|What|Where|See also))", "## ", t)


def plan(w, D):
    """Pages for the treatments (the kinds of a dream) and for the rest of the literature (proposed from the studies)."""
    E = w.studies
    pages = [{"title": k["kind"], "about": k.get("means", ""), "refs": [], "list": "What lowers it"} for k in D["kinds"]]
    for r, i in D["kind_of"].items():
        pages[i - 1]["refs"].append(r)
    rest = [r for x, r in E.items() if x not in D["kind_of"]]
    sample = sorted(rest, key=lambda r: -(r["citations"] or 0))[:260]
    got, _ = DS.ask_list("You plan a wiki about a research literature. Output only valid JSON." + LS.THINK_BRIEF, f"""The wiki is about {DV}.
Pages about treatments that lower it exist already. Plan 14 to 18 further pages that together hold the studies below: what raises it, who is more polarized,
how it is measured, what it leads to, how countries differ, and so on. Each page is ONE clear question in plain words; pages must not overlap; no page called other or mixed.
Return a list: {{"title": "<the question or topic, 3 to 9 words>", "about": "<one sentence: what belongs here>"}}

""" + "\n".join(f"- {r['mechanism'][:90]} -> {r['measures'][:80]}" for r in sample), "wiki_plan", 12000)
    new = [{"title": p["title"], "about": p.get("about", ""), "refs": [], "list": "Everything else about it"} for p in got if isinstance(p, dict) and p.get("title")]
    listing = "\n".join(f"{i}. {p['title']}: {p['about']}" for i, p in enumerate(new, 1))

    def place(b):
        return DS.ask_list("You file studies into the pages of a wiki. Output only valid JSON." + LS.THINK_BRIEF, f"PAGES\n{listing}\n\nFile each study under the ONE page it tells most about, or null.\n"
                           'Return a list: {"ref": "E1", "page": <number or null>}\n\n' + "\n".join(map(line, b)), "wiki_place", 9000)[0]
    for o in (o for g in each(place, [rest[i:i + 14] for i in range(0, len(rest), 14)]) for o in g if isinstance(o, dict)):
        if o.get("ref") in E and str(o.get("page")).isdigit() and 1 <= int(o["page"]) <= len(new):
            new[int(o["page"]) - 1]["refs"].append(o["ref"])
    pages = [p for p in pages + new if len(p["refs"]) >= 3]
    for p in pages:
        p["slug"], p["refs"] = slug(p["title"]), sorted(set(p["refs"]), key=lambda x: -(E[x]["citations"] or 0))
    return pages


def write_page(w, p, others):
    """A page from records, eight at a time, most cited first; each time the page is rewritten with them. A rewrite is refused when it names a study
    that does not exist or loses more than a quarter of the studies."""
    text, E = "", w.studies
    for i in range(0, len(p["refs"]), 8):
        ask = (f"The page: \"{p['title']}\" ({p['about']}). Other pages you may link to:\n{others}\n\nTHE PAGE AS IT STANDS\n{text or '(empty: write the first version)'}\n\nNEW STUDIES TO TAKE IN\n" +
               "\n".join(map(w.record, p["refs"][i:i + 8])) + "\n\nRewrite the whole page so that it takes these studies in: change what they change, keep what still holds with its refs, sharpen 'In short'. "
               f"Begin with '# {p['title']}'. Return only the page in Markdown.")
        for tag in ("wiki_in", "wiki_in_again"):
            ans = clean(LS.ask(w.system, ask + ("" if tag == "wiki_in" else "\nKeep every ref of the page as it stands."), tag, 9000)[0])
            old, got = refs(text), refs(ans)
            if ans and got and not got - set(E) and len(old & got) >= 0.75 * len(old):
                text = ans
                break
    return text


def build(w, dream=None):
    (w.dir / "SCHEMA.md").write_text(RULES, encoding="utf-8")
    f = w.map / "dreams" / dream / "dream.json" if dream else dreams(w.map)[-1] / "dream.json"
    pages = plan(w, json.loads(f.read_text(encoding="utf-8")))
    others = "\n".join(f"[[{p['slug']}]] {p['title']}" for p in pages)
    for p, t in zip(pages, each(lambda p: write_page(w, p, others), pages)):
        if t:
            w.pages[p["slug"]] = t; w.lists.setdefault(p["list"], []).append(p["slug"])
    w.save()
    c = w.check()
    w.log("build", f"{len(w.pages)} pages from the map's records", [f"{c['cited']} of {c['studies']} studies cited"])


# ------------------------------------------------------------------ questions
def look_for(w, q):
    """What has to be read to answer a question: the pages, which the model picks from the index, and the studies and treatments that its searches find."""
    o = next(iter(ask_list(w.system, f"""QUESTION: {q}

THE PAGES OF THE WIKI
{w.overview()}

What has to be read to answer this? Take the question as its asker means it: "what works" asks for treatments and what they did, "why" for causes, "where" for countries.
Return a list with one object: {{"pages": ["<name of a page as given>"], "searches": ["<4 to 10 words>"]}}
"pages": at most 5, the most useful first.
"searches": at most 8, for the single studies that would decide the question, in the words such a study would use: the treatment, the outcome, the country. They must differ from each other.""", "wiki_ask_plan", 12000)), {})
    hits = [h for s in [q] + [str(s) for s in o.get("searches") or []][:8] for h in map_search.search(w.map, s, 5, ["study", "treatment"])]
    near = [h["id"].removeprefix("wiki/")[:-3] for h in map_search.search(w.map, q, 6, ["page"])]
    pages = [n for n in dict.fromkeys([str(n).strip().removesuffix(".md") for n in o.get("pages") or []][:5] + near) if n in w.pages and n != f"answers/{slug(q)}"]
    return pages[:5], list({h["id"]: h for h in hits}.values())


def ask(w, q):
    """Answer a question from the wiki and the map: the index first, then the pages and studies it leads to. A script checks refs and numbers, and each sentence is
    compared with the records once more. The answer becomes a page, the pages it drew on link to it, and the next question can find it."""
    drew, hits = look_for(w, q); by_doi = {str(s["doi"]).lower(): r for r, s in w.studies.items() if s.get("doi")}
    found = "\n\n".join(["PAGES"] + [body(w.pages[n]) for n in drew] + ["SINGLE STUDIES"] + [w.record(h["id"]) for h in hits if h["kind"] == "study"] +
                        ["TREATMENTS"] + [f"[{by_doi[h['doi'].lower()]}] {h['cite']}. {h['text']}" for h in hits if h["kind"] == "treatment" and h["doi"].lower() in by_doi])
    name, why = f"answers/{slug(q)}", ""
    for tag in ("wiki_ask", "wiki_ask_again"):
        ans = clean(LS.ask(w.system, f"QUESTION: {q}\n\nWHAT WAS FOUND\n{found}\n\nAnswer in at most 300 words, with refs like [E12] for every statement: the answer "
                           f"first, then the studies that decide it, each with its country and what people were given, then what speaks against it; say plainly what is not known. A study that does not bear on the question stays out. "
                           f"Begin with '# {q}'. Return only the page in Markdown." + (f"\n\nA script refused the last try: {why}." if why else ""), tag, 24000)[0])
        alien = refs(ans) - set(w.studies) | set(re.findall(r"\b[A-DF-Z]\d+(?=[\],])", ans)); known = found + "\n" + "\n".join(map(w.record, by_number(refs(ans) & set(w.studies))))
        strange = sorted(n for n in numbers(ans.split("\n", 1)[-1]) if not printed(n, known))
        why = "it was empty or named no study" if not refs(ans) else f"refs that are no study of the map: {', '.join(sorted(alien))}" if alien else f"numbers the sources do not print: {', '.join(strange)}" if strange else ""
        if not why:
            break
    else:
        raise SystemExit(f"no usable answer: {why}")
    w.pages[name] = ans
    said = second_look(w, name, [{"find": "", "replace": s, "why": ""} for _, s in w.statements([name]) if refs(s)], "\n".join(map(w.record, by_number(refs(ans)))), known)[1]
    for n in drew[:4]:
        w.see_also(n, name)
    w.save()
    w.log("question", q, [f"[the answer]({name}.md), {len(refs(body(w.pages[name])))} studies cited, linked from {', '.join(drew[:4]) or 'no page'}"] + said)
    return body(w.pages[name])


def main():
    w, what = Wiki(sys.argv[1]), sys.argv[2]
    if what == "build":
        build(w, sys.argv[4] if len(sys.argv) > 4 else None)
    elif what == "take_in":
        got = take_in(w, json.loads(Path(sys.argv[3]).read_text(encoding="utf-8")))
        Path(sys.argv[3]).with_suffix(".done.json").write_text(json.dumps(got, ensure_ascii=False, indent=1), encoding="utf-8")
        for g in got:
            print(g["ref"], g["short"], "|", g["read"], "|", "; ".join(f"{d['page']} ({len(d['made'])} changes)" for d in g["done"]))
    elif what == "ask":
        print(ask(w, sys.argv[3]))
    if what != "check":
        print(map_search.build_index(w.map), "entries in the search index")
    c = w.check()
    print("WIKI", len(w.pages), "pages;", c["cited"], "of", c["studies"], "studies cited;", len(c["dead links"]), "dead links;", len(c["pages nobody links to"]), "pages nobody links to;", len(c["long pages"]), "long pages")


if __name__ == "__main__":
    main()
