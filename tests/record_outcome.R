# record_outcome.R -- record what steps 1-3 asks the model and writes, on toy data, to compare two versions
# of the code (about a minute; no network, no model).
#
#   Rscript tests/record_outcome.R <code folder> <folder for the recording>
#   diff -r <recording of the old code> <recording of the new code>
#   With a third argument "none", no study explains the concept and steps 1-3 runs once (used by test_offline.R).
#
# Runs the real steps 1-3 of <code folder> on 420 made-up studies with stand-ins for every service:
# fast, then middle, then slow in one folder (caches shared, as in real use), then slow from nothing.
# Saves every request (prompt, system, schema, effort), every search and full-text call, and all output
# files. If a change is meant to leave steps 1-3 alone, diff must print nothing: a changed prompt or cache
# format would make existing results be coded again.

a <- commandArgs(trailingOnly = TRUE)
if (!length(a) %in% 2:3) stop("Usage: Rscript tests/record_outcome.R <code folder> <folder for the recording>")
dir.create(a[2], recursive = TRUE, showWarnings = FALSE); rec <- normalizePath(a[2]); setwd(a[1])
Sys.setenv(LLM_MOCK = "1", OFFLINE = "1", LLM_PARALLEL = "1", EXPL_LIMIT = "0", REFRESH_SEARCHES = "0", LIT_INPUT = "inputs/outcome.json")
suppressPackageStartupMessages({ library(dplyr); library(purrr); library(tibble); library(jsonlite) })

# ---- Toy studies. Number n decides everything about study Pn.
N <- 420
code26 <- function(n) paste0(letters[n %/% 26 + 1], letters[n %% 26 + 1])
lit <- map_dfr(seq_len(N), function(n) tibble(paperId = paste0("P", n),
  title = sprintf("%s affective polarization, case %s", c("Experiment on", "Review of", "Survey of", "Panel of")[n %% 4 + 1], code26(n)),
  year = 2000L + n %% 25L, venue = "Journal", citations = as.integer((n * 37) %% 1000), authors = "A. Author; B. Author",
  doi = paste0("10.1/", n), abstract = paste("This study of affective polarization reports on", paste0("word", code26(n), letters, "x", collapse = " ")),
  pdf = NA_character_, fields = "Political Science", url = NA_character_))
num <- function(id) as.integer(sub("^P", "", id))

log <- character(); note <- function(...) log <<- c(log, paste0(...))
seen <- integer()
labels <- c("partisan media use", "online news exposure", "cross-party contact", "lack of contact", "economic inequality",
            "elite hostility", "odd one", "strange two", "unusual three", "rare four", "lone five", "single six")
code_study <- function(id, again) {
  n <- num(id); full <- again$full
  e <- function(k) list(predictor_as_studied = paste("measure of", labels[k]), finding = paste("Finding", n, k, if (full) "from the full text" else ""),
    predictor = if (n %% 17 == 0 && !again$told) "correlational" else labels[k],
    evidence = c("causal: randomized", "correlational: cross-sectional", "review of other studies")[n %% 3 + 1],
    result = c("increases", "decreases", "null", "mixed/conditional", "not reported")[(n + k) %% 5 + 1])
  role <- c("outcome", "outcome", "mediator", "predictor_only", "descriptive_or_measurement")[if (identical(a[3], "none")) 4 else n %% 5 + 1]
  list(paperId = id, role = role, explanations = if (role %in% c("outcome", "mediator")) lapply(unique(c(n %% 12, (n * 5) %% 7) + 1), e) else list(),
       design = c("survey experiment", "cross-sectional observational", "review/meta-analysis")[n %% 3 + 1], context = "US", future_directions = if (n %% 4 == 0) list(paste("Direction", n)) else list())
}
answer <- function(prompt, schema) {
  ids <- regmatches(prompt, gregexpr("(?<=paperId: )\\S+", prompt, perl = TRUE))[[1]]
  p <- names(schema$properties); pp <- names(schema$properties$papers$items$properties)
  if ("off_topic" %in% p) return(list(off_topic = list()))
  if ("higher_score_means" %in% p) return(list(higher_score_means = "more", reason = "toy"))
  if ("same_concept" %in% p) return(list(same_concept = list("affective polarization")))
  if ("synonyms" %in% p) return(list(synonyms = list("affective polarization", "partisan animosity")))
  if ("about" %in% pp) return(list(papers = lapply(ids, function(i) list(paperId = i, about = c("the subject", "a neighbouring subject", "something else")[num(i) %% 7 %/% 3 + 1],
    approach = c("theoretical", "qualitative", "quantitative", "review")[num(i) %% 4 + 1], level = c("individual", "society or system", "interpersonal or group")[num(i) %% 3 + 1],
    understanding = paste("Understanding", i), tradition = if (num(i) %% 2) "social identity theory" else "", claim = paste("Claim", i)))))
  if ("map_markdown" %in% p) return(list(map_markdown = "### 1. How the subject is understood\nToy map [T1].", understandings = list("Dislike of the other side.", "Distance between camps."), traditions = list("social identity theory")))
  if ("individual_definition" %in% p) return(list(individual_definition = "A person's dislike of the other side.", includes = list("feelings toward the other party's supporters"),
    excludes = list("polarization of party systems"), variants = list("ideological polarization: distance in positions, not feelings"), departs_from_input = "It does not."))
  if ("explanations" %in% pp) {
    skip <- ids[num(ids) %% 23 == 0 & !num(ids) %in% seen]; seen <<- c(seen, num(skip))       # left out once
    how <- list(told = grepl("An earlier coding of this study", prompt), full = grepl("Full text (shortened)", prompt, fixed = TRUE))
    return(list(papers = lapply(setdiff(ids, skip), code_study, again = how)))
  }
  if ("limitations" %in% pp) return(list(papers = lapply(ids, function(i) list(paperId = i, future_directions = list(paste("Read", i)), limitations = list("Small sample")))))
  if ("families" %in% p) {
    x <- function(nm, d) list(definition = d, excludes = "", name = nm)
    return(if (grepl("fit none of its explanations", prompt)) list(families = list(list(family = "rest", explanations = list(x("oddness of the case", "How unusual the case is compared with others")))))
      else if (grepl("Unclear explanations", prompt)) list(families = list())
      else list(families = list(list(family = "media", explanations = list(x("news media use", "Time spent with news media"), x(if (grepl("first version", prompt)) "elite hostility" else "other factors", "Hostile behavior of party leaders"))),
                                list(family = "society", explanations = list(x("contact between groups", "Contact with members of the other group"), x("income inequality", "Differences in income between people"))))))
  }
  if ("sorted" %in% p) {
    l <- regmatches(prompt, gregexpr("(?m)^[0-9]+\\. .*$", prompt, perl = TRUE))[[1]]
    book <- regmatches(prompt, gregexpr("(?m)^[A-Z][0-9]+ = [^:\\[]+", prompt, perl = TRUE))[[1]]
    at <- function(rx) c(sub(" = .*", "", book[grepl(rx, book)]), "none")[1]
    code <- map_chr(l, ~ if (grepl("media|news", .x)) at("news media") else if (grepl("contact", .x)) at("contact") else if (grepl("inequality", .x)) at("inequality")
                        else if (grepl("hostility", .x)) at("hostility") else if (grepl("odd|strange|unusual", .x)) at("oddness") else "none")
    return(list(sorted = map2(as.integer(sub("\\..*", "", l)), seq_along(l), ~ list(no = .x, code = code[[.y]], reversed = grepl("lack of", l[[.y]])))))
  }
  if ("themes" %in% p) return(list(themes = list(list(theme = "More data", summary = "Authors want more data.", keys = list("E1", "E2")))))
  if ("discussion_markdown" %in% p) return(list(discussion_markdown = "### Overview\nToy discussion [E1]."))
  stop("no toy answer for a request with: ", paste(p, collapse = ", "))
}
install <- function() {
  g <- globalenv()
  g$llm_json <- function(prompt, schema, system = NULL, effort = "high") {
    note("LLM effort=", effort, "\nSYSTEM ", system, "\nSCHEMA ", toJSON(schema, auto_unbox = TRUE), "\nPROMPT ", prompt)
    structure(fromJSON(toJSON(answer(prompt, schema), auto_unbox = TRUE), simplifyVector = TRUE), model = "toy")
  }
  g$search_bulk <- function(query, ..., max_results = 1000) { note("SEARCH ", query, " max ", max_results)
    if (grepl("determinant", query)) lit else if (grepl("thermometer", query)) lit[1:30, ] else lit[1:120, ] }
  g$search_count <- function(query) { note("COUNT ", query); if (grepl("affective polarization", query)) 1500L else 0L }
  g$search_titles <- function(query, ...) { note("TITLES ", query); list(total = if (grepl("affective polarization", query)) 1500L else 0L, titles = "Affective polarization in a toy study") }
  g$search_relevant <- function(query, ...) { note("RELEVANT ", query); lit[100:130, ] }
  g$recommend <- function(ids, ...) { note("RECOMMEND ", paste(ids, collapse = " ")); lit[200:220, ] }
  g$foundational_works <- function(ids, ...) { note("FOUNDATIONAL ", paste(ids, collapse = " "))
    structure(mutate(lit[1:8, ], cited_by_n = 8:1), n_lists = 50, n_lists_by_source = c(openalex = 30, semantic_scholar = 20)) }
  g$get_papers <- function(ids, fields = NULL, raw = FALSE) { note("GET ", paste(ids, collapse = " "))
    n <- as.integer(sub("CorpusId:", "", ids)); if (raw) lapply(n, function(i) list(paperId = paste0("P", i), corpusId = i)) else lit[n, ] }
  g$s2_request <- function(url, query = list(), ...) { note("S2 ", basename(url), " ", paste(unlist(query), collapse = " | "))
    list(data = lapply(head(num(strsplit(query$paperIds, ",")[[1]]), 5), function(i) list(paper = list(corpusId = i), snippet = list(text = paste("Passage", i))))) }
  g$ft_get <- function(d, pdf = TRUE) { note("FULLTEXT pdf=", pdf, " ", paste(d$paperId, collapse = " "))
    dir.create(FT_DIR, recursive = TRUE, showWarnings = FALSE)
    n <- num(d$paperId); have <- n %% 3 == 0 | (pdf & n %% 2 == 0); path <- ft_file(d$paperId, ".txt")
    for (i in which(have)) writeLines(c("# source: toy", paste("Introduction", n[i]), "Results", rep("A result line.", 30), "Discussion", "Future research should look further.", "References", "x"), path[i])
    tibble(paperId = d$paperId, ft_source = ifelse(have, if (pdf) "PDF" else "CORE", NA), ft_path = ifelse(have, path, NA)) }
  g$save_bibtex <- function(df, file) writeLines(df$paperId, file)
  g$Sys.sleep <- function(...) NULL
}
run <- function(tier, out, name) {
  Sys.setenv(LIT_TIER = tier, LIT_OUTPUT = out); log <<- character(); seen <<- integer()
  e <- new.env(parent = globalenv())
  e$source <- function(f, local = FALSE, ...) { base::source(f, local = if (isTRUE(local)) e else FALSE); install() }
  base::source("R/step1_outcome_topic.R", local = e)
  to <- file.path(rec, name); unlink(to, recursive = TRUE); dir.create(to)
  clean <- function(x) { x <- gsub(out, "<out>", x, fixed = TRUE); x <- gsub('"(created|generated_at)": ?"[^"]*"', '"\\1": "-"', x); x <- gsub('"models": "[^"]*"', '"models": "-"', x); gsub("_Generated [0-9-]+", "_Generated -", x) }
  writeLines(clean(log), file.path(to, "requests.txt"))
  for (f in list.files(file.path(out, "outcome"), recursive = TRUE)) {
    dir.create(dirname(file.path(to, f)), recursive = TRUE, showWarnings = FALSE)
    writeLines(clean(readLines(file.path(out, "outcome", f), warn = FALSE)), file.path(to, f))
  }
  cat(sprintf("%-12s %d requests to the model, %d other calls, %d files\n", name, sum(startsWith(log, "LLM ")), sum(!startsWith(log, "LLM ")), length(list.files(to, recursive = TRUE))))
}
shared <- tempfile("out_"); fresh <- tempfile("out_")
if (identical(a[3], "none")) { suppressMessages(run("fast", shared, "none")); quit(status = 0) }
suppressMessages({ run("fast", shared, "1_fast"); run("middle", shared, "2_middle"); run("slow", shared, "3_slow"); run("slow", fresh, "4_slow_fresh") })
