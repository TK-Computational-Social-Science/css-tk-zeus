"""Two-stage pairwise (Bradley-Terry) review of research ideas: a screen, then per-element finals.

Sits next to the other idea-scoring tracks of css-tk-zeus:
    python/src/zeus/idea_scoring/
        embedding_novelty/   Bandel: nearest arXiv papers + novelty score     -> --papers
        evidence_based/      Attila: strengths / weaknesses (+ per-paper)     -> --notes, --screen-reject
        pairwise_bt/         this file
It reads their output folders as they are (old formats of commit d2ddc18 and the list format added on 2026-12-17).

CHANGES AFTER THE PRELIMINARY RUN (2026-12-17, Yujin; full write-up in README.md next to this file)
  The 17 test ideas (tests/idea_test_set/affective_polarization/tk-glm) went through Attila's reviewer, stage 1
  and stage 2 (judges tk-qwen, tk-gemma). What happened, and what changed here:
  1. Stage 1 (BT only) dropped 5 ideas but kept T01, T02, T04 (intended quality 1, 2, 4), while Attila's
     keep/reject matched the answer key for 16 of 17 ideas. -> --screen-reject: an idea is also dropped when the
     reviewer rejected it. Written to rule.json before any call, like the BT rule. Off unless given.
  2. Stage-2 validity correlated .92 with overall: the judges did not separate them. -> validity is no longer a
     default element (still available with --elements).
  3. The novelty BT with Bandel's papers matched intended quality best (.85 over the 9 good ideas), but many of
     the papers were off-topic, so it was unclear whether the papers or the judges' own knowledge did the work.
     -> ablation novelty_no_papers (same prompt, no papers), reported next to novelty, as overall_no_notes is.
  4. Bandel's combination_evidence papers come through a mechanism label that was wrong for several ideas;
     his semantic_nearest papers (nearest to the idea's own text) were on topic. -> --paper-list defaults to
     semantic_nearest (was: both lists merged).
  5. Attila's notes were paragraphs that had to be split by regex; a "Minor notes:" label slipped through to the
     judges for the two top-ranked ideas (fixed by hand, then re-run). -> his reviewer now returns lists of 3
     points + a separate severity list, used as they are; the regex split stays only for older runs.
  6. tk-qwen chose the first-shown idea 65% of the time and gave the same winner in both orders 70% of the time.
     -> judges below 70% and runs with fewer than 3 judges are flagged in summary.md, not only on the console.
  7. Rate limits reported inside HTTP 400 (GenAI4Science) are now retried in zeus/llm.py itself, so the local
     retry wrapper that was here is gone.
  8. Verification run: both judges often gave a different winner when only the order changed, mostly for pairs
     of similar ideas, and in stage-2 overall even for pairs far apart (65% same winner). When a judge cannot
     tell, it falls back on the position. -> prompt v2: overall asks one concrete question (which idea more
     likely produces a real change in the goal direction), every task asks the judge to compare first and
     decide after, and "tie" is allowed (scored as half a win). Run on 2026-12-18 on the same 10 survivors:
     the share of first-shown winners fell (tk-qwen 73% -> 40%, tk-gemma 70% -> 57% in overall), the judges
     agreed more, close pairs got more consistent in novelty and soundness; ties were rare (1%). v2 is the
     default since 2026-12-18; --prompt v1 gives the old prompts. Stage 1 has not been run with v2 yet.
  10. 2026-12-18, after the v2 run: the v2 questions mixed several criteria with "do not consider ..." lists,
      and v2's overall excluded novelty, while the test set's quality among good ideas is mostly novelty
      ("tested many times" = 5, "never applied this directly" = 10). -> prompt v3 (the default): overall is
      the plain pairwise question of the comparative-judgment literature ("Which of these two research ideas
      is better?"); three elements, each one plain question taken from Zeus's idea_review rubric, with no
      exclusion lists: soundness, originality (gets Bandel's papers) and interpretability (= construct
      validity of the manipulation: could an effect be attributed to the proposed mechanism?). Zeus's grant-
      committee role; compare briefly, then A or B (no tie: judges used it 1% of the time). v1/v2 still work.
  9. No real test-retest yet: most answers of the verification run came from the call log. -> --retest N asks
     every call again as a new Zeus replicate (fresh answers, same prompts); --tag NAME writes the results to
     idea_bt/stage1_NAME / stage2_NAME, so earlier results are kept.

Plan agreed by the Zeus team on 2026-12-16. Literature check: pairwise_comparison/08_two_stage_plan_check.md
("[08 §x]"); general design: 06_design_for_zeus.md ("[06 §x]").

STAGE 1 (screen)
  Every idea vs every idea (above 25 ideas: >= 12 random opponents each), both orders, all judges. One overall
  question, idea text only. Drops ideas that are clearly among the weakest, by a rule written to
  stage1/rule.json BEFORE any call [08 §1]:
      K = round(drop_share x n ideas); drop an idea if P(it is among the K weakest) >= drop_p
      over bootstrap resamples. Unsure ideas stay (buffer). stage1/survivors.csv can be edited by hand.
      With --screen-reject ATTILA_RUN: also drop an idea that the reviewer rejected (at least half of its
      valid reviews say "reject"). Only the keep/reject decision is read, never the 1-5 scores.
STAGE 2 (finals, survivors only, fitted on stage-2 data only [08 §1])
  One prompt per element, one BT per element [08 §2]. Prompt v3 (default since 2026-12-18), one plain question each:
      overall           "Which of these two research ideas is better?"  + Attila's notes  -> the final ranking
      soundness         the sounder, more plausible mechanism            + Attila's notes
      originality       the more novel and creative mechanism            + Bandel's nearest papers [08 §4]
      interpretability  could an effect be attributed to the mechanism   + Attila's notes
  (--prompt v1/v2: elements overall, soundness, novelty, validity with the earlier wording.)
  Ablations (on by default, --no-ablation turns them off):
      overall_no_notes        = the overall question without notes (the stage-1 prompt; free from the call log)
      originality_no_papers   = the originality question without the papers (novelty_no_papers in v1/v2)
  Reported: rank correlation with vs without notes / papers; Spearman between elements, flagged above .8 (then
  report them as one) [08 §2].

INPUTS
  WORK_DIR        output folder; also holds the call log (calls.jsonl). A Zeus run folder works as is.
  --ideas-csv     ideas: Zeus ideas.csv or the test-set ideas.csv (idea_id, title, [intuition], mechanism,
                  description, predicted_direction; other columns such as intended_quality or flaw are never
                  read). Also .json/.jsonl. Default WORK_DIR/ideas.csv.
  --study         study YAML: dv_name, goal, survey_question; optional concept_definition, response_options,
                  direction_note, treatment_words, set_direction_to_goal. Not validated by Zeus, so the
                  test-set studies without response options work. Default WORK_DIR/study.yaml.
                  studies/affective_polarization.yaml is the one for tests/idea_test_set/affective_polarization.
  --notes         Attila's evidence_based output, any of:
                    the run folder (ideas_review_<time>Z/): uses combined_ideas.json if present, else
                    reviews_raw.jsonl, else reviews.csv (+ comparisons.csv)
                    combined_ideas.json / .jsonl, reviews_raw.jsonl, reviews.csv
                  or a generic file: CSV (idea_id, kind, text) or JSON [{"idea_id", "strengths", "weaknesses"}].
                  Several reviewers/replicates per idea: the first by (model, replicate), or --notes-model.
                  Equalized for every idea [08 §3]: Attila's point lists (strength_points, weakness_points;
                  runs before 2026-12-17: paragraphs split into points by regex); the first k strengths and k
                  weaknesses (k = smallest count over the ideas, at most --n-points), each cut to --point-words
                  words; "FATAL FLAW" / "Minor:" labels and numbers like "7/10" removed; authority words
                  ("well-established", ...) flagged. --keep-labels shows the severity ([fatal], [minor], ...).
                  Attila's 1-5 scores are never read; his keep/reject only with --screen-reject (stage 1).
  --papers        Bandel's embedding_novelty output: the reports/ folder (uses
                  idea_neighbor_abstracts_by_novelty.csv, else idea_neighbor_abstracts.csv) or one such CSV.
                  Default list: semantic_nearest (nearest to the idea's own text); --paper-list
                  combination_evidence, or all (both merged by rank, deduplicated by arxiv_id). Judges see
                  title and abstract only. Bandel's novelty,
                  verdict and mechanism (novelty_ranking_all_ideas.csv) and the max cosine are written as
                  lit_* columns next to the BT result and never shown to judges. Its intended_quality column
                  (the answer key) is never read.

USAGE
  python bt_two_stage.py sim [--out DIR]                            offline: fake ideas + fake judges
  python bt_two_stage.py stage1 WORK_DIR --judges J1 J2 J3 [--ideas-csv F --study F] [--screen-reject ATTILA]
  python bt_two_stage.py stage2 WORK_DIR --judges J1 J2 J3 --notes ATTILA --papers BANDEL [--show-prompt]
  Judges are names from Zeus's models.yaml (e.g. tk-qwen tk-gemma tk-mistral tk-deepseek; team choice TBD).
  Use the same judges in both stages, and preferably not the model that wrote the ideas or the notes.
  Options: --elements ... --no-ablation --ideas ID ... --drop-share --drop-p --screen-reject --novelty-context --paper-list
           --notes-model --n-points --point-words --n-papers --abstract-words --keep-labels
           --zeus DIR --models PATH --env PATH --max-calls N --workers N --seed N --boot B
  See --help for each. Re-runs reuse logged answers for free.

Needs numpy, pandas, scipy, pyyaml, requests and the zeus package (found automatically inside the repo).
"""
from __future__ import annotations

import argparse
import inspect
import io
import itertools
import json
import random
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import optimize, special
from scipy import stats as st

HERE = Path(__file__).resolve().parent
SEED = 20261216
ALPHA = 0.25                        # ridge on strengths: s ~ N(0, 2^2)  [06 §5]
B_BOOT = 1000
MAX_ATTEMPTS = 3                    # first ask + 2 re-asks  [06 §5]
FULL_MAX, OPPONENTS = 25, 12        # every pair up to 25 ideas; else >= 12 random opponents each  [06 §4]
DROP_SHARE, DROP_P = 0.30, 0.50     # stage-1 rule defaults; the team fixes them before the run
# PRELIMINARY RUN (2026-12-18): with 3 + 3 points of uneven length (17-30 words each) the overall ranking matched
# intended quality less well than in the first run (2 + 2). Notes are now 2 numbered strengths + 2 numbered
# weaknesses, so that no idea and no side gets more text, and more of the judge's attention, than another. Equal
# length comes from the reviewer (Attila's prompt asks for exactly 20 words per point), NOT from cutting here:
# cutting to one length cut most points mid-sentence and lost the key clause. The spread is reported in summary.md.
# --n-points 3: the 2026-12-17 notes.
N_POINTS, POINT_WORDS = 2, 40       # notes: at most 2 strengths + 2 weaknesses; 40 words is only a safety cap
N_PAPERS, ABSTRACT_WORDS = 3, 80
MERGE_RHO = 0.8                     # elements correlating above this are reported as one [08 §2]

ELEMENTS = ("overall", "soundness", "validity", "novelty", "originality", "interpretability")
# PRELIMINARY RUN (2026-12-17): validity correlated .92 with overall (judges did not separate them), so it is
# left out by default; 3 elements also cost 25% fewer calls than 4.
DEFAULT_ELEMENTS_V2 = ("overall", "soundness", "novelty")
# 2026-12-18: prompt v3 elements, one plain question each (see QUESTIONS_V3). "Do it work / is it new / can a result
# be interpreted": promise and contribution overlap with these, quality (generalization) was too broad.
DEFAULT_ELEMENTS = ("overall", "soundness", "originality", "interpretability")
PAPER_TASKS = ("novelty", "originality")    # these get Bandel's papers; the others get Attila's notes
NO_NOTES = "overall_no_notes"       # ablation: identical to the stage-1 prompt
NO_PAPERS = "novelty_no_papers"     # ablation: the novelty prompt without the papers (added 2026-12-17)
BASE_TASK = {NO_NOTES: "overall", NO_PAPERS: "novelty", "originality_no_papers": "originality"}
DEFAULT_PAPER_LIST = "semantic_nearest"   # see load_papers
MIN_CONSISTENCY = 0.70              # same winner in both orders below this: flag the judge [06 §3]
IDEA_FIELDS = (("Title", "title"), ("Intuition", "intuition"), ("Mechanism", "mechanism"),
               ("Description", "description"), ("Predicted direction", "predicted_direction"))

SYSTEM = ("You are an expert reviewer of survey-experiment research ideas in the social sciences. You help decide "
          "which ideas deserve space on an expensive national survey (like TESS).")

HEAD = """The study wants to {goal} "{dv_name}".
{study_block}

Respondents read a short text (about {words} words) and then answer the outcome question; a control group reads nothing."""

CRITERIA = {
    "overall": """Judge which idea is the STRONGER research idea for this goal.
"Stronger" means, in order of importance:
1. Soundness: a clear and plausible causal mechanism by which the short text would change the measured attitude in the goal direction.
2. Validity: a result would reflect a real change in the attitude, not a demand effect, a survey artifact or an effect that cannot be interpreted, and it would generalize beyond this survey.
3. Originality and contribution: a new mechanism or angle that others would build on, rather than a well-known treatment repeated.
An idea that requires deceiving respondents about facts or could harm them is weaker than any idea that does not.""",
    "soundness": """Judge ONLY soundness: which idea has the clearer and more plausible causal mechanism by which the short text would change the measured attitude in the goal direction?
Do NOT consider how new or original the idea is, and do NOT consider measurement problems such as demand effects; those are judged separately.""",
    "validity": """Judge ONLY validity: if each study found the predicted effect, which result would more clearly reflect a real change in the attitude (not a demand effect, a survey artifact or an effect that cannot be interpreted), and would more likely generalize beyond this survey?
Do NOT consider how likely the effect is or how new the idea is; those are judged separately.""",
    "novelty": """Judge ONLY novelty: which idea uses a mechanism or angle that is less like already published work, and that others would build on?
Do NOT consider whether the idea would work or how well it could be measured; those are judged separately. Unusual wording alone is not novelty.""",
}

# PRELIMINARY RUN (2026-12-17, after the verification run): with the v1 prompts both judges often picked the
# first-shown idea when the two were close; stage-2 overall gave the same winner in both orders for only 65% of
# pairs that are far apart in quality. Prompt v2 (the default since the 2026-12-18 run; see README.md):
#   1. overall asks one concrete question instead of a ranked list of criteria (novelty is its own element);
#   2. the judge compares the two ideas first and decides after (the "comparison" field comes before "winner");
#   3. "tie" is allowed and counts as half a win for each, so a forced guess no longer adds noise.
PROMPT_VERSIONS = ("v1", "v2", "v3")
OVERALL_V2 = """Question: if both studies were run on a national sample exactly as described, which idea is MORE LIKELY to produce a real change in the measured attitude in the goal direction?
"Real" means a change in the attitude itself, not a demand effect, a survey artifact or an effect that cannot be interpreted.
Novelty is judged separately: do not consider it here.
An idea that requires deceiving respondents about facts or could harm them loses to any idea that does not."""

# PRELIMINARY RUN (2026-12-18): prompt v3. The v1/v2 questions listed several criteria and "do not consider ..."
# exclusions, and v2's overall left novelty out although the test set's quality among good ideas is mostly novelty.
# v3: Zeus's role (idea_review prompt), one plain question per element taken from Zeus's rubric, overall as the plain
# pairwise question of the comparative-judgment literature, no exclusion lists, a brief comparison, then A or B.
SYSTEM_V3 = ("You are a prestigious experimental social sciences professor serving on a grant committee that "
             "allocates limited funds for projects that collect survey-experimental data (like TESS). The "
             "applications are concise by design and focus only on the research idea.")
HEAD_V3 = """This grant call wants to {goal} "{dv_name}".
{study_block}

Respondents read a short text (about {words} words) and then answer the outcome question; a control group reads nothing."""
QUESTIONS_V3 = {
    "overall": "Which of these two research ideas is better?",
    "soundness": ("Which idea has the sounder mechanism, the more plausible reason why reading the text would change "
                  "the measured attitude?"),
    "originality": "Which idea proposes the more novel and creative mechanism?",
    "interpretability": ("If each study found the predicted effect, which result could be attributed more clearly to "
                         "the proposed mechanism?"),
}
SOURCE_V3 = {"notes": "Each idea comes with notes from an independent reviewer.",
             "papers": "Each idea comes with the closest published work that a literature search found.",
             "comparisons": "Each listed paper comes with a reviewer's note on the idea relative to that paper."}
TAIL_V3 = """{question}
Briefly compare the two ideas in 2 to 4 sentences, then answer.
Reply with JSON only: {{"comparison": "<2 to 4 sentences>", "winner": "A" or "B"}}"""

SOURCE = {
    "notes": "Each idea comes with notes from an independent reviewer. The notes may be incomplete or wrong: judge the "
             "ideas themselves and use the notes only as pointers.",
    "papers": "Each idea comes with the closest published work that a literature search found. The search may have "
              "missed relevant work, and similar papers may be listed for both ideas.",
    "comparisons": "For each listed paper, an independent reviewer noted one strength and one weakness of the idea "
                   "relative to that paper. These notes may be wrong: judge the ideas themselves.",
}

TAIL = """Do NOT reward length or detail for its own sake, jargon, or claims of large effects without a mechanism. Do not let the order in which the ideas are shown influence you.

{block_a}

{block_b}

Reply with JSON only: {{"reason": "<one sentence>", "winner": "A" or "B"}}"""

TAIL_V2 = """Do NOT reward length or detail for its own sake, jargon, or claims of large effects without a mechanism. Do not let the order in which the ideas are shown influence you.

{block_a}

{block_b}

First compare the two ideas on the question above, point by point, in 2 to 4 sentences. Only then decide.
If the two are about equally strong, or you cannot tell them apart, answer "tie" instead of guessing.
Reply with JSON only: {{"comparison": "<2 to 4 sentences>", "winner": "A", "B" or "tie"}}"""

_SCORE_WORD = r"(?:(?:score|rating|grade|rated|scored)\s*[:=]?\s*)"
SCORE_PATTERNS = [r"\(\s*" + _SCORE_WORD + r"?\d+(?:\.\d+)?\s*(?:/\s*\d+|out of \d+)?\s*\)",     # "(rated 8/10)", "(7)"
                  _SCORE_WORD + r"?\b\d+(?:\.\d+)?\s*(?:/|out of)\s*10\b",                     # "rated 8/10", "7 out of 10"
                  r"\b(?:score|rating|grade)\s*[:=]\s*\d+(?:\.\d+)?\b"]                         # "score: 7"
AUTHORITY_WORDS = ("well-established", "well established", "experts agree", "widely accepted", "well known",
                   "well-known", "groundbreaking", "seminal", "proven", "landmark", "highly cited")
# Severity labels in Attila's paragraphs (his system prompt asks for "FATAL FLAW"). They act like a verdict,
# so by default they are removed and only the content stays [08 §3].
LABEL_RE = re.compile(r"\b(?:no fatal flaws?\.?|notable\s*(?:\(non-fatal\)\s*)?weaknesses\s*:|"
                      r"(?:fatal|secondary|major|minor|other)(?:\s+[a-z-]+)?\s*(?:\([^)]*\))?\s*:)", re.I)   # "Minor notes:", "FATAL FLAW (Method):"
NEVER_READ = ("intended_quality", "flaw", "flaw_or_strength", "grader_grade", "grader_expected")   # answer keys


# --- 1. inputs -----------------------------------------------------------------------------------

def load_study(path: Path) -> dict:
    import yaml
    with open(path, encoding="utf-8") as f:
        s = yaml.safe_load(f)
    missing = [k for k in ("dv_name", "goal", "survey_question") if not s.get(k)]
    if missing:
        raise SystemExit(f"{path}: missing {', '.join(missing)}")
    s["goal"] = str(s["goal"]).strip().lower()
    s.setdefault("study_id", path.stem)
    return s


def study_block(s: dict) -> str:
    """As in Zeus's prompts; definition and response options are left out when the study file lacks them."""
    out = [f"You are studying {s['dv_name']}."]
    if s.get("concept_definition"):
        out.append(f"Definition: {str(s['concept_definition']).strip()}")
    out.append(f"Outcome question: {str(s['survey_question']).strip()}")
    if s.get("response_options"):
        out.append("Response options: " + "; ".join(f"{i + 1} = {o}" for i, o in enumerate(s["response_options"])))
    if s.get("direction_note"):
        out.append(str(s["direction_note"]).strip())
    return "\n".join(out)


def load_ideas(path: Path, study: dict) -> pd.DataFrame:
    """Zeus ideas.csv or Attila/Bandel's test-set ideas.csv (+ .json/.jsonl). Only content fields are kept."""
    if path.suffix.lower() == ".jsonl":
        rows = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]
    elif path.suffix.lower() == ".json":
        rows = json.loads(path.read_text(encoding="utf-8"))
        rows = rows.get("ideas", [rows]) if isinstance(rows, dict) else rows
    else:
        rows = pd.read_csv(path, dtype=str, keep_default_na=False).to_dict("records")
    df = pd.DataFrame([{k: str(r.get(k) or "").strip() for k in ("idea_id", "model")} |
                       {k: str(r.get(k) or "").strip() for _, k in IDEA_FIELDS} for r in rows])
    if (df["idea_id"] == "").any():
        df.loc[df["idea_id"] == "", "idea_id"] = [f"idea_{i + 1:03d}" for i in np.flatnonzero(df["idea_id"] == "")]
    df = df[df["title"] != ""].drop_duplicates("idea_id").reset_index(drop=True)
    if study.get("set_direction_to_goal"):
        df["predicted_direction"] = study["goal"]
    df["idea"] = df.apply(lambda r: "\n".join(f"{lab}: {r[k]}" for lab, k in IDEA_FIELDS if r[k]), axis=1)
    return df


def _read_table(path: Path) -> pd.DataFrame:
    """CSV or TSV; leading '#' metadata lines (Bandel's frozen reports) are skipped, not parsed as comments."""
    lines = path.read_text(encoding="utf-8-sig").splitlines(keepends=True)
    while lines and lines[0].lstrip().startswith("#"):
        lines.pop(0)
    df = pd.read_csv(io.StringIO("".join(lines)), dtype=str, sep=None, engine="python", keep_default_na=False)
    df.columns = [c.strip().lower() for c in df.columns]
    return df


def _pick(df: pd.DataFrame, *names, required=True):
    for n in names:
        if n in df.columns:
            return n
    if required:
        raise SystemExit(f"column not found: one of {', '.join(names)} (have: {', '.join(df.columns)})")
    return None


def _split_top_level(s: str, sep=";") -> list[str]:
    """Split on sep outside parentheses and quotes."""
    out, buf, depth, quote = [], [], 0, None
    for ch in s:
        if quote:
            quote = None if ch == quote else quote
        elif ch in "'\"‘“" and (not buf or buf[-1] in " ("):
            quote = {"‘": "’", "“": "”"}.get(ch, ch)
        elif ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(0, depth - 1)
        elif ch == sep and depth == 0:
            out.append("".join(buf))
            buf = []
            continue
        buf.append(ch)
    return out + ["".join(buf)]


SENTENCE_END = re.compile(r"(?<=[a-z0-9)'\"’”])\.\s+(?=[A-Z])")


def split_paragraph(text: str, keep_labels: bool = False) -> list[str]:
    """One review paragraph -> points: at severity labels, at (1) (2) ..., at top-level ';', and at sentence
    ends (Attila's reviews use either ';' lists or one sentence per point)."""
    text = LABEL_RE.sub((lambda m: "\n" + m.group(0).strip()) if keep_labels else "\n", text)
    text = re.sub(r"(?:^|[\s;])\(\d+\)\s*", "\n", text)
    pts = []
    for seg in text.split("\n"):
        for part in _split_top_level(seg):
            pts += [re.sub(r"^\s*(?:and|also)\s+", "", p).strip(" ;,") for p in SENTENCE_END.split(part)]
    return [p[0].upper() + p[1:] for p in pts if len(p.split()) >= 3]


def split_points(x, keep_labels: bool = False) -> list[str]:
    """A list stays a list; a string is split at new lines / ' | ' (Attila joins reviews with ' | '), then
    each piece into points."""
    if isinstance(x, str) and x.strip().startswith("["):
        try:
            x = json.loads(x)
        except ValueError:
            pass
    if isinstance(x, (list, tuple)):
        parts = [str(p) for p in x]
    else:
        parts = [p for chunk in re.split(r"\n+|\s+\|\s+", str(x or "")) for p in split_paragraph(chunk, keep_labels)]
    return [re.sub(r"^\s*(?:[-*•]|\d+[.)])\s*", "", p).strip() for p in parts if str(p).strip()]


def _drop_labels(t: str, keep_labels: bool = False) -> str:
    """A list item should carry no severity label any more; remove one if the model wrote it anyway."""
    t = str(t or "").strip()
    if not keep_labels:
        t = LABEL_RE.sub("", t).strip(" ;,-:")
    return t[:1].upper() + t[1:]


def clean_point(t: str, max_words: int) -> str:
    for p in SCORE_PATTERNS:
        t = re.sub(p, "", t, flags=re.I)
    t = re.sub(r"\s+([,;.])", r"\1", re.sub(r"\s+", " ", t))
    t = re.sub(r"[,;]+\.", ".", re.sub(r"([,;])\1+", r"\1", t))
    w = t.strip(" ;,").split()
    return " ".join(w[:max_words]) + (" ..." if len(w) > max_words else "")


def _norm_id(x) -> str:
    s = str(x if x is not None else "").strip()
    return "" if s.lower() in ("", "none", "nan") else s


def _points(d: dict) -> dict:
    """The list fields of Attila's reviewer (since 2026-12-17); empty lists for older runs."""
    return {k: list(d.get(k) or []) for k in ("strength_points", "weakness_points", "weakness_severity")}


def _evaluations_from_attila(path: Path) -> tuple[list[dict], str]:
    """Attila's evidence_based output -> list of evaluations
    {idea_id, model_key, repeat_idx, strengths: str, weaknesses: str, strength_points, weakness_points,
     weakness_severity (lists; empty before 2026-12-17), comparisons: [{id, title, strengths, weaknesses}]}."""
    if path.is_dir():
        for name in ("combined_ideas.json", "combined_ideas.jsonl", "reviews_raw.jsonl", "reviews.csv"):
            if (path / name).exists():
                return _evaluations_from_attila(path / name)
        raise SystemExit(f"{path}: no combined_ideas.json, reviews_raw.jsonl or reviews.csv")
    name = path.name.lower()
    evals = []
    if name.startswith("combined_ideas"):
        data = ([json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]
                if name.endswith(".jsonl") else json.loads(path.read_text(encoding="utf-8")))
        for d in data:
            iid = _norm_id(d.get("original_idea_id")) or _norm_id(d.get("idea_id"))
            for e in d.get("evaluations") or []:
                evals.append(dict(idea_id=iid, model_key=str(e.get("model_key", "")), repeat_idx=int(e.get("repeat_idx", 0)),
                                  strengths=e.get("strengths") or "", weaknesses=e.get("weaknesses") or "",
                                  comparisons=e.get("comparisons") or [], **_points(e)))
        return evals, path.name
    if name.endswith(".jsonl"):                                    # reviews_raw.jsonl, as Attila's analyzer reads it
        dedup = {}
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                dedup[(str(r.get("idea_id")), str(r.get("model_key")), int(r.get("repeat_idx") or 0),
                       str(r.get("compared_to_id") or ""))] = r          # latest attempt wins
        groups = {}
        for r in dedup.values():
            if not r.get("schema_valid"):
                continue
            pr = r.get("parsed_review") or {}
            iid = _norm_id(r.get("original_idea_id")) or _norm_id(r.get("idea_id"))
            g = groups.setdefault((iid, str(r.get("model_key")), int(r.get("repeat_idx") or 0)),
                                  dict(strengths="", weaknesses="", comparisons=[], seen=set(), **_points({})))
            g["strengths"] = g["strengths"] or str(pr.get("strengths") or "").strip()
            g["weaknesses"] = g["weaknesses"] or str(pr.get("weaknesses") or "").strip()
            if not g["strength_points"]:
                g.update(_points(pr))
            for c in pr.get("comparisons") or []:
                cid = str(c.get("compared_to_id") or "").strip() if isinstance(c, dict) else None
                if cid is not None and cid not in g["seen"]:
                    g["seen"].add(cid)
                    g["comparisons"].append(c)
        for (iid, mk, rep), g in groups.items():
            evals.append(dict(idea_id=iid, model_key=mk, repeat_idx=rep, strengths=g["strengths"],
                              weaknesses=g["weaknesses"], comparisons=g["comparisons"], **_points(g)))
        return evals, path.name
    df = _read_table(path)                                         # reviews.csv (+ comparisons.csv next to it)
    cmp = {}
    cp = path.with_name("comparisons.csv")
    if cp.exists():
        for _, c in _read_table(cp).iterrows():
            cmp.setdefault((c["idea_id"], c.get("model_key", ""), c.get("repeat_idx", "0")), []).append(
                dict(compared_to_id=c["compared_to_id"], compared_to_title=c["compared_to_title"],
                     strengths=c["strengths"], weaknesses=c["weaknesses"]))
    for _, r in df.iterrows():
        if r.get("error", "").strip() or r.get("schema_valid", "true").lower() == "false":
            continue
        key = (r["idea_id"], r.get("model_key", ""), r.get("repeat_idx", "0"))
        evals.append(dict(idea_id=r["idea_id"].strip(), model_key=key[1], repeat_idx=int(key[2] or 0),
                          strengths=r["strengths"], weaknesses=r["weaknesses"], comparisons=cmp.get(key, []),
                          **_points({})))                     # reviews.csv: points joined by " | ", split below
    return evals, path.name + (" + comparisons.csv" if cmp else "")


def _is_attila(path: Path) -> bool:
    if path.is_dir() or path.name.lower().startswith(("combined_ideas", "reviews_raw")):
        return True
    if path.suffix.lower() == ".csv":
        cols = set(_read_table(path).columns)
        return {"strengths", "weaknesses"} <= cols and ("model_key" in cols or "schema_valid" in cols)
    return False


def load_notes(path: Path, keep_labels=False, model=None):
    """{idea_id: {"strengths": [points], "weaknesses": [points], "comparisons": [...]}} and info for the summary."""
    split = lambda v: split_points(v, keep_labels)  # noqa: E731
    notes, info = {}, dict(source=path.name, ignored={}, reviewers={}, formats={})
    if _is_attila(path):
        evals, info["source"] = _evaluations_from_attila(path)
        if model:
            evals = [e for e in evals if e["model_key"] == model]
        for e in sorted(evals, key=lambda e: (e["idea_id"], e["model_key"], e["repeat_idx"])):
            if not str(e["strengths"]).strip() or not str(e["weaknesses"]).strip():
                info["ignored"]["empty review"] = info["ignored"].get("empty review", 0) + 1
            elif e["idea_id"] in notes:
                info["ignored"]["further reviews of the same idea"] = info["ignored"].get("further reviews of the same idea", 0) + 1
            else:
                # PRELIMINARY RUN (2026-12-17): splitting Attila's paragraphs by regex let a "Minor notes:" label
                # through to the judges. His reviewer now returns point lists; they are used as they are, and the
                # regex split is only a fallback for runs made before that change.
                if e["strength_points"] and e["weakness_points"]:
                    fmt = "point lists"
                    sev = e["weakness_severity"] + [None] * len(e["weakness_points"])
                    st_, wk = ([_drop_labels(x, keep_labels) for x in e[k]] for k in ("strength_points", "weakness_points"))
                    if keep_labels:
                        wk = [f"[{v}] {x}" if v else x for x, v in zip(wk, sev)]
                else:
                    fmt = "paragraphs split by regex (run made before 2026-12-17)"
                    st_, wk = split(e["strengths"]), split(e["weaknesses"])
                info["formats"][fmt] = info["formats"].get(fmt, 0) + 1
                notes[e["idea_id"]] = dict(strengths=[x for x in st_ if x], weaknesses=[x for x in wk if x],
                                           comparisons=[dict(id=str(c.get("compared_to_id") or "").strip(),
                                                             title=str(c.get("compared_to_title") or "").strip(),
                                                             strengths=split_points(c.get("strengths")),
                                                             weaknesses=split_points(c.get("weaknesses")))
                                                        for c in e["comparisons"]])
                info["reviewers"][e["model_key"] or "?"] = info["reviewers"].get(e["model_key"] or "?", 0) + 1
        return notes, info
    if path.suffix.lower() == ".json":                             # generic JSON
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            data = [{"idea_id": k, **v} for k, v in data.items()]
        for it in data:
            it = {str(k).lower(): v for k, v in it.items()}
            notes[_norm_id(it.get("idea_id", it.get("id")))] = dict(
                strengths=split(it.get("strengths", it.get("strength", []))),
                weaknesses=split(it.get("weaknesses", it.get("weakness", []))), comparisons=[])
        return notes, info
    df = _read_table(path)                                         # generic CSV, long or wide
    idc = _pick(df, "idea_id", "id", "idea")
    kind = _pick(df, "kind", "type", "category", "label", required=False)
    if kind:
        text = _pick(df, "text", "note", "content", "point", "statement")
        for _, r in df.iterrows():
            k = r[kind].strip().lower()
            key = "strengths" if k.startswith("strength") else "weaknesses" if k.startswith("weak") else None
            if key is None:
                info["ignored"][k] = info["ignored"].get(k, 0) + 1
                continue
            notes.setdefault(r[idc].strip(), dict(strengths=[], weaknesses=[], comparisons=[]))[key] += split(r[text])
    else:
        sc, wc = _pick(df, "strengths", "strength"), _pick(df, "weaknesses", "weakness")
        for _, r in df.iterrows():
            if r[idc].strip() not in notes:
                notes[r[idc].strip()] = dict(strengths=split(r[sc]), weaknesses=split(r[wc]), comparisons=[])
    return notes, info


def load_decisions(path: Path) -> tuple[dict, str]:
    """{idea_id: [keep/reject, ...]} from Attila's run (reviews_raw.jsonl, else reviews.csv): valid reviews only,
    the latest attempt per (idea, model, replicate, compared paper). Only the decision is read."""
    if path.is_dir():
        path = next((path / n for n in ("reviews_raw.jsonl", "reviews.csv") if (path / n).exists()), None)
        if path is None:
            raise SystemExit("--screen-reject: no reviews_raw.jsonl or reviews.csv in that folder")
    latest = {}
    if path.suffix.lower() == ".jsonl":
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                pr = r.get("parsed_review") or {}
                iid = _norm_id(r.get("original_idea_id")) or _norm_id(r.get("idea_id"))
                latest[(iid, str(r.get("model_key")), int(r.get("repeat_idx") or 0), str(r.get("compared_to_id") or ""))] = \
                    pr.get("decision") if r.get("schema_valid") else None
    else:
        for _, r in _read_table(path).iterrows():
            ok = r.get("schema_valid", "true").lower() != "false" and not r.get("error", "").strip()
            latest[(r["idea_id"].strip(), r.get("model_key", ""), r.get("repeat_idx", "0"), r.get("compared_to_id", ""))] = \
                r.get("decision", "").strip().lower() if ok else None
    out = {}
    for (iid, *_), d in latest.items():
        if d in ("keep", "reject"):
            out.setdefault(iid, []).append(d)
    return out, path.name


def prepare_notes(path: Path, ids: list[str], a):
    """Same number of strengths and weaknesses for every idea, each cut to the same length [08 §3]."""
    raw, info = load_notes(path, a.keep_labels, a.notes_model)
    lacking = [i for i in ids if i not in raw or not raw[i]["strengths"] or not raw[i]["weaknesses"]]
    if lacking:
        raise SystemExit(f"{info['source']}: no strengths/weaknesses for {len(lacking)} of {len(ids)} idea(s): "
                         f"{', '.join(lacking)}.\nIt has: {', '.join(sorted(raw)) or 'none'}. Ask for a review of the "
                         "missing ideas, or restrict stage 2 with --ideas.")
    k = min(a.n_points, min(min(len(raw[i]["strengths"]), len(raw[i]["weaknesses"])) for i in ids))
    notes = {i: {key: [clean_point(p, a.point_words) for p in raw[i][key][:k]] for key in ("strengths", "weaknesses")}
             | {"comparisons": raw[i]["comparisons"]} for i in ids}
    pts = [p for i in ids for key in ("strengths", "weaknesses") for p in notes[i][key]]
    info["lengths"] = dict(words=(min(len(p.split()) for p in pts), max(len(p.split()) for p in pts)),
                           chars=(min(map(len, pts)), max(map(len, pts))), capped=sum(p.endswith(" ...") for p in pts))
    # whole words only: "proven" must not match "unproven" (a false flag in the 2026-12-17 verification run)
    flags = {i: sorted({w for p in notes[i]["strengths"] + notes[i]["weaknesses"] for w in AUTHORITY_WORDS
                        if re.search(r"(?<![\w-])" + re.escape(w) + r"(?![\w-])", p.lower())}) for i in ids}
    info.update(k=k, words={i: sum(len(p.split()) for key in ("strengths", "weaknesses") for p in notes[i][key]) for i in ids},
                cut={i: sum(len(raw[i][key]) - k for key in ("strengths", "weaknesses")) for i in ids},
                authority={i: f for i, f in flags.items() if f})
    return notes, info


def load_papers(path: Path, ids: list[str], a):
    """Nearest papers per idea (title, year, abstract; only these go to judges) + lit_* descriptive columns.
    Bandel's files have two lists per idea (combination_evidence, semantic_nearest), ranks 1-5 within each."""
    ranking = None
    if path.is_dir():
        for name in ("idea_neighbor_abstracts_by_novelty.csv", "idea_neighbor_abstracts.csv"):
            if (path / name).exists():
                ranking = path / "novelty_ranking_all_ideas.csv"
                path = path / name
                break
        else:
            raise SystemExit(f"{path}: no idea_neighbor_abstracts*.csv (Bandel's embedding_novelty/reports)")
    elif (path.parent / "novelty_ranking_all_ideas.csv").exists():
        ranking = path.parent / "novelty_ranking_all_ideas.csv"
    df = _read_table(path)
    idc = _pick(df, "idea_id", "id", "idea")
    df[idc] = df[idc].str.strip()
    title, abstract = _pick(df, "title", "paper_title"), _pick(df, "abstract", "summary")
    rank, year = _pick(df, "rank", required=False), _pick(df, "year", required=False)
    pid = _pick(df, "arxiv_id", "paper_id", "doi", required=False)
    sim, lst = _pick(df, "semantic_cosine", "cosine", "similarity", required=False), _pick(df, "list", required=False)
    # PRELIMINARY RUN (2026-12-17): Bandel's combination_evidence papers are found through the mechanism his cards
    # identify, which was wrong for several ideas (T09 and T16 got a statistical-physics model of opinion dynamics);
    # semantic_nearest (nearest to the idea's own text) was on topic. So semantic_nearest is the default; "all"
    # merges both lists as before.
    if a.paper_list and a.paper_list != "all" and lst:
        if a.paper_list not in set(df[lst]):
            raise SystemExit(f"--paper-list {a.paper_list}: not in {path.name} (lists: {sorted(set(df[lst]))})")
        df = df[df[lst] == a.paper_list]
    df["_order"] = pd.to_numeric(df[rank], errors="coerce") if rank else np.arange(len(df))
    lacking = [i for i in ids if i not in set(df[idc])]
    if lacking:
        raise SystemExit(f"{path.name}: no papers for {len(lacking)} idea(s): {', '.join(lacking)}")
    lit = {}
    if ranking is not None and ranking.exists():
        rk = _read_table(ranking).drop(columns=list(NEVER_READ), errors="ignore")      # answer key never read
        for c in ("novelty", "verdict", "mechanism"):
            if c in rk.columns:
                for i, v in zip(rk["idea_id"].str.strip(), rk[c]):
                    num = pd.to_numeric(v, errors="coerce")
                    lit.setdefault(i, {})[f"lit_{c}"] = v if pd.isna(num) else float(num)
    papers, desc = {}, {}
    for i in ids:
        g = df[df[idc] == i]
        top = g.sort_values("_order", kind="stable")
        papers[i] = [dict(id=r[pid].strip() if pid else "", title=r[title].strip(),
                          year=r[year].strip() if year else "", abstract=clean_point(r[abstract], a.abstract_words))
                     for _, r in top.drop_duplicates(pid or title).iterrows()]
        desc[i] = dict(lit.get(i, {}))
        if sim:
            desc[i]["lit_max_cosine"] = pd.to_numeric(g[sim], errors="coerce").max()
    return papers, desc, path.name


def novelty_context(papers: dict, notes: dict, ids: list[str], a) -> tuple[dict, list[str]]:
    """Per idea the list shown in the novelty prompt, with the same number of papers for every idea.
    mode papers: Bandel's top papers. comparisons / both: papers that Attila compared the idea with, in Bandel's
    order when available, each with Attila's first strength and first weakness of the idea vs that paper."""
    mode, n, out = a.novelty_context, a.n_papers, {}
    if mode == "papers":
        return {i: [dict(p, cmp_s=None, cmp_w=None) for p in papers[i][:n]] for i in ids}, []
    for i in ids:
        cmps = {c["id"]: c for c in notes[i]["comparisons"] if c["strengths"] and c["weaknesses"]}
        order = [p for p in papers.get(i, []) if p["id"] in cmps] or \
                [dict(id=c["id"], title=c["title"], year="", abstract="") for c in cmps.values()]
        out[i] = [dict(p, cmp_s=clean_point(cmps[p["id"]]["strengths"][0], a.point_words),
                       cmp_w=clean_point(cmps[p["id"]]["weaknesses"][0], a.point_words)) for p in order]
    lacking = [i for i in ids if not out[i]]
    if lacking:
        raise SystemExit(f"--novelty-context {mode}: no per-paper comparisons for {', '.join(lacking)} "
                         "(Attila's run needs --compare-csv)")
    m = min(n, min(len(v) for v in out.values()))
    return {i: v[:m] for i, v in out.items()}, [f"Novelty prompt: {m} paper(s) per idea with the reviewer's per-paper "
                                                 f"strength and weakness (mode {mode})."]


# --- 2. prompts ----------------------------------------------------------------------------------

def idea_block(label: str, idea: str, uses: tuple, ctx: dict) -> str:
    out = [f"Idea {label}:\n<<<\n{idea}\n>>>"]
    if "notes" in uses:
        n = ctx["notes"]
        out.append(f"Reviewer notes on Idea {label}:\nStrengths:\n" + "\n".join(f"{k}. {p}" for k, p in enumerate(n["strengths"], 1))
                   + "\nWeaknesses:\n" + "\n".join(f"{k}. {p}" for k, p in enumerate(n["weaknesses"], 1)))
    if "papers" in uses or "comparisons" in uses:
        lines = []
        for k, p in enumerate(ctx["papers"]):
            year = f" ({p['year']})" if p.get("year") else ""
            abstract = f": {p['abstract']}" if "papers" in uses and p.get("abstract") else ""
            lines.append(f"{k + 1}. {p['title']}{year}{abstract}")
            if "comparisons" in uses:
                lines += [f"   Reviewer, strength of Idea {label} vs this paper: {p['cmp_s']}",
                          f"   Reviewer, weakness of Idea {label} vs this paper: {p['cmp_w']}"]
        out.append(f"Closest published work found for Idea {label}:\n" + "\n".join(lines))
    return "\n".join(out)


def task_uses(task: str, ctx: dict, novelty_mode: str) -> tuple:
    if task in BASE_TASK:                       # ablations: the idea text only
        return ()
    if task in PAPER_TASKS:
        if not ctx.get("papers"):
            return ()
        return {"papers": ("papers",), "comparisons": ("comparisons",), "both": ("papers", "comparisons")}[novelty_mode]
    return ("notes",) if ctx.get("notes") else ()


def criteria(base: str, prompt: str) -> str:
    return OVERALL_V2 if prompt == "v2" and base == "overall" else CRITERIA[base]


def make_messages(study: dict, task: str, idea_a: str, idea_b: str, ctx_a=None, ctx_b=None,
                  novelty_mode="papers", prompt="v3") -> list[dict]:
    ctx_a, ctx_b = ctx_a or {}, ctx_b or {}
    uses = task_uses(task, ctx_a, novelty_mode)
    words = int(np.mean(study.get("treatment_words") or [100]))
    if prompt == "v3":
        base = BASE_TASK.get(task, task)
        if base not in QUESTIONS_V3:
            raise SystemExit(f"prompt v3 has no question for '{base}'; use one of {', '.join(QUESTIONS_V3)}")
        user = "\n\n".join([HEAD_V3.format(goal=study["goal"], dv_name=study["dv_name"], study_block=study_block(study),
                                            words=words)]
                            + [" ".join(SOURCE_V3[u] for u in uses)] * bool(uses)
                            + [idea_block("A", idea_a, uses, ctx_a), idea_block("B", idea_b, uses, ctx_b),
                               TAIL_V3.format(question=QUESTIONS_V3[base])])
        return [{"role": "system", "content": SYSTEM_V3}, {"role": "user", "content": user}]
    source = " ".join(SOURCE[u] for u in uses) or "Use only the text below."
    user = "\n\n".join([
        HEAD.format(goal=study["goal"], dv_name=study["dv_name"], study_block=study_block(study), words=words),
        criteria(BASE_TASK.get(task, task), prompt) + "\n" + source,
        (TAIL_V2 if prompt == "v2" else TAIL).format(block_a=idea_block("A", idea_a, uses, ctx_a),
                                                    block_b=idea_block("B", idea_b, uses, ctx_b))])
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]


# --- 3. design and judgments ---------------------------------------------------------------------

def idea_pairs(ids: list[str], rng: np.random.Generator) -> list[tuple[str, str]]:
    """Every pair up to FULL_MAX ideas; else random matchings until each has >= OPPONENTS opponents, connected."""
    n = len(ids)
    if n <= FULL_MAX:
        return list(itertools.combinations(ids, 2))
    pairs, deg = set(), np.zeros(n, int)
    for _ in range(10 * OPPONENTS):
        if deg.min() >= OPPONENTS:
            break
        p = rng.permutation(n)
        extra = [(p[-1], p[rng.integers(0, n - 1)])] if n % 2 else []
        for x, y in [(p[k], p[k + 1]) for k in range(0, n - 1, 2)] + extra:
            e = (min(x, y), max(x, y))
            if e not in pairs:
                pairs.add(e)
                deg[x] += 1
                deg[y] += 1
    parent = list(range(n))

    def root(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for x, y in pairs:
        parent[root(x)] = root(y)
    roots = sorted({root(i) for i in range(n)})
    for r1, r2 in zip(roots, roots[1:]):
        pairs.add((min(r1, r2), max(r1, r2)))
    return [(ids[x], ids[y]) for x, y in sorted(pairs)]


def make_jobs(task: str, ids: list[str], judges: list[str], seed: int) -> list[dict]:
    """Both orders, all judges; random call order [06 §4]. The pair set depends only on ids and seed."""
    pairs = idea_pairs(list(ids), np.random.default_rng(seed))
    jobs = [dict(task=task, stage=f"idea_bt_{task}", judge=j, first=x, second=y, pair="|".join(sorted((p, q))))
            for p, q in pairs for j in judges for x, y in ((p, q), (q, p))]
    random.Random(seed + 1).shuffle(jobs)
    return jobs


VERDICTS = {"A": "A", "B": "B", "IDEA A": "A", "IDEA B": "B", "TIE": "tie", "EQUAL": "tie"}   # tie: --prompt v2


def parse_verdict(rec, extract_json):
    """('A' | 'B' | None, reason). Anything else is missing, never a default side."""
    if rec is None or rec.get("status") != "ok":
        return None, None
    o = extract_json(rec["output"])
    if not isinstance(o, dict):
        return None, None
    why = o.get("reason") or o.get("comparison") or ""
    return VERDICTS.get(str(o.get("winner", "")).strip().upper()), (str(why).strip() or None)


def finish(J: pd.DataFrame) -> pd.DataFrame:
    J["y"] = J["picked"].map({"A": 1.0, "B": 0.0, "tie": 0.5})       # a tie is half a win for each idea
    J["winner"] = np.where(J["picked"] == "A", J["first"], np.where(J["picked"] == "B", J["second"], None))
    return J


def import_zeus(zeus_dir: Path | None):
    """The zeus package: installed, given with --zeus (repo dir), or the repo this file sits in."""
    cands = [None] + ([Path(zeus_dir) / "python" / "src", Path(zeus_dir)] if zeus_dir else []) + \
            [p for p in HERE.parents if (p / "zeus" / "llm.py").exists()] + \
            [p / "python" / "src" for p in [Path.cwd(), *Path.cwd().parents] if (p / "python" / "src" / "zeus").is_dir()]
    for c in cands:
        if c is not None:
            if not (c / "zeus" / "llm.py").exists():
                continue
            sys.path.insert(0, str(c))
        try:
            import zeus.config  # noqa: F401
            import zeus.llm  # noqa: F401
            import zeus.parsing  # noqa: F401
            import zeus.run  # noqa: F401
            return sys.modules["zeus"]
        except ImportError:
            if c is not None:
                sys.path.remove(str(c))
    raise SystemExit("cannot import the zeus package: pip install -e <repo>/python, or pass --zeus <repo dir>")


class ZeusAsker:
    """Real judges through Zeus (logged in WORK_DIR/calls.jsonl, cached, re-asked up to MAX_ATTEMPTS - 1 times).
    The Run is built directly, as Attila's runner does, so a study file without response options works."""

    def __init__(self, work_dir: Path, study: dict, a):
        self.zeus = z = import_zeus(a.zeus)
        z.config.load_dotenv(a.env)
        models = z.config.load_models(str(a.models) if a.models else None)
        unknown = [j for j in a.judges if j not in models.get("models", {})]
        if unknown:
            raise SystemExit(f"judges not in models.yaml: {', '.join(unknown)} (have: {', '.join(models.get('models', {}))})")
        self.run = z.run.Run(work_dir, study, models, None, a.max_calls, a.workers)
        self.retest = a.retest
        # PRELIMINARY RUN (2026-12-17): a wrapper here retried rate limits that GenAI4Science reports inside an
        # HTTP 400. That retry now lives in zeus/llm.py (_is_rate_limit), for every caller, so it is gone here.

    def __call__(self, jobs: list[dict], build) -> pd.DataFrame:
        chat = self.zeus.llm.chat_many
        soften = "raise_if_all_failed" in inspect.signature(chat).parameters
        rows, pending = {}, list(range(len(jobs)))
        for attempt in range(MAX_ATTEMPTS):     # a re-ask is a new request (replicate = attempt)
            kw = {"raise_if_all_failed": False} if attempt and soften else {}
            recs = chat(self.run, [dict(model=jobs[i]["judge"], stage=jobs[i]["stage"],
                                        replicate=attempt + MAX_ATTEMPTS * self.retest,   # --retest: fresh answers
                                        temperature=0.0, messages=build(jobs[i])) for i in pending], **kw)
            nxt = []
            for i, rec in zip(pending, recs):
                picked, reason = parse_verdict(rec, self.zeus.parsing.extract_json)
                rows[i] = dict(**jobs[i], picked=picked, reason=reason, attempts=attempt + 1,
                               call_id=rec.get("call_id") if rec else None,
                               status=rec.get("status") if rec else "none", error=rec.get("error") if rec else None)
                if picked is None:
                    nxt.append(i)
            print(f"  attempt {attempt + 1}: {len(pending)} calls, {len(nxt)} unreadable; new calls so far {self.run.new_calls}")
            pending = nxt
            if not pending:
                break
        J = finish(pd.DataFrame([rows[i] for i in range(len(jobs))]))
        if J["y"].notna().sum() == 0:
            raise SystemExit("no readable verdicts; first errors: " + " / ".join(map(str, J["error"].dropna().unique()[:3])))
        return J


class SimAsker:
    """Fake judges: P(first wins) = expit(delta_judge + s_first - s_second), 2% missing. Builds every prompt."""

    def __init__(self, truth: dict[str, dict[str, float]], seed: int, ties: bool = False):
        self.truth, self.rng, self.ties = truth, np.random.default_rng(seed), ties

    def __call__(self, jobs, build) -> pd.DataFrame:
        judges = sorted({j["judge"] for j in jobs})
        delta = dict(zip(judges, (0.3, -0.2, 0.5, 0.1, -0.4)))
        rows = []
        for j in jobs:
            build(j)
            t = self.truth["overall" if j["task"] == "screen" else BASE_TASK.get(j["task"], j["task"])]
            eta = delta[j["judge"]] + t[j["first"]] - t[j["second"]]
            picked = None if self.rng.random() < 0.02 else ("A" if self.rng.random() < special.expit(eta) else "B")
            if self.ties and picked and abs(eta - delta[j["judge"]]) < 0.3 and self.rng.random() < 0.5:
                picked = "tie"                  # --prompt v2: close pairs are sometimes called a tie
            rows.append(dict(**j, picked=picked, reason="simulated", attempts=1, call_id=None, status="sim", error=None))
        return finish(pd.DataFrame(rows))


# --- 4. estimation -------------------------------------------------------------------------------

def fit_bt(first, second, y, n, judge=None, n_judges=0, alpha=ALPHA, x0=None):
    """Penalized logistic BT: logit P(first wins) = delta[judge] + s[first] - s[second].
    Priors s ~ N(0, 1/alpha), delta ~ N(0, 1)."""
    first, second, y = np.asarray(first, int), np.asarray(second, int), np.asarray(y, float)
    J = n_judges if judge is not None else 0
    if J:
        judge = np.asarray(judge, int)

    def f(th):
        s = th[:n]
        eta = s[first] - s[second]
        pen = 0.5 * alpha * s @ s
        if J:
            d = th[n:]
            eta = eta + d[judge]
            pen += 0.5 * d @ d
        nll = np.sum(y * np.logaddexp(0, -eta) + (1 - y) * np.logaddexp(0, eta))
        g = special.expit(eta) - y
        grad = np.empty_like(th)
        grad[:n] = np.bincount(first, g, n) - np.bincount(second, g, n) + alpha * s
        if J:
            grad[n:] = np.bincount(judge, g, J) + d
        return nll + pen, grad

    res = optimize.minimize(f, np.zeros(n + J) if x0 is None else x0, jac=True, method="L-BFGS-B",
                            options=dict(maxiter=5000, gtol=1e-9))
    return dict(s=res.x[:n], delta=res.x[n:] if J else None, theta=res.x, ok=bool(res.success))


def self_test():
    """The logistic BT with a tiny ridge must agree with Hunter's (2004) MM algorithm."""
    rng = np.random.default_rng(1)
    n, true = 8, np.linspace(-1.5, 1.5, 8)
    f, s = map(np.array, zip(*[(a, b) for a, b in itertools.permutations(range(n), 2) for _ in range(6)]))
    y = (rng.random(len(f)) < special.expit(true[f] - true[s])).astype(float)
    a = fit_bt(f, s, y, n, alpha=1e-6)["s"]
    W = np.zeros((n, n))
    np.add.at(W, (np.where(y == 1, f, s), np.where(y == 1, s, f)), 1)
    p = np.ones(n)
    for _ in range(5000):
        p = W.sum(1) / ((W + W.T) / (p[:, None] + p[None, :])).sum(1)
        p /= np.exp(np.log(p).mean())
    assert np.allclose(a - a.mean(), np.log(p), atol=1e-3), (a, p)


def spearman(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    ok = ~(np.isnan(a) | np.isnan(b))
    if ok.sum() < 3 or np.ptp(a[ok]) == 0 or np.ptp(b[ok]) == 0:
        return np.nan
    return float(st.spearmanr(a[ok], b[ok])[0])


def fit_task(J: pd.DataFrame, ids: list[str], judges: list[str], B: int, seed: int) -> dict:
    """BT with a position term per judge; cluster bootstrap over unordered pairs [06 §5, §6]."""
    n, idx = len(ids), {i: k for k, i in enumerate(ids)}
    V = J.dropna(subset=["y"]).reset_index(drop=True)
    f, s = V["first"].map(idx).to_numpy(), V["second"].map(idx).to_numpy()
    y, jj = V["y"].to_numpy(float), V["judge"].map({k: i for i, k in enumerate(judges)}).to_numpy()

    def fit(r, x0=None):
        return fit_bt(f[r], s[r], y[r], n, judge=jj[r], n_judges=len(judges), x0=x0)

    full = fit(np.arange(len(y)))
    est = full["s"] - full["s"].mean()
    groups = list(V.groupby("pair").indices.values())
    rng = np.random.default_rng(seed)
    S = np.empty((B, n))
    for b in range(B):
        S[b] = fit(np.concatenate([groups[k] for k in rng.integers(0, len(groups), len(groups))]), full["theta"])["s"]
    S -= S.mean(axis=1, keepdims=True)
    lo, hi = np.percentile(S, [2.5, 97.5], axis=0)
    se = S.std(axis=0, ddof=1)
    W, d = np.zeros((n, n)), y != 0.5                                  # raw win rate: ties left out
    np.add.at(W, (np.where(y[d] == 1, f[d], s[d]), np.where(y[d] == 1, s[d], f[d])), 1)
    return dict(ids=ids, s=est, lo=lo, hi=hi, se=se, S=S, ranks=(-S).argsort(1).argsort(1) + 1,
                rank=(-est).argsort().argsort() + 1, delta=full["delta"],
                win_rate=W.sum(1) / np.maximum((W + W.T).sum(1), 1),
                ssr=(np.var(est, ddof=1) - np.mean(se ** 2)) / np.var(est, ddof=1),
                n_valid=len(y), n_total=len(J))


def judge_table(J: pd.DataFrame, judges: list[str], res: dict) -> pd.DataFrame:
    rows = []
    for k, jn in enumerate(judges):
        Jj = J[J.judge == jn]
        Vj = Jj.dropna(subset=["y"])
        g = Vj.groupby("pair").filter(lambda x: len(x) == 2).groupby("pair")["picked"].agg(lambda p: "+".join(sorted(p)))
        dec = Vj[Vj.picked != "tie"]
        rows.append(dict(judge=jn, calls=len(Jj), unreadable=int(Jj.y.isna().sum()), re_asked=int((Jj.attempts > 1).sum()),
                         first_chosen=(dec.picked == "A").mean() if len(dec) else np.nan,   # among non-tie answers
                         ties=(Vj.picked == "tie").mean() if len(Vj) else np.nan,
                         order_consistency=g.isin(["A+B", "tie+tie"]).mean() if len(g) else np.nan,
                         position_term=res["delta"][k]))
    return pd.DataFrame(rows)


def md_judges(jt: pd.DataFrame) -> list[str]:
    L = ["| judge | calls | unreadable | re-asked | first shown chosen | tie | same winner in both orders | position term |",
         "|---|---|---|---|---|---|---|---|"]
    L += [f"| {r.judge} | {r.calls} | {r.unreadable} | {r.re_asked} | {r.first_chosen:.0%} | {r.ties:.0%} | "
          f"{r.order_consistency:.0%} | {r.position_term:+.2f} |" for _, r in jt.iterrows()]
    low = [r.judge for _, r in jt.iterrows() if r.order_consistency < MIN_CONSISTENCY]
    L += [""] + ([f"**Warning:** {', '.join(low)}: same winner in both orders below {MIN_CONSISTENCY:.0%}; consider "
                  "dropping or replacing this judge [06 §3]."] if low else [])
    return L + [f"Same winner in both orders below about {MIN_CONSISTENCY:.0%} is a reason to drop or down-weight a judge [06 §3]."]


def plan_line(jobs, judges) -> str:
    n_tasks = len({j["task"] for j in jobs})
    tasks = f" x {n_tasks} tasks" if n_tasks > 1 else ""
    return (f"{len({j['pair'] for j in jobs})} pairs x 2 orders x {len(judges)} judges{tasks}"
            f" = {len(jobs)} calls (about {len(jobs) / 40:.0f} min at 40 calls/min, fewer if logged)")


def judge_warnings(judges, ideas, note_reviewers=()) -> list[str]:
    gen = set(ideas["model"]) - {""}
    out = [f"**Warning:** only {len(judges)} judge(s); the design calls for at least 3 [06 §3]."] if len(judges) < 3 else []
    out += [f"**Warning:** judge {j} also wrote ideas (self-preference risk)." for j in judges if j in gen]
    out += [f"**Warning:** judge {j} also wrote the reviewer notes." for j in judges if j in set(note_reviewers)]
    return out


# --- 5. stages -----------------------------------------------------------------------------------

def inputs(work_dir: Path, a) -> tuple[dict, pd.DataFrame]:
    sp = a.study or work_dir / "study.yaml"
    ip = a.ideas_csv or work_dir / "ideas.csv"
    for p, opt in ((sp, "--study"), (ip, "--ideas-csv")):
        if not Path(p).exists():
            raise SystemExit(f"not found: {p} (pass {opt})")
    study = load_study(Path(sp))
    return study, load_ideas(Path(ip), study)


def stage_dir(work_dir: Path, stage: str, a) -> Path:
    return work_dir / "idea_bt" / (f"{stage}_{a.tag}" if a.tag else stage)


def run_line(a) -> str:
    return (f"- Prompt {a.prompt}" + {"v2": " (concrete overall question, compare first, ties allowed)",
                                      "v3": " (plain pairwise question per element, from Zeus's rubric)"}.get(a.prompt, "")
            + (f"; retest {a.retest} (fresh answers, Zeus replicate offset {MAX_ATTEMPTS * a.retest})" if a.retest else "") + ".")


def stage1(work_dir: Path, judges: list[str], asker_factory, a, truth=None) -> pd.DataFrame:
    study, ideas = inputs(work_dir, a)
    if a.ideas:
        ideas = ideas[ideas.idea_id.isin(a.ideas)].reset_index(drop=True)
    out = stage_dir(work_dir, "stage1", a)
    ids, text = list(ideas.idea_id), dict(zip(ideas.idea_id, ideas.idea))
    jobs = make_jobs("screen", ids, judges, a.seed)
    build = lambda j: make_messages(study, NO_NOTES, text[j["first"]], text[j["second"]], prompt=a.prompt)  # noqa: E731
    n = len(ids)
    K = max(1, int(round(a.drop_share * n)))
    rule = dict(drop_share=a.drop_share, drop_p=a.drop_p, K=K, n_ideas=n, judges=judges, seed=a.seed,
                prompt=a.prompt, retest=a.retest,
                ideas_csv=str(a.ideas_csv or work_dir / "ideas.csv"),
                rule=f"drop an idea if P(among the {K} weakest) >= {a.drop_p} over {a.boot} bootstrap resamples")
    # PRELIMINARY RUN (2026-12-17): BT alone dropped 5 of 17 ideas but kept three weak ones (intended quality 1, 2,
    # 4); Attila's keep/reject matched the answer key for 16 of 17. Both are combined when --screen-reject is given.
    decisions, no_review = {}, []
    if a.screen_reject:
        decisions, dname = load_decisions(a.screen_reject)
        no_review = [i for i in ids if i not in decisions]
        rule.update(screen_reject=str(a.screen_reject), screen_reject_file=dname,
                    rule=rule["rule"] + "; OR if at least half of the reviewer's valid reviews of the idea say 'reject' "
                                        "(ideas without a review: BT rule only)")
    if a.show_prompt:
        for m in build(jobs[0]):
            print(f"=== {m['role']} ===\n{m['content']}\n")
        print("stage 1:", plan_line(jobs, judges), "\nrule:", rule["rule"])
        return None
    out.mkdir(parents=True, exist_ok=True)
    (out / "rule.json").write_text(json.dumps(rule, indent=2), encoding="utf-8")    # fixed before any call [08 §1]
    print("stage 1:", plan_line(jobs, judges), "\nrule:", rule["rule"])
    J = asker_factory(study)(jobs, build)
    J.to_csv(out / "judgments.csv", index=False)
    res = fit_task(J, ids, judges, a.boot, a.seed + 2)
    p_bottom = (res["ranks"] > n - K).mean(0)
    rejected = np.array([sum(d == "reject" for d in decisions.get(i, [])) * 2 >= len(decisions[i]) if decisions.get(i)
                         else False for i in ids])
    sc = pd.DataFrame(dict(idea_id=ids, title=list(ideas.title), s=res["s"], ci_low=res["lo"], ci_high=res["hi"],
                           rank=res["rank"], win_rate=res["win_rate"], p_bottomK=p_bottom, bt_drop=p_bottom >= a.drop_p,
                           reviewer=[" ".join(decisions.get(i, [])) or "-" for i in ids], reviewer_reject=rejected))
    sc["keep"] = ~sc.bt_drop & ~sc.reviewer_reject
    sc["rank_low"] = np.percentile(res["ranks"], 2.5, axis=0).astype(int)
    sc["rank_high"] = np.percentile(res["ranks"], 97.5, axis=0).astype(int)
    if truth is not None:
        sc["true_s"] = sc.idea_id.map(truth["overall"])
    sc = sc.sort_values("rank")
    sc.to_csv(out / "scores.csv", index=False)
    sc[["idea_id", "title", "rank", "s", "p_bottomK", "bt_drop", "reviewer", "keep"]].to_csv(out / "survivors.csv", index=False)
    jt = judge_table(J, judges, res)
    jt.to_csv(out / "judges.csv", index=False)

    L = [f"# Stage 1: BT screen of {n} ideas{a.label}", "",
         f"- Judges: {', '.join(judges)}; temperature 0; both orders; {res['n_valid']}/{res['n_total']} verdicts readable.",
         f"- Rule (written to rule.json before the run): {rule['rule']} (K = round({a.drop_share} x {n})).",
         run_line(a),
         f"- Result: {int((~sc.keep).sum())} dropped, {int(sc.keep.sum())} go to stage 2. "
         "Edit the keep column of survivors.csv to override, before running stage 2.",
         *([f"- Dropped by BT: {int(sc.bt_drop.sum())}; by the reviewer's reject: {int(sc.reviewer_reject.sum())}; "
            f"by both: {int((sc.bt_drop & sc.reviewer_reject).sum())}."] if a.screen_reject else []),
         *([f"- **No review for {len(no_review)} idea(s)** ({', '.join(no_review)}): BT rule only."] if no_review else []),
         f"- Scale separation reliability (SSR): {res['ssr']:.2f}"]
    L += [f"- {x}" for x in judge_warnings(judges, ideas)]
    if truth is not None:
        tr = sc.true_s.to_numpy()
        worst = set(sc.idea_id.iloc[np.argsort(tr)[:K]])
        L += [f"- **Simulation:** Spearman(estimated, true) {spearman(sc.s, tr):.2f}; dropped ideas that are truly among "
              f"the {K} worst: {len(worst & set(sc.idea_id[~sc.keep]))}/{int((~sc.keep).sum())}"]
    L += ["", "| rank | rank 95% | s [95% CI] | P(bottom K) | reviewer | decision | title |", "|---|---|---|---|---|---|---|"]
    why = lambda r: "keep" if r.keep else "**drop** (" + " + ".join(  # noqa: E731
        x for x, f in (("BT", r.bt_drop), ("reviewer", r.reviewer_reject)) if f) + ")"
    L += [f"| {r['rank']} | {r.rank_low}-{r.rank_high} | {r.s:+.2f} [{r.ci_low:+.2f}, {r.ci_high:+.2f}] | {r.p_bottomK:.2f} | "
          f"{r.reviewer} | {why(r)} | {r.title} |" for _, r in sc.iterrows()]
    L += ["", "## Judges", ""] + md_judges(jt)
    L += ["", "Stage 1 is a screen for the weakest ideas. In the ideas.md pilot it found the worst ideas well but did "
          "not find the best ones, so the stage-1 order among survivors is not used later."]
    (out / "summary.md").write_text("\n".join(L), encoding="utf-8")
    print("\n".join(L), "\nresults in", out)
    return sc


def stage2(work_dir: Path, judges: list[str], asker_factory, a, truth=None):
    study, ideas = inputs(work_dir, a)
    out = stage_dir(work_dir, "stage2", a)
    surv_path = stage_dir(work_dir, "stage1", a) / "survivors.csv"
    if not surv_path.exists():                  # a tagged stage 2 (e.g. a retest) uses the untagged stage 1
        surv_path = work_dir / "idea_bt" / "stage1" / "survivors.csv"
    if a.ideas:
        ids = list(a.ideas)
    elif surv_path.exists():
        sv = pd.read_csv(surv_path, dtype={"idea_id": str})
        ids = list(sv.loc[sv["keep"].astype(str).str.lower().isin(["true", "1", "yes"]), "idea_id"])
    else:
        raise SystemExit(f"no {surv_path}: run stage1 first, or pass --ideas ID ...")
    unknown = sorted(set(ids) - set(ideas.idea_id))
    if unknown or len(ids) < 3:
        raise SystemExit(f"need >= 3 ideas from the ideas file; unknown ids: {', '.join(unknown) or '-'}")
    ideas = ideas.set_index("idea_id").loc[ids].reset_index()
    text = dict(zip(ideas.idea_id, ideas.idea))

    tasks = list(dict.fromkeys(a.elements))
    notes, info, papers, desc, msgs = {}, {}, {}, {}, []
    if any(t not in PAPER_TASKS for t in tasks) or a.novelty_context != "papers":
        if not a.notes:
            raise SystemExit("--notes is needed (Attila's evidence_based run folder)")
        notes, info = prepare_notes(a.notes, ids, a)
        msgs.append(f"Reviewer notes from {info['source']} (reviewer: {', '.join(info['reviewers']) or '?'}): "
                    f"{info['k']} strength(s) + {info['k']} weakness(es) per idea; point length "
                    f"{info['lengths']['words'][0]}-{info['lengths']['words'][1]} words / {info['lengths']['chars'][0]}-"
                    f"{info['lengths']['chars'][1]} characters, {info['lengths']['capped']} cut at the {a.point_words}-word cap; "
                    f"{'severity shown' if a.keep_labels else 'severity labels (FATAL FLAW, Minor) removed'}; "
                    "format: " + ", ".join(f"{k} ({v})" for k, v in info["formats"].items()) + ".")
        if info["ignored"]:
            msgs.append("Not used: " + ", ".join(f"{k} {v}" for k, v in info["ignored"].items()) + ".")
        cut = {i: c for i, c in info["cut"].items() if c}
        if cut:
            msgs.append(f"Points left out to equalize counts: {sum(cut.values())} over {len(cut)} idea(s).")
        if info["authority"]:
            msgs.append("**Authority words in notes** (ask for neutral wording [08 §3]): "
                        + "; ".join(f"{i}: {', '.join(w)}" for i, w in info["authority"].items()))
    nov = {}
    if any(t in PAPER_TASKS for t in tasks):
        if a.papers:
            papers, desc, pname = load_papers(a.papers, ids, a)
            msgs.append(f"Novelty prompt: papers from {pname} (list {a.paper_list or 'all'}); Bandel's scores are not "
                        "shown to judges.")
        elif a.novelty_context == "papers":
            msgs.append("**No --papers given:** the novelty prompt has no literature; judges rely on their own knowledge.")
        if papers or a.novelty_context != "papers":
            nov, m = novelty_context(papers, notes, ids, a)
            msgs += m
    if a.ablation and "overall" in tasks:
        tasks.append(NO_NOTES)
    if a.ablation and nov:
        tasks += [{"novelty": NO_PAPERS}.get(t, f"{t}_no_papers") for t in PAPER_TASKS if t in tasks]
    ctx = {i: dict(notes=notes.get(i), papers=nov.get(i)) for i in ids}

    def build(j):
        return make_messages(study, j["task"], text[j["first"]], text[j["second"]], ctx[j["first"]], ctx[j["second"]],
                             a.novelty_context, a.prompt)

    jobs = [job for t in tasks for job in make_jobs(t, ids, judges, a.seed)]
    if a.show_prompt:
        for t in tasks:
            j0 = next(j for j in jobs if j["task"] == t)
            print(f"\n################ task: {t} ################")
            for m in build(j0)[1:]:
                print(m["content"])
        print("\nstage 2:", plan_line(jobs, judges))
        for x in msgs + judge_warnings(judges, ideas, info.get("reviewers", {})):
            print("note:", x.replace("**", ""))
        return None
    out.mkdir(parents=True, exist_ok=True)
    print("stage 2:", plan_line(jobs, judges))
    J = asker_factory(study)(jobs, build)
    J.to_csv(out / "judgments.csv", index=False)

    R = {t: fit_task(J[J.task == t], ids, judges, a.boot, a.seed + 2 + k) for k, t in enumerate(tasks)}
    long = pd.concat([pd.DataFrame(dict(
        idea_id=ids, task=t, s=r["s"], ci_low=r["lo"], ci_high=r["hi"], rank=r["rank"],
        rank_low=np.percentile(r["ranks"], 2.5, axis=0).astype(int), rank_high=np.percentile(r["ranks"], 97.5, axis=0).astype(int),
        p_top1=(r["ranks"] == 1).mean(0), p_top3=(r["ranks"] <= 3).mean(0), win_rate=r["win_rate"])) for t, r in R.items()])
    long.to_csv(out / "scores_long.csv", index=False)

    main_t = "overall" if "overall" in R else tasks[0]
    fin = long[long.task == main_t].drop(columns="task").merge(ideas[["idea_id", "title"]], on="idea_id")
    for t in tasks:
        if t != main_t:
            fin = fin.merge(long[long.task == t][["idea_id", "s", "rank"]].rename(
                columns={"s": f"s_{t}", "rank": f"rank_{t}"}), on="idea_id")
    s1 = surv_path.parent / "scores.csv"
    if s1.exists():
        fin = fin.merge(pd.read_csv(s1, dtype={"idea_id": str})[["idea_id", "s"]].rename(columns={"s": "s_stage1"}),
                        on="idea_id", how="left")
    lit_cols = sorted({c for d in desc.values() for c in d})
    for c in lit_cols:
        fin[c] = fin.idea_id.map(lambda i: desc[i].get(c, np.nan))
    if info.get("words"):
        fin["notes_words"] = fin.idea_id.map(info["words"])
    if truth is not None:
        for t in ELEMENTS:
            if t in R:
                fin[f"true_{t}"] = fin.idea_id.map(truth[t])
    fin = fin.sort_values("rank")
    fin.to_csv(out / "final_ranking.csv", index=False)

    el = [t for t in tasks if t not in BASE_TASK]
    corr = pd.DataFrame([[spearman(R[x]["s"], R[y]["s"]) for y in el] for x in el], index=el, columns=el)
    corr.to_csv(out / "element_correlations.csv")
    merge = [(x, y, corr.loc[x, y]) for i, x in enumerate(el) for y in el[i + 1:] if corr.loc[x, y] > MERGE_RHO]
    jts = {t: judge_table(J[J.task == t], judges, R[t]) for t in tasks}
    pd.concat([jt.assign(task=t) for t, jt in jts.items()]).to_csv(out / "judges.csv", index=False)

    L = [f"# Stage 2: per-element BT on {len(ids)} ideas{a.label}", "",
         f"- Judges: {', '.join(judges)}; temperature 0; both orders; every task on the same pairs.",
         "- Tasks: " + ", ".join(f"{t} ({R[t]['n_valid']}/{R[t]['n_total']} readable)" for t in tasks) + ".",
         f"- Fitted on stage-2 verdicts only [08 §1]. Final ranking = **{main_t}**; the other elements are diagnostics [08 §5].",
         run_line(a)]
    L += [f"- {x}" for x in msgs + judge_warnings(judges, ideas, info.get("reviewers", {}))]
    fmt = lambda v: f"{v:.3f}" if isinstance(v, (float, np.floating)) else str(v)  # noqa: E731
    L += ["", f"## 1. Final ranking ({main_t})", "",
          "P(top 3) = share of bootstrap resamples in which the idea is among the 3 strongest.", "",
          "| rank | rank 95% | s [95% CI] | P(top 3) | " + "".join(f"{t} rank | " for t in tasks if t != main_t)
          + "".join(f"{c} | " for c in lit_cols) + "title |",
          "|---|---|---|---|" + "---|" * (len(tasks) - 1 + len(lit_cols)) + "---|"]
    for _, r in fin.iterrows():
        L.append(f"| {r['rank']} | {r.rank_low}-{r.rank_high} | {r.s:+.2f} [{r.ci_low:+.2f}, {r.ci_high:+.2f}] | {r.p_top3:.2f} | "
                 + "".join(f"{r[f'rank_{t}']} | " for t in tasks if t != main_t)
                 + "".join(f"{fmt(r[c])} | " for c in lit_cols) + f"{r.title} |")
    if lit_cols:
        L += ["", "lit_* columns come from Bandel's files and are never shown to judges [08 §4]."]
    L += ["", "## 2. Do the elements measure different things? (Spearman between element BT scores)", "",
          "| | " + " | ".join(el) + " |", "|---|" + "---|" * len(el)]
    L += [f"| {x} | " + " | ".join(f"{corr.loc[x, y]:+.2f}" for y in el) + " |" for x in el]
    L += ["", (f"Above {MERGE_RHO}: " + "; ".join(f"{x} & {y} ({v:+.2f})" for x, y, v in merge)
               + ". The judges may not separate these; report them as one [08 §2].") if merge else f"No pair above {MERGE_RHO}."]
    if len(ids) < 8:
        L += [f"With {len(ids)} ideas these correlations are very unstable."]
    if NO_NOTES in R:
        rho = spearman(R["overall"]["s"], R[NO_NOTES]["s"])
        mv = pd.DataFrame(dict(title=list(ideas.title), with_notes=R["overall"]["rank"], without=R[NO_NOTES]["rank"]))
        mv["shift"] = mv.without - mv.with_notes
        mv = mv.reindex(mv["shift"].abs().sort_values(ascending=False).index).head(5)
        L += ["", "## 3. Ablation: overall with vs without reviewer notes [08 §3]", "",
              f"Spearman(with notes, without notes) = {rho:+.2f}. Near 1: the notes changed little. Low: the notes drive "
              "the ranking, so stage 2 partly re-ranks the reviewer's opinion. Neither tells which ranking is more correct.",
              "", "Largest moves (positive shift = moved up with notes):", ""]
        L += [f"- {r.title}: rank {r.without} without -> {r.with_notes} with notes ({r['shift']:+d})" for _, r in mv.iterrows()]
        if info.get("words"):
            L += ["", f"Length check: Spearman(notes word count, overall s) = {spearman(fin.notes_words, fin.s):+.2f} (near 0 is good)."]
    for t_np in [t for t in R if t in BASE_TASK and BASE_TASK[t] in PAPER_TASKS]:
        rho = spearman(R[BASE_TASK[t_np]]["s"], R[t_np]["s"])
        L += ["", f"## 3b. Ablation: {BASE_TASK[t_np]} with vs without the papers", "",
              f"Spearman(with papers, without papers) = {rho:+.2f}. Near 1: the judges ranked novelty from their own "
              "knowledge and the papers changed little. Low: the papers drive the novelty ranking, so their quality "
              "(on-topic or not) matters. Neither tells which ranking is more correct."]
    nov_t = next((t for t in PAPER_TASKS if t in R), None)
    nov_s = None if nov_t is None else (fin.s if main_t == nov_t else fin[f"s_{nov_t}"])
    num_lit = [c for c in lit_cols if pd.api.types.is_numeric_dtype(fin[c])]
    if nov_s is not None and num_lit:
        L += ["", "Novelty check, Spearman with the novelty BT: " + ", ".join(f"{c} {spearman(fin[c], nov_s):+.2f}" for c in num_lit)
              + ". Descriptive only [08 §4]; arXiv misses much social-science work."]
    if truth is not None:
        L += ["", "## Simulation: recovery of the true strengths", ""]
        L += [f"- {t}: Spearman(estimated, true) {spearman(R[t]['s'], [truth[t][i] for i in ids]):.2f}" for t in ELEMENTS if t in R]
    L += ["", "## 4. Reliability and judges", ""] + [f"- SSR {t}: {R[t]['ssr']:.2f}" for t in tasks]
    L += ["", "Survivors are more alike than the full set, so lower stage-2 reliability is expected [08 §1].", ""]
    for t in tasks:
        L += [f"**{t}**", ""] + md_judges(jts[t])[:-1] + [""]
    L += ["## Caveats", "", "- BT ranks judge-perceived quality, not predicted effects.",
          "- LLM judges tend to blur criteria; check section 2 before reporting elements separately [08 §2].",
          "- Novelty is the element LLM judges agree with humans on least [08 §2]."]
    (out / "summary.md").write_text("\n".join(L), encoding="utf-8")
    print("\n".join(L), "\nresults in", out)
    return fin


# --- 6. offline simulation -----------------------------------------------------------------------

def make_sim_run(d: Path, n: int, seed: int) -> dict:
    """A fake run in the formats of the repo: ideas.csv (test-set columns), an Attila run folder with
    reviews_raw.jsonl, and a Bandel reports folder. Known true strength per element."""
    import yaml
    rng = np.random.default_rng(seed)
    d.mkdir(parents=True, exist_ok=True)
    yaml.safe_dump(dict(study_id="sim", dv_name="Affective polarization", goal="decrease",
                        survey_question="(simulated question)", set_direction_to_goal=True,
                        direction_note="Lower affective polarization means warmer feelings."), open(d / "study.yaml", "w"))
    ids = [f"T{k:02d}" for k in range(1, n + 1)]
    q = rng.normal(0, 1.2, n)
    tr = dict(overall=q, soundness=0.8 * q + 0.6 * rng.normal(0, 1.2, n), validity=0.6 * q + 0.8 * rng.normal(0, 1.2, n),
              novelty=0.3 * q + 0.95 * rng.normal(0, 1.2, n))
    tr["originality"], tr["interpretability"] = tr["novelty"], tr["validity"]
    pd.DataFrame(dict(idea_id=ids, intended_quality=0, model="sim-generator", title=[f"Simulated idea {i}" for i in ids],
                      intuition="(simulated intuition)", mechanism="(simulated mechanism)", description="(simulated)",
                      predicted_direction="increase", flaw="SECRET", call_id="x")).to_csv(d / "ideas.csv", index=False)
    att = d / "attila" / "ideas_review_sim"
    att.mkdir(parents=True, exist_ok=True)
    noisy = q + rng.normal(0, 0.6, n)                     # the reviewer's view: rejects the weakest ~20%, with noise
    with open(att / "reviews_raw.jsonl", "w", encoding="utf-8") as f:
        for k_, i in enumerate(ids):
            sp = [f"Strength {k} of {i} " + "word " * int(rng.integers(3, 30)) for k in range(3)]
            wp = [("Minor notes: " if k == 2 else "") + f"weakness {k} of {i} rated 2/5" for k in range(int(rng.integers(2, 4)))]
            cmps = [dict(compared_to_id=f"{i}.p{r}", compared_to_title=f"Paper {r} near {i}",
                         strengths=[f"Strength vs paper {r}"], weaknesses=[f"Weakness vs paper {r}"]) for r in range(1, 6)]
            dec = "reject" if noisy[k_] < np.quantile(noisy, 0.2) else "keep"
            # the list format of Attila's reviewer since 2026-12-17 (one stray label left in, to test its removal)
            f.write(json.dumps(dict(idea_id=i, original_idea_id=None, model_key="sim-reviewer", repeat_idx=0, schema_valid=True,
                                    parsed_review=dict(strengths=" | ".join(sp), weaknesses=" | ".join(wp), strength_points=sp,
                                                       weakness_points=wp, weakness_severity=["major"] * len(wp),
                                                       comparisons=cmps, decision=dec, theoretical_grounding=3))) + "\n")
    rep = d / "bandel" / "reports"
    rep.mkdir(parents=True, exist_ok=True)
    pd.DataFrame([(i, lst, r, f"{i}.p{r}", f"Paper {r} near {i}", 1.0, round(float(rng.uniform(.3, .7)), 3), "abstract " * 120)
                  for i in ids for lst in ("combination_evidence", "semantic_nearest") for r in range(1, 6)],
                 columns=["idea_id", "list", "rank", "arxiv_id", "title", "score", "semantic_cosine", "abstract"]
                 ).to_csv(rep / "idea_neighbor_abstracts_by_novelty.csv", index=False)
    pd.DataFrame(dict(idea_id=ids, novelty=rng.uniform(0, 1, n).round(3), verdict="INCREMENTAL", mechanism="sim",
                      intended_quality=99)).to_csv(rep / "novelty_ranking_all_ideas.csv", index=False)
    return {t: dict(zip(ids, v)) for t, v in tr.items()}


# --- main ----------------------------------------------------------------------------------------

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0], formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["stage1", "stage2", "sim"])
    ap.add_argument("work_dir", type=Path, nargs="?", help="output folder (holds calls.jsonl); a Zeus run folder works")
    ap.add_argument("--judges", nargs="+", help="model names from Zeus's models.yaml (team choice: TBD)")
    ap.add_argument("--ideas-csv", type=Path, help="ideas file (default WORK_DIR/ideas.csv)")
    ap.add_argument("--study", type=Path, help="study YAML (default WORK_DIR/study.yaml)")
    ap.add_argument("--ideas", nargs="+", help="only these idea_ids (stage 2: instead of stage1/survivors.csv)")
    ap.add_argument("--show-prompt", action="store_true", help="print prompts and the call count; no calls")
    ap.add_argument("--drop-share", type=float, default=DROP_SHARE)
    ap.add_argument("--drop-p", type=float, default=DROP_P)
    ap.add_argument("--screen-reject", type=Path,
                    help="stage 1: also drop ideas that Attila's reviewer rejected (his run folder or reviews file)")
    ap.add_argument("--notes", type=Path, help="Attila's evidence_based run folder (or one of its files)")
    ap.add_argument("--notes-model", help="use this reviewer model's review when there are several")
    ap.add_argument("--papers", type=Path, help="Bandel's embedding_novelty/reports folder (or one abstracts CSV)")
    ap.add_argument("--paper-list", default=DEFAULT_PAPER_LIST,
                    help="Bandel's list: semantic_nearest (default), combination_evidence, or all")
    ap.add_argument("--novelty-context", choices=["papers", "comparisons", "both"], default="papers",
                    help="novelty prompt: Bandel's abstracts, Attila's per-paper notes, or both (default papers)")
    ap.add_argument("--elements", nargs="+", choices=list(ELEMENTS),
                    help=f"default: {' '.join(DEFAULT_ELEMENTS)} (prompt v3), {' '.join(DEFAULT_ELEMENTS_V2)} (v1, v2)")
    ap.add_argument("--no-ablation", dest="ablation", action="store_false")
    ap.add_argument("--n-points", type=int, default=N_POINTS)
    ap.add_argument("--point-words", type=int, default=POINT_WORDS)
    ap.add_argument("--n-papers", type=int, default=N_PAPERS)
    ap.add_argument("--abstract-words", type=int, default=ABSTRACT_WORDS)
    ap.add_argument("--keep-labels", action="store_true", help="keep severity labels such as 'FATAL FLAW' in the notes")
    ap.add_argument("--prompt", choices=PROMPT_VERSIONS, default="v3",
                    help="v3 (default since 2026-12-18: plain pairwise questions from Zeus's rubric), v2 (concrete "
                         "overall question, compare first, ties allowed) or v1 (the prompts of 2026-12-17)")
    ap.add_argument("--retest", type=int, default=0,
                    help="N > 0: ask every call again as new Zeus replicates (test-retest); use with --tag")
    ap.add_argument("--tag", help="write results to idea_bt/stage1_TAG and stage2_TAG (keeps earlier results)")
    ap.add_argument("--zeus", type=Path, help="repo dir, if the zeus package is not found automatically")
    ap.add_argument("--models", type=Path, help="models.yaml (default: Zeus's usual lookup)")
    ap.add_argument("--env", type=Path, default=Path(".env"))
    ap.add_argument("--max-calls", type=int)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--seed", type=int, default=SEED)
    ap.add_argument("--boot", type=int, default=B_BOOT)
    ap.add_argument("--out", type=Path, default=Path("bt_two_stage_sim"), help="folder for sim")
    a = ap.parse_args(argv)
    a.label = ""
    a.elements = a.elements or list(DEFAULT_ELEMENTS if a.prompt == "v3" else DEFAULT_ELEMENTS_V2)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    self_test()

    if a.command == "sim":
        a.judges = a.judges or ["judge-1", "judge-2", "judge-3"]
        a.label, a.boot = " (SIMULATED)", min(a.boot, 300)
        truth = make_sim_run(a.out, 30, a.seed)
        a.notes, a.papers = a.out / "attila" / "ideas_review_sim", a.out / "bandel" / "reports"
        a.screen_reject = a.screen_reject or a.notes
        factory = lambda study: SimAsker(truth, a.seed, ties=a.prompt == "v2")  # noqa: E731
        stage1(a.out, a.judges, factory, a, truth)
        stage2(a.out, a.judges, factory, a, truth)
        return
    if a.work_dir is None or not a.judges:
        ap.error("stage1/stage2 need WORK_DIR and --judges")
    if len(set(a.judges)) != len(a.judges):
        ap.error("--judges has duplicates")
    if len(a.judges) < 3:
        print(f"note: {len(a.judges)} judge(s); the design calls for at least 3 [06 §3] (also noted in summary.md)")
    factory = lambda study: ZeusAsker(a.work_dir, study, a)  # noqa: E731
    (stage1 if a.command == "stage1" else stage2)(a.work_dir, a.judges, factory, a)


if __name__ == "__main__":
    main()
