"""Zeus end to end in Python, step by step.

    python examples/run_python.py            # offline with mock models (fake answers)
    python examples/run_python.py --tk       # the TK's own models through Bifrost (VPN + key in .env)
    python examples/run_python.py --real     # cloud models: set keys in .env, names in models.yaml

Resume a run: zeus.open_run("runs/<folder>") instead of start_run; logged calls are free.
"""
import sys
from pathlib import Path

import zeus

HERE = Path(__file__).resolve().parent
REAL = "--real" in sys.argv
TK = "--tk" in sys.argv
NOVELTY_ATTEMPTS = 3

if TK:     # the TK models; run examples/check_setup.py first
    generators, reviewers, respondents = ["tk-qwen", "tk-mistral"], ["tk-mistral", "tk-gemma"], ["tk-mistral"]
elif REAL:   # edit to the models you have keys for
    generators, reviewers, respondents = ["gemini-flash", "gpt-oss-120b"], ["gemini-pro", "gpt-oss-20b"], ["gpt-oss-20b"]
else:
    generators, reviewers, respondents = ["mock-a", "mock-b"], ["mock-b", "mock-c"], ["mock-c"]

run = zeus.start_run(HERE / "phoneless_schools" / "study.yaml", root="runs",
                     models=str(HERE.parent / "models.yaml"), max_calls=20000)
print("run folder:", run.dir)

zeus.generate_ideas(run, models=generators, n=10,                    # 1. ideas
                    idea_prompts=["propose_mechanisms", "design_experiments"],
                    idea_novelty_attempts=NOVELTY_ATTEMPTS)
zeus.review_ideas(run, reviewers=reviewers, replicates=5)            # 2. peer review + ranking
zeus.iterate_ideas(run, model=generators[0], reviewers=reviewers,    # 2b. learn from feedback
                   replicates=5, max_attempts=3, check_novelty=NOVELTY_ATTEMPTS > 0)
zeus.generate_treatments(run, model=generators[0], top_k=3, n_per_idea=3)   # 3. treatments
zeus.review_treatments(run, reviewers=reviewers, replicates=5)       # 4. treatment review
zeus.select_design(run)                                              # 4b. best/worst/placebo/control

# 5. silicon sample. Replace the file with the census-based population once it is chosen.
population = zeus.load_population(HERE / "population_synthetic_us.csv")
zeus.sample_personas(run, population, n=600, seed=1)
zeus.check_room(run, models=respondents)                             # 5a. room to move (calls reused)
zeus.simulate_responses(run, models=respondents, design="within")

zeus.analyze(run)                                                    # 6. statistics
zeus.plot_results(run)                                               #    figures
