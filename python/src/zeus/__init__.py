"""Zeus Protocol (v0.2): a survey-experiment pipeline driven by language models.

Steps (same names in R):
    run = start_run("study.yaml")               # 0  research input + survey question
    generate_ideas(run, models=[...])           # 1  ideas from several models
    review_ideas(run, reviewers=[...])          # 2  repeated peer review + ranking
    iterate_ideas(run, model=..., reviewers=..) # 2b new ideas from accepted/rejected feedback
    generate_treatments(run, model=...)         # 3  treatment texts (+ placebo, control)
    review_treatments(run, reviewers=[...])     # 4  peer review of treatments
    select_design(run)                          # 4b best/worst treatment per idea, placebo, control
    sample_personas(run, load_population(...))  # 5  e.g. 600 people from a census-based file
    check_room(run, models=[...])               # 5a room to move: can the arms show anything? (Python)
    simulate_responses(run, models=[...])                 # 5b silicon respondents answer in every arm
    analyze(run); plot_results(run)             # 6  t-tests (+ Bayes factors in Python) vs control, figures
Every step writes a CSV into the run folder; R and Python read each other's files.
"""
from .config import load_study, load_models
from .run import Run, start_run, open_run
from .llm import chat, list_models, check_models
from .steps import (generate_ideas, review_ideas, rank_reviews, iterate_ideas, generate_treatments,
                    review_treatments, select_design, simulate_responses, check_room)
from .population import load_population, sample_personas, render_persona
from .report_writing import generate_reports
from .stats import analyze
from .plots import plot_results
from .pipeline import run_zeus

__version__ = "0.2.0"
__all__ = [
    "load_study", "load_models", "Run", "start_run", "open_run", "chat", "list_models", "check_models",
    "generate_ideas", "review_ideas", "rank_reviews", "iterate_ideas", "generate_treatments",
    "review_treatments", "select_design", "simulate_responses", "check_room",
    "load_population", "sample_personas", "render_persona", "analyze", "plot_results", "run_zeus",
]
