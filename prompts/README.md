# Prompts (shared by R and Python)

One file per step. A file has a `=== SYSTEM ===` part and a `=== USER ===` part.
`{{name}}` is filled in by the code; the README in the repository root lists what each step fills in.

`treatment_review.txt` is Michelle's pairwise review: which of two texts of one idea activates the
proposed mechanism more faithfully, and which excludes other mechanisms better. Both languages use it.
One exception to the format: `report_writing.txt` (Python, step 7) is a Jinja template, not a
SYSTEM / USER prompt.

The three `literature_*.txt` files do not belong to a step. They are the prompts of the separate
literature component (`literature_review()`, see `memory_maps/README.md`): one for a question,
one for a part of the full review of a dependent variable, one for the review of an idea. Like
`report_writing.txt`, they are copied to the Python package only.

Edit the prompts here, then run `python tools/sync_prompts.py` so the R and Python packages get
the same copy. (A test fails if the copies differ.) You can also point a run at your own folder:
`start_run(..., prompts_dir = "my_prompts")`.

Origin: the prompts of the Zeus R scripts (Littvay & Tamaki, 2024-2025), with three fixes:
the goal comes from the study (the 2025 script hard-coded "decrease affective polarization"),
the output is JSON instead of splitting on "THOUGHT:", and invented facts are banned in treatments.
