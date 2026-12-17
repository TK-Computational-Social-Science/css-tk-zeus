"""All steps in one call."""
from __future__ import annotations

from .population import sample_personas
from .plots import plot_results
from .run import open_run, start_run
from .stats import analyze
from .steps import (generate_ideas, generate_treatments, iterate_ideas, review_ideas,
                    review_treatments, select_design, simulate_responses, check_room)


def run_zeus(study, population, generators: list[str], reviewers: list[str], respondents: list[str],
             root="runs", run_dir=None, n_ideas: int = 10, review_replicates: int = 5,
             iterate_attempts: int = 3, top_k: int = 3, n_per_idea: int = 3, n_personas: int = 600,
             design: str = "within", seed: int = 1, max_calls: int | None = None, models=None,
             prompts_dir=None, workers: int = 8, literature=None, *, idea_prompts=None,
             idea_novelty_attempts: int = 0):
    """From a study file to analysis and figures. Pass run_dir to resume a run (logged calls are reused)."""
    run = (open_run(run_dir, models, prompts_dir, max_calls, workers) if run_dir else
           start_run(study, root, models=models, prompts_dir=prompts_dir, max_calls=max_calls, workers=workers,
                     literature=literature))
    print(f"run folder: {run.dir}")
    generate_ideas(run, generators, n=n_ideas, idea_prompts=idea_prompts,
                   idea_novelty_attempts=idea_novelty_attempts)
    review_ideas(run, reviewers, replicates=review_replicates)
    if iterate_attempts:
        iterate_ideas(run, generators[0], reviewers, replicates=review_replicates, max_attempts=iterate_attempts,
                      check_novelty=idea_novelty_attempts > 0)
    generate_treatments(run, generators[0], top_k=top_k, n_per_idea=n_per_idea)
    review_treatments(run, reviewers, replicates=review_replicates)
    select_design(run)
    sample_personas(run, population, n=n_personas, seed=seed)
    check_room(run, respondents, design=design)
    simulate_responses(run, respondents, design=design, seed=seed)
    analyze(run)
    plot_results(run)
    return run
