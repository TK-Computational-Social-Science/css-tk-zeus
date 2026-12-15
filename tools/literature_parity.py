"""The answers of the memory map and the literature component on the example map, shared by the R and Python tests.

    python tools/literature_parity.py          # write examples/literature_review/parity.json
    python tools/literature_parity.py --check  # exit 1 if the Python package no longer gives them

The R package must give the same answers (r/tests/testthat/test-literature.R reads the same
file), so a review does not depend on the language it was asked in, and both languages send a
model the same request. Run this after changing how entries are picked or how a review is
written, then run both test suites.
"""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "python" / "src"))

from zeus import literature as lit  # noqa: E402

HERE = ROOT / "examples" / "literature_review"
STUDY = {"dv_name": "Affective polarization", "goal": "decrease",
         "concept_definition": "Affective polarization is the gap between how warmly people feel about supporters "
                               "of their own party and how coldly they feel about supporters of opposing parties.",
         "survey_question": "How warm or cold do you feel towards people who vote for the party you like the least?"}
IDEA = ("Title: Seeing the other side's real views\n"
        "Mechanism: People overestimate how extreme the other party's voters are; an accurate picture lowers the "
        "sense of threat and with it the dislike.\n"
        "Design: A survey experiment. The treatment group reads the true distribution of opinions among the other "
        "party's voters on three issues; the control group reads a text of the same length about the weather.")
QUESTION = "Does correcting misperceptions about supporters of the other party reduce partisan animosity?"
# What a model might send back: two known entries, one id that is not among the entries, a number
# that no cited entry contains, a paragraph without an id, and a reference list of its own.
MODEL_TEXT = ("# A review\n\n## Summary\n"
              "Correcting misperceptions lowers animosity in several experiments [E184, E75], by up to 6.66 "
              "percentage points in one of them (E184) and by 41 percent in another [E75; E999].\n\n"
              "## What is established\n"
              "Partisans misjudge who the other side is, and about 35% of perceived polarization stems from "
              "misperception [E234] [E239].\n\n"
              "This paragraph makes a long claim about the literature as a whole and names no entry at all.\n\n"
              "## References\n[E184] Somebody (2026) A made-up reference.\n")
TOKEN_TEXT = "Voters' misperceptions of out-party supporters: polarizing emotions, parties, biases, taxes, strongly funded studies."
CASES = [
    {"name": "question", "args": {"question": QUESTION}},
    {"name": "idea", "args": {"study": STUDY, "idea": IDEA, "max_rows": 12}},
    {"name": "depvar", "args": {"study": STUDY, "max_rows": 10, "rows_per_claim": 4}},
    {"name": "not_covered", "args": {"question": "How do carbon taxes affect household energy consumption?"}},
    {"name": "written", "args": {"question": QUESTION, "max_rows": 8}, "model_text": MODEL_TEXT},
]
CHECKS = ["rows_given", "parts_fallback", "unknown_citations", "uncited_paragraphs", "unsupported_numbers",
          "dropped_reference_list"]


# The memory map as a store: what two modules add to a copy of the example map, and what is read back.
MEMORY = {
    "rows": [   # a new paper; a paper already in the map by its DOI; one already in it by its title
        {"title": "A made-up test paper on correcting misperceptions of out-party voters",
         "finding": "Showing voters the real views of the other party's supporters lowered partisan animosity.",
         "design": "survey experiment", "year": 2026, "doi": "10.0000/zeus.test.1", "role": "threat", "claims": ["C3"]},
        {"title": "Another title for a paper that is in the map", "finding": "x",
         "doi": "https://doi.org/10.1038/S41562-022-01466-9"},
        {"title": "(Mis)estimating affective polarization!", "finding": "x"},
    ],
    "notes": [
        {"kind": "idea", "text": "Show voters the true distribution of opinions among the other party's supporters.",
         "source": "idea_review", "fields": {"study_id": "affective_polarization", "grade": 2, "refs": ["E184", "E75"]}},
        {"kind": "idea", "text": "Ask voters to read a text about the evolutionary biology of cephalopods.",
         "source": "idea_review", "fields": {"study_id": "affective_polarization", "grade": 0}},
        {"kind": "result", "text": "Correcting misperceptions of the other party's supporters: no effect on warmth.",
         "source": "analysis", "fields": {"study_id": "affective_polarization", "effect": -0.02}},
    ],
    "query": "correcting misperceptions about supporters of the other party",
}


def memory_answers() -> dict:
    import shutil
    import tempfile

    from zeus import memory_map as mm
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp) / "map_excerpt"
        shutil.copytree(HERE / "map_excerpt", d)
        before = len(mm.load_memory_map(d)["evidence"])
        added = mm.add_evidence(d, MEMORY["rows"], source="parity")
        again = mm.add_evidence(d, MEMORY["rows"], source="parity")
        for n in MEMORY["notes"]:
            mm.remember(d, n["kind"], n["text"], n["source"], **n["fields"])
        found = mm.find_evidence(d, question=MEMORY["query"], max_rows=5)
        hits = mm.recall(d, MEMORY["query"])
        which = mm.which_map(d, question=MEMORY["query"])
        return {"papers_before": before, "papers_after": len(mm.load_memory_map(d)["evidence"]),
                "added": added["added"], "skipped": [x["title"] for x in added["skipped"]],
                "added_again": again["added"], "found": list(found["ref"]),
                "found_scores": [float(x) for x in found["score"]],
                "recall": list(hits["id"]), "recall_scores": [float(x) for x in hits["score"]],
                "newest_ideas": list(mm.recall(d, kind="idea")["id"]),
                "bad_ideas": list(mm.recall(d, kind="idea", grade=0)["id"]),
                "which": {k: which[k] for k in ("map", "coverage", "covered")}}


def sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def answers() -> dict:
    out = {"about": "Written by tools/literature_parity.py; read by the R and Python tests. Do not edit by hand.",
           "tokens": {"text": TOKEN_TEXT, "stems": lit.tokens(TOKEN_TEXT)}, "cases": []}
    for case in CASES:
        prompts = []

        def writer(messages, case=case, prompts=prompts):
            prompts.append(sha("".join(f"<{m['role']}>\n{m['content']}\n" for m in messages)))
            return case["model_text"]

        rev = lit.literature_review(memory_map=str(HERE / "map_excerpt"),
                                    writer=writer if "model_text" in case else None, **case["args"])
        rows = rev["rows"]
        out["cases"].append({**case, "expect": {
            "status": rev["status"], "kind": rev["kind"], "coverage": rev["coverage"], "covered": rev["covered"],
            "parts": list(rows["part"]), "refs": list(rows["ref"]), "scores": [float(x) for x in rows["score"]],
            "cited": rev["cited"], "checks": {k: rev["checks"][k] for k in CHECKS},
            "prompts_sha256": prompts, "text_sha256": sha(rev["text"])}})
    out["memory"] = {**MEMORY, "expect": memory_answers()}
    return out


def main() -> int:
    f = HERE / "parity.json"
    new = json.dumps(answers(), indent=1, ensure_ascii=False) + "\n"
    if "--check" in sys.argv:
        if not f.exists() or f.read_text(encoding="utf-8") != new:
            print("examples/literature_review/parity.json is out of date (run python tools/literature_parity.py, "
                  "then both test suites)")
            return 1
        print("literature answers match parity.json")
        return 0
    f.write_text(new, encoding="utf-8")
    print(f"wrote {f.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
