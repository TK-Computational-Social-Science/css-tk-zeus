# Report writing

> **Still to do**
>
> - TODO: Add a literature review on the mechanism and pass it to the prompt.
> - Implement the final step, which compiles each report into a PDF.
> - Leave rejected ideas and treatments out when Zeus writes reports for all ideas.
> - Replace the placeholder author, Optimus Prime.
> - Add report writing to the R package.
> - Add report writing to `run_zeus()`.

Zeus writes a registered report for each research idea in a run. A language model writes the text,
a LaTeX template turns that text into a document, and a final step compiles the document into a PDF.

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
        sources[".bib files"]
    end

    ideas --> idea
    selection --> design
    litreview --> reviews
    litreview -.-> sources

    idea --> prompt["Prompt with<br>writing style guide"]
    design --> prompt
    reviews --> prompt
    prompt --> model["Language model"]
    model --> report["Report .tex<br>(LaTeX template)"]
    sources --> bib["Bibliography .bib"]
    report -- cited keys --> bib
    report -.-> compile["Compilation"]
    bib -.-> compile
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

Zeus then places the four texts in the LaTeX template, which supplies the headings, author, date and
bibliography. In the final step, Zeus compiles the report and its bibliography into a PDF.

## References

Zeus merges the `.bib` files and keeps only the entries that the report cites. When two files define
the same key, Zeus keeps the entry from the first file. It warns you about conflicting entries,
unreadable entries and cited keys that no file contains.

The model never sees the `.bib` files and may cite only the sources in its prompt.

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
    bib_files=["my_sources.bib"],   # optional
)
```

You find the reports in `runs/<folder>/reports/`. Running the step again overwrites your reports, so
copy a report elsewhere before you edit it. Zeus reuses the model's logged answers when the prompt
and settings are unchanged.
