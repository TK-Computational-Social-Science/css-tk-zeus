# Report writing

> **Still to do**
>
> - TODO: Add a literature review on the mechanism and pass it to the prompt.
> - Implement the final step, which compiles each report into a PDF.
> - Leave rejected ideas and treatments out when Zeus writes reports for all ideas.
> - Replace the placeholder author, Optimus Prime.
> - Add report writing to the R package.
> - Add report writing to `run_zeus()` (`zeus-run` already writes the reports, before the experiment).

Zeus writes a registered report (pre-data) for each research idea in a run: the plan of the study,
written before any data are collected, so it states the hypothesis and methods and has no results. In
`zeus-run` the `reports` stage comes before the experiment stages (`sample`, `room`, `responses`,
`analysis`), so a report never sees the data it plans for. A language model writes the text, a LaTeX
template turns that text into a document, and a final step compiles the document into a PDF.

```mermaid
flowchart LR
    subgraph steps["Other steps"]
        ideas["Idea generation"]
        selection["Design selection"]
        litreview["Literature review"]
    end

    subgraph materials["Materials"]
        idea["Research idea<br>ideas.csv"]
        design["Design and treatments<br>design.csv"]
        reviews["Literature review on the<br>dependent variable"]
    end

    ideas --> idea
    selection --> design
    litreview --> reviews

    idea --> prompt["Prompt with<br>writing style guide"]
    design --> prompt
    reviews --> prompt
    prompt --> model["Language model"]
    model --> report["Report .tex<br>(LaTeX template)"]
    report -.-> compile["Compilation"]
    compile -.-> pdf["Report .pdf"]
```

## Materials

For each idea, Zeus takes the idea itself from `ideas.csv`. It adds the treatments that
`design.csv` lists for that idea, together with the placebo and the control. If `design.csv` has no
treatments for the idea, the prompt marks the design as not available.

Zeus also puts the literature review on the dependent variable into the prompt. It reads the review
from `literature_review_dependent_variable.md` in the run folder, which
`run_literature_review_dependent_variable()` writes. If that file is missing, the prompt marks the
review as not available.

## Procedure

Zeus sends the model one prompt per idea. The prompt asks for four texts:

1. a title;
2. an introduction, which explains why the topic matters and states the research question;
3. a theory section, which defines the concepts, explains the mechanism and states exactly one
   hypothesis;
4. a methods section, which describes the survey experiment, the intervention and the control
   condition.

The prompt also gives the model a writing style guide and a word limit of 1,500 words. Zeus does
not check whether the model keeps to that limit. If the model returns a malformed answer, Zeus asks
again, up to two more times.

Zeus then places the four texts in the LaTeX template, which supplies the headings, author and date.
In the final step, Zeus compiles the report into a PDF.

## References

BibTeX handling is commented out. The model cites sources as plain author-year text, and reports have
no reference list.

## Running it

Report writing runs in Python.

```python
import zeus
from zeus.steps import run_literature_review_dependent_variable

run = zeus.open_run("runs/<folder>")
run_literature_review_dependent_variable(run)
zeus.generate_reports(
    run,
    model="tk-qwen",
    ideas=["<idea_id>"],            # leave out for all ideas
)
```

You find the reports in `runs/<folder>/reports/`. Running the step again overwrites your reports, so
copy a report elsewhere before you edit it. Zeus reuses the model's logged answers when the prompt
and settings are unchanged.
