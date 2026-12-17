# run_workflow.R -- run the literature-review workflow, step by step.
#
#   Rscript run_workflow.R          run all steps
#   Rscript run_workflow.R 2        run step 2 only (needs step 1's output)
#   Rscript run_workflow.R 1 2      run steps 1 and 2
#   Rscript run_workflow.R 1 --tier middle
#
# Tiers (how much steps 1 and 3 read; step 2 does not use them yet):
#   fast    step 1: at most 350 studies, step 3: at most 150; abstracts only (default)
#   middle  step 1: at most 1,500, step 3: at most 500; + full texts the databases return directly
#             (CORE, Europe PMC) and Semantic Scholar full-text passages, several papers per request
#   slow    all studies; + open-access PDFs; studies are coded again from their full text
# Use the same tier for steps 1 and 3: step 3 relies on step 1's codings.
# The tiers share their caches: a slower tier run later reuses what a faster one did.
#
# You write only the files in inputs/. Everything else is generated:
#   inputs/step1_concept.json     concept, definition, survey item (scored options)
#   inputs/step2_mechanism.json   the mechanism, in plain words
#   (step 3 needs no input: it links the outputs of steps 1 and 2)
#
# Each step writes to output/stepN_*/ :
#   generated.json  what the language model generated from your inputs (readable, editable;
#                   reused until the inputs change -- delete it to regenerate)
#   result.json     inputs + generated content; the next step reads this
#   report.md, all_papers.csv, key_papers.bib
#
# Credentials (never printed):
#   .key            Semantic Scholar API key
#   .env            language model: link= and key= of an OpenAI-compatible endpoint
#                   (optional model=); or .anthropic_key for Claude

STEPS <- c(
  "1" = "R/step1_concept.R",      # literature on the concept (outcome)
  "2" = "R/step2_predictor.R",    # literature on the predictor in the mechanism
  "3" = "R/step3_link.R"          # studies of predictor -> concept (no new input)
  # "4" = "R/step4_....R"         # (to be added)
)

# Work from the folder this file is in
args_all <- commandArgs(trailingOnly = FALSE)
this <- sub("^--file=", "", args_all[grepl("^--file=", args_all)])
if (length(this)) setwd(dirname(normalizePath(this)))

run <- commandArgs(trailingOnly = TRUE)
tier <- "fast"
i <- which(run == "--tier" | startsWith(run, "--tier="))
if (length(i)) {
  tier <- if (run[i[1]] == "--tier") run[i[1] + 1] else sub("^--tier=", "", run[i[1]])
  run <- run[-c(i[1], if (run[i[1]] == "--tier") i[1] + 1)]
}
if (!tier %in% c("fast", "middle", "slow"))
  stop("Unknown tier '", tier, "': use fast, middle or slow", call. = FALSE)
Sys.setenv(LIT_TIER = tier)
message("Tier: ", tier)
if (!length(run)) run <- names(STEPS)
unknown <- setdiff(run, names(STEPS))
if (length(unknown)) stop("Unknown step(s): ", paste(unknown, collapse = ", "), call. = FALSE)

for (s in run) {
  message("\n==================== STEP ", s, ": ", STEPS[[s]], " ====================")
  source(STEPS[[s]], local = new.env())
}
message("\nWorkflow finished. Outputs are in output/.")
