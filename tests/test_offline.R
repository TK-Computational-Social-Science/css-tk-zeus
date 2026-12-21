# test_offline.R -- check the workflow's code without any server or model.
#
#   Rscript tests/test_offline.R
#
# 1. Unit checks of pieces that broke before (combining parallel answers, reshaping model
#    answers, clustering, mock answers that echo study ids).
# 2. A complete steps 1-3 (fast tier) on 15 studies with mock model answers (LLM_MOCK=1) and
#    no network (OFFLINE=1), in a temporary folder, with made-up saved searches.
#    It must produce a report with all sections. Needs nothing in output/.
# Runs in about a minute. Nothing in output/ is changed.

args_all <- commandArgs(trailingOnly = FALSE)
this <- sub("^--file=", "", args_all[grepl("^--file=", args_all)])
if (length(this)) setwd(dirname(dirname(normalizePath(this))))
Sys.setenv(LLM_MOCK = "1", OFFLINE = "1")
suppressMessages({ source("R/semantic_scholar_lit_review.R"); source("R/llm.R"); source("R/clustering.R") })
fails <- 0
check <- function(ok, what) { cat(if (isTRUE(ok)) "  OK    " else "  FAIL  ", what, "\n", sep = ""); if (!isTRUE(ok)) fails <<- fails + 1 }

cat("1. Unit checks\n")
x <- setNames(list(tibble(a = letters[1:40]), NULL, tibble(a = letters[1:11])), c("1", "2", "13"))
check(nrow(bind_rows(tibble(a = character()), unname(x))) == 51, "parallel answers (a named list with gaps) combine into rows")
df_rows <- function(df) if (!is.data.frame(df) || !nrow(df)) list() else
  lapply(seq_len(nrow(df)), function(i) lapply(df, function(col) if (is.list(col)) col[[i]] else col[i]))
r <- df_rows(data.frame(id = c("a", "b"), n = 1:2))
check(length(r) == 2 && r[[2]]$id == "b", "model answers reshape into one list per study")
lab <- c("exposure to partisan media", "partisan media use", "partisan news exposure", "cross-party contact",
         "interparty contact", "positive cross-party contact", "economic inequality", "income inequality")
cl <- cluster_texts(lab, per_cluster = 3)
check(length(cl$cluster) == length(lab) && cl$cluster[1] == cl$cluster[2] && cl$cluster[4] == cl$cluster[5],
      sprintf("clustering groups similar labels (%s)", cl$method))
check(nrow(tfidf_vectors(c("the party's voters", "voter age", "contact"))) == 3, "labels with a possessive 's can be compared")
m <- llm_json("paperId: P1\nx\npaperId: P2\ny", obj_schema(list(papers = list(type = "array",
       items = obj_schema(list(paperId = list(type = "string"), role = list(type = "string", enum = list("outcome", "other"))))))))
check(identical(as.character(m$papers$paperId), c("P1", "P2")), "mock answers echo the study ids asked about")

# Endpoints: moving down the list and coming back (R/llm.R). Three made-up endpoints; the request function is replaced.
local({
  keep <- list(LLM_ENDPOINTS, .openai_json_ep); on.exit({ LLM_ENDPOINTS <<- keep[[1]]; .openai_json_ep <<- keep[[2]] })
  LLM_ENDPOINTS <<- .label_endpoints(lapply(c("first", "second", "third"), function(m) list(link = "http://test.invalid/v1", key = "k", model = paste0("toy-", m))))
  for (e in LLM_ENDPOINTS) unlink(.ep_file(e))
  plan <- list(); asked <- character()
  .openai_json_ep <<- function(ep, prompt, schema, system = NULL, tries = 3, effort = NULL) {
    asked <<- c(asked, ep$model); p <- plan[[ep$model]] %||% "ok"
    if (p != "ok") .llm_fail(p, paste("made-up failure:", p))
    structure(list(a = "x"), chars = 1000, timed = TRUE)
  }
  ask <- function() suppressMessages(attr(.openai_json("p", list()), "model"))
  back <- function(m) { e <- LLM_ENDPOINTS[[m]]; st <- .ep_state(e); st$until <- 0; .ep_save(e, st) }      # as if its pause were over
  check(ask() == "toy-first", "the first endpoint on the list answers while it works")
  plan[["toy-first"]] <- "busy"
  a <- c(ask(), ask()); asked <- character(); b <- ask()
  check(all(c(a, b) == "toy-second") && identical(asked, "toy-second"), "an endpoint that fails twice is set aside and the next one answers at once")
  plan[["toy-first"]] <- "ok"; back(1); asked <- character()
  check(ask() == "toy-first" && .ep_state(LLM_ENDPOINTS[[1]])$pause == 0, "when its pause is over it is tried again and takes its place back")
  plan[["toy-first"]] <- "busy"; ask(); ask(); back(1); ask()
  check(.ep_state(LLM_ENDPOINTS[[1]])$pause == 4, "an endpoint that fails again when tried is set aside for twice as long")
  plan[["toy-second"]] <- "quota"; asked <- character()
  check(ask() == "toy-third" && .ep_state(LLM_ENDPOINTS[[2]])$pause == 10 && identical(asked, c("toy-second", "toy-third")), "a used-up plan sets an endpoint aside at once, for 10 minutes")
  plan[["toy-third"]] <- "too_long"; plan[["toy-first"]] <- "ok"
  check(ask() == "toy-first" && .ep_state(LLM_ENDPOINTS[[3]])$until == 0, "a request too long for an endpoint goes on down the list without counting against it")
  plan <- list(); for (e in LLM_ENDPOINTS) unlink(.ep_file(e))
  suppressMessages(for (i in 1:3) .ep_ok(LLM_ENDPOINTS[[1]], 5, 1000))
  check(.ep_state(LLM_ENDPOINTS[[1]])$until == 0, "an endpoint writing 200 characters a second stays")
  suppressMessages(for (i in 1:6) .ep_ok(LLM_ENDPOINTS[[1]], 14, 1000))
  check(.ep_state(LLM_ENDPOINTS[[1]])$until == 0, "a drop to a third of its speed that is still fast in plain terms does not set it aside")
  check(smaller_batch(5, 2, 10) == 2 && smaller_batch(5, 9, 10) == 5 && smaller_batch(1, 0, 4) == 1,
        "requests are halved when a round returns under 70% of the studies asked for, and not otherwise")
  local({
    suppressMessages({ source("R/openalex.R"); source("R/tags.R"); source("R/studies.R"); source("R/coding.R") })
    t1 <- list(tibble(id = c("a", "b"), name = c("A", "B"), score = c(0.5, 0.3)), tibble(id = c("a", "c"), name = c("A", "C"), score = c(0.4, 0.9)), tibble())
    k <- add_up_tags(t1)
    check(identical(k$id, c("a", "c")) && k$n_titles[1] == 2 && k$score[1] == 0.5, "tags are kept when two titles got them or one with a high score, the most supported first")
    check(identical(tag_names(list(keywords = tibble(id = "a", name = "Out-Party Hostility", alternatives = "partisan animosity; x"))), c("out-party hostility", "partisan animosity")),
          "candidate names come from the keywords and their alternatives, lowercase, too short ones left out")
    check(identical(tag_names(list(keywords = tibble(id = c("a", "b", "c"), name = c("first name", "chance tag", "sure tag"), n_titles = c(3, 1, 1),
                                                     score = c(0.5, 0.7, 0.95), alternatives = c("first alias", "", "")))), c("first name", "first alias", "sure tag")),
          "a keyword one title got is a candidate name only with a high score; alternatives follow their keyword")
    check(identical(not_a_study(c("Replication Data for: Elite Interactions", "The Effects of the Election on Polarization: Pre-Analysis Plan",
                                  "Stage 1 Registered Report: Do Surveys Overestimate It?", "Data and the replication crisis", "A study", "Another study"),
                                c(NA, NA, NA, "article", "dataset", "article")),
                    c(TRUE, TRUE, TRUE, FALSE, TRUE, FALSE)), "not_a_study drops replication data, plans, registrations and datasets, not studies")
    tf <- tibble(paperId = c("a", "b", "c"), found_by = c("tags", "meaning", "meaning"), tagged = c(TRUE, TRUE, FALSE))
    check(identical(tag_only(tf), c(TRUE, FALSE, FALSE)) && identical(tagged_ids(tf), c("a", "b")) &&
          identical(tagged_ids(select(tf, -tagged)), "a"), "works found by tags alone are told apart; older saved results without `tagged` still work")
    im <- importance(both = c(TRUE, FALSE, FALSE), closeness = c(0.2, 0.9, 0.1), citations = c(10, 10, 5000), year = c(2020, 2024, 1990), this_year = 2026)
    check(im[1] > im[3] && im[2] > im[3], "importance puts a study found two ways and a close recent one ahead of a distant classic")
    d <- tibble(paperId = paste0("N", 1:700), title = paste("named study", 1:700), year = 2020L, venue = "J", citations = 700:1, authors = "A", doi = NA_character_,
                abstract = map_chr(1:700, ~ paste("abstract", .x, paste(rep(paste0("w", .x, letters), 12), collapse = " "))), pdf = NA_character_, found_by = "core")
    ex <- mutate(d[1:300, ], paperId = paste0("X", 1:300), title = paste("other study", 1:300), abstract = paste(abstract, "extra"), found_by = "definition")
    sel <- select_studies(d, "fast", extra = ex, score = setNames(c(700:1, 300:1), c(d$paperId, ex$paperId)))
    check(nrow(sel$studies) == 600 && sel$n_extra == 100 && all(sel$studies$found_by[startsWith(sel$studies$paperId, "X")] == "tags"),
          "fast codes 600 studies, at most a sixth of them found without a name, and marks those")
    check(nrow(select_studies(d, "fast")$studies) == 600 && nrow(select_studies(d[1:50, ], "slow", extra = ex)$studies) == 350 &&
          nrow(select_studies(d[0, ], "slow", extra = ex[1:20, ])$studies) == 20,
          "without extra studies the names fill the limit; slow adds a fifth or the middle tier's room; no named study at all still gives a selection")
  })
  suppressMessages(for (i in 1:6) { .ep_ok(LLM_ENDPOINTS[[1]], 60, 1000); if (.ep_state(LLM_ENDPOINTS[[1]])$until > 0) break })
  check(.ep_state(LLM_ENDPOINTS[[1]])$until > 0 && ask() == "toy-second", "an endpoint that slows to a fraction of its own speed is set aside")
  back(1); suppressMessages(.ep_ok(LLM_ENDPOINTS[[1]], 5, 1000))
  check(ask() == "toy-first", "and is back once an answer is fast again")
  suppressMessages(.ep_ok(LLM_ENDPOINTS[[1]], 300, 40))
  check(.ep_state(LLM_ENDPOINTS[[1]])$until == 0, "short answers do not count toward speed")
  for (e in LLM_ENDPOINTS) unlink(.ep_file(e))
})

# Embeddings (R/clustering.R): the server does not give the same vectors twice, so a call's vectors are saved and read again.
local({
  keep <- list(LLM_EMBED, embed_request, Sys.getenv(c("LLM_MOCK", "LIT_OUTPUT"), unset = NA))
  on.exit({ LLM_EMBED <<- keep[[1]]; embed_request <<- keep[[2]]
            for (v in names(keep[[3]])) if (is.na(keep[[3]][[v]])) Sys.unsetenv(v) else do.call(Sys.setenv, setNames(list(keep[[3]][[v]]), v)) })
  d <- tempfile(); Sys.setenv(LIT_OUTPUT = d, LLM_MOCK = "0"); calls <- 0
  LLM_EMBED <<- list(link = "http://test.invalid/v1", key = "k", model = "toy-embed")
  embed_request <<- function(texts) { calls <<- calls + 1; matrix(runif(length(texts) * 8), length(texts), 8) }
  a <- embed_texts(c("one", "two", "three")); b <- embed_texts(c("one", "two", "three")); c2 <- embed_texts(c("one", "two"))
  check(identical(a, b) && calls == 2 && identical(dim(a), c(3L, 8L)) && nrow(c2) == 2 && length(list.files(file.path(d, "embeddings"))) == 2,
        "the embeddings of a call are saved, and the same call again reads them")
  unlink(d, recursive = TRUE)
})

# Reasoning in circles (R/llm.R): the request is asked once more, with some randomness; a second time it fails as a bad answer.
local({
  keep <- .post_chat; on.exit(.post_chat <<- keep)
  ep <- list(link = "http://test.invalid/v1", key = "k", model = "toy-circles", label = "toy-circles")
  for (q in c("temperature", "effort")) unlink(.ep_file(ep, paste0("quirk", q)))
  temps <- list(); answers <- list(list(status = NA, circles = TRUE, error_text = "the model's reasoning repeats itself (40,000 characters of it, no answer)"),
                                   list(status = 200, content = '{"a": "x"}', finish_reason = "stop"))
  .post_chat <<- function(url, json, stream, key) { temps[[length(temps) + 1]] <<- fromJSON(json)$temperature; answers[[min(length(temps), length(answers))]] }
  sch <- obj_schema(list(a = list(type = "string")))
  r <- suppressMessages(.openai_json_ep(ep, "p", sch))
  check(identical(r$a, "x") && length(temps) == 2 && temps[[1]] == 0 && temps[[2]] == 0.7, "a request whose reasoning runs in circles is asked again with some randomness")
  temps <- list(); answers <- answers[1]
  e <- tryCatch(suppressMessages(.openai_json_ep(ep, "p", sch)), error = function(e) e)
  check(inherits(e, "llm_fail") && e$kind == "bad" && length(temps) == 2, "and counts as a bad answer when it circles twice")
})

# A rate limit wrapped in another status (R/llm.R): waited for and asked again, and the pace of the requests is set to the limit named.
local({
  keep <- .post_chat; keep_cd <- .llm_cooldown; on.exit({ .post_chat <<- keep; .llm_cooldown <<- keep_cd })
  ep <- list(link = "http://limit.invalid/v1", key = "k", model = "toy-limit", label = "toy-limit")
  gate <- "llm_limitinvalid"; unlink(.llm_gap_file(gate))
  n <- 0; waits <- c()
  limit <- list(status = 400, error_text = '{"detail":"429: Rate limit exceeded (40 requests per minute). Try again in 3s or request access"}')
  .post_chat <<- function(url, json, stream, key) { n <<- n + 1; if (n <= 4) limit else list(status = 200, content = '{"a": "x"}', finish_reason = "stop") }
  .llm_cooldown <<- function(wait = NULL, server = NULL) { if (!is.null(wait)) waits <<- c(waits, wait); invisible() }
  before <- .llm_gap(gate)
  r <- suppressMessages(.openai_json_ep(ep, "p", obj_schema(list(a = list(type = "string")))))
  check(identical(r$a, "x") && n == 5 && all(waits == 5) && before == 0.5 && abs(.llm_gap(gate) - 1.65) < 0.01,
        "a rate limit wrapped in HTTP 400 is waited for and asked again (4 times here), and later requests start 1.65 s apart")
  unlink(.llm_gap_file(gate))
})

source("R/studies.R")
check(all(has_name(c("Affective Polarisation in Europe", "outparty animosity", "out\u2013party animosity"), c("affective polarization", "out-party animosity"))) &&
      !has_name("polarization of light", "affective polarization"), "names match British spelling and hyphen variants")
check(identical(shorter_names(c("affective political polarization", "party animosity")), c("political polarization", "affective polarization", "affective political")),
      "shorter forms of a long name are found")
ab <- paste("participants either reduced their exposure to online political articles during several weeks or greatly increased",
            "consumption while surveys measured knowledge attitudes wellbeing partisan feelings across three different countries")
d <- tibble(paperId = c("a", "b", "c", "d"), title = c("Null effects of news exposure", "Correction: Null effects of news exposure",
            "A causal test of a news vacation", "Something else entirely"), abstract = c(ab, ab, ab, "Short unrelated text about voting rules"),
            doi = c("10.1057/x", "10.1057/y", "10.21203/rs.3.rs-1/v1", "10.1/z"), venue = "", citations = c(5, 9, 50, 1))
u <- dedupe_studies(d)
check(identical(u$paperId, c("a", "d")) && u$n_versions[1] == 3, "article, correction and preprint merge into the article")
ty <- study_type(c("A systematic review of media effects", "Survey experiment on contact", "Trends in Europe", "An overview of my data"),
                 c("", "We randomized", "Panel data. The manuscript passed peer review.", ""))
check(identical(ty, c("review", "experiment", "other", "review")), "study types: 'peer review' alone is not a review")
pk <- pick_by_shares(tibble(paperId = as.character(1:100), citations = 100:1), rep(c("experiment", "other"), c(90, 10)), 20,
                     c(review = .2, experiment = .4, other = .4))
check(nrow(pk) == 20 && sum(as.integer(pk$paperId) > 90) == 8, "shares hold when one type dominates; empty shares are refilled")
al <- list(role = c("outcome", "not_about_concept"), design = c("survey experiment", "unclear"), evidence = c("causal: randomized", "unclear"),
           result = c("increases", "null", "not reported"))
ex <- function(lab, res = "increases", fin = "More hostility") list(predictor = lab, predictor_as_studied = "x", finding = fin, evidence = "unclear", result = res)
pc <- list(role = "outcome", design = "unclear", explanations = list(ex("correlational"), ex("partisan media use"), ex("family ties", "null", "Tested; abstract reports no results")))
check(length(coding_problems(pc, al)) == 2, "checks catch an empty label and a 'null' without a result")
cc <- clean_coding(pc, al)
check(length(cc$explanations) == 2 && cc$explanations[[2]]$result == "not reported" && !length(coding_problems(cc, al)), "what still fails is taken out or corrected")

# The codebook, with a stand-in model, on a topic unrelated to the example
source("R/codebook.R")
pr <- function(n) codebook_problems(tibble(family = "f", name = n, definition = "A definition that is long enough.", excludes = ""), "employee burnout")
check(all(pr(c("drivers of employee burnout", "attempts to reduce stress", "other factors", "work conditions")) != ""), "rules reject restated, method and catch-all names")
check(all(pr(c("weekly working hours", "supervisor support", "perceived job insecurity", "sleep quality")) == ""), "rules accept real causes")
it <- tibble(label = c("long hours", "overtime", "lack of rest", "boss support", "manager backing", "shoe size", "noise a", "noise b", "noise c"))
it$text <- paste0(it$label, ": x")
set.seed(1); wd <- paste0("w", 1:60)
many <- vapply(1:400, function(i) paste(sample(wd, 3), collapse = " "), "")
tg <- tight_groups(gsub("([0-9])", "x\\1", chartr("0123456789", "abcdefghij", many)), max_groups = 50)
check(max(tg$group) == 50 && max(table(tg$group)) < 60 && tg$show == 8, "too many predictors for one request make even groups, not one big one")
place <- c(C1 = "hours|overtime|rest", C2 = "boss|manager", C3 = "noise"); n_ask <- 0
fake <- function(prompt, schema, system, effort) {
  n_ask <<- n_ask + 1
  if (!is.null(schema$properties$polarity)) {                    # the direction check: "long hours" is (wrongly) called reversed, "lack of rest" is left out
    l <- regmatches(prompt, gregexpr("(?m)^[0-9]+\\. .*$", prompt, perl = TRUE))[[1]]; l <- l[!grepl("lack of", l)]
    return(list(polarity = data.frame(no = as.integer(sub("\\..*", "", l)), direction = ifelse(grepl("long hours", l), "reversed", "same"))))
  }
  e <- function(n, d) data.frame(definition = d, excludes = "", name = n)
  fam <- function(...) list(families = tibble(family = c("workload", "support", "place"), explanations = list(...)))
  if (grepl("Unclear explanations", prompt)) return(list(families = data.frame()))                      # no better definition: dissolve
  if (!is.null(schema$properties$families)) return(if (grepl("first version", prompt))
    fam(e("working hours", "Time spent at work each week"), e("supervisor support", "Help given by the direct manager"), e("office noise", "Sound level where people work")) else
    fam(e("drivers of employee burnout", "Anything that matters for it"), e("supervisor support", "Help given by the direct manager"), e("office noise", "Sound level where people work")))
  l <- regmatches(prompt, gregexpr("(?m)^[0-9]+\\. .*$", prompt, perl = TRUE))[[1]]
  code <- vapply(l, function(x) c(names(place)[vapply(place, grepl, TRUE, x)], "none")[1], "")
  if (grepl("noise a", prompt) && !grepl("[support]", prompt, fixed = TRUE)) code[grepl("noise", l)] <- "C2"   # the second sorting disagrees on noise
  list(sorted = data.frame(no = as.integer(sub("\\..*", "", l)), code = unname(code), reversed = grepl("lack of", l)))
}
pd <- tempfile(); dir.create(pd)
b <- suppressMessages(build_clusters(it, "employee burnout", "Exhaustion from work.", "employee burnout", fake, pd))
where <- setNames(b$assignments$cluster, b$assignments$label)
check(identical(b$clusters$name, c("working hours", "supervisor support")) && where[["overtime"]] == "working hours", "a codebook that breaks the rules is corrected")
check(where[["shoe size"]] == NO_FIT && b$assignments$polarity[3] == "reversed", "a predictor may fit nothing; 'lack of' is reversed")
check(b$assignments$polarity[1] == "reversed" && b$assignments$polarity[2] == "same" && b$quality$direction_checked >= 4 && b$quality$direction_changed == 1,
      "the direction of each predictor is asked again on its own: that answer counts, and an unanswered one keeps the sorting's")
bad_first <- 0
flaky <- function(prompt, schema, system, effort) { if (!is.null(schema$properties$families) && (bad_first <<- bad_first + 1) == 1) return(list(families = data.frame())); fake(prompt, schema, system, effort) }
pd2 <- tempfile(); dir.create(pd2)
b0 <- tryCatch(suppressMessages(build_clusters(it, "employee burnout", "Exhaustion from work.", "employee burnout", flaky, pd2)), error = function(e) NULL)
b2 <- suppressMessages(build_clusters(it, "employee burnout", "Exhaustion from work.", "employee burnout", flaky, pd2))
check(is.null(b0) && identical(b2$clusters$name, b$clusters$name), "an empty codebook answer is not kept: the next attempt asks again and gets one")
check(where[["noise a"]] == NO_FIT && b$quality$dissolved == 1, "an explanation two sortings disagree on is dissolved")
n1 <- n_ask; invisible(suppressMessages(build_clusters(it, "employee burnout", "Exhaustion from work.", "employee burnout", fake, pd)))
check(n_ask == n1, "a rerun asks the model nothing again")
lo <- tibble(label = c("women", "female staff", "female sex", "night work", "odd a", "odd b")); lo$text <- paste0(lo$label, ": x")
cb0 <- tibble(code = "C1", family = "workload", name = "night work", definition = "Work done during the night", excludes = "")
add_fake <- function(prompt, schema, system, effort) {
  if (!is.null(schema$properties$families)) return(list(families = tibble(family = c("people", "rest"), explanations = list(
    data.frame(definition = "Being a woman rather than a man", excludes = "", name = "female sex"), data.frame(definition = "Anything that is left over", excludes = "", name = "other factors")))))
  l <- regmatches(prompt, gregexpr("(?m)^[0-9]+\\. .*$", prompt, perl = TRUE))[[1]]
  list(sorted = data.frame(no = as.integer(sub("\\..*", "", l)), code = ifelse(grepl("wom|fem", l), "A1", "none"), reversed = FALSE))
}
am <- suppressMessages(add_missing(lo, tibble(no = 1:6, code = c("", "", "", "C1", "", ""), reversed = FALSE, missing = FALSE), cb0, "employee burnout", "employee burnout", add_fake, NULL, lapply))
check(am$added == 1 && identical(am$s$code, c("A1", "A1", "A1", "C1", "", "")) && identical(am$cb$name, c("night work", "female sex")), "an explanation the codebook missed is added, a catch-all is not")
# A second round takes in what the first left, with codes of its own.
hi <- tibble(label = c("women", "female staff", "young age", "age in years", "old age", "age over 50", "average age", "night work")); hi$text <- paste0(hi$label, ": x")
two_fake <- function(prompt, schema, system, effort) {
  second <- grepl("Being a woman", prompt)
  if (!is.null(schema$properties$families)) return(list(families = tibble(family = "people", explanations = list(
    if (second) data.frame(definition = "Number of years a person has lived", excludes = "", name = "age in years")
    else data.frame(definition = "Being a woman rather than a man", excludes = "", name = "female sex")))))
  l <- regmatches(prompt, gregexpr("(?m)^[0-9]+\\. .*$", prompt, perl = TRUE))[[1]]
  list(sorted = data.frame(no = as.integer(sub("\\..*", "", l)), reversed = FALSE,
    code = ifelse(grepl("wom|fem", l), "A1", ifelse(second & grepl("age", l) & grepl("A2 =", prompt), "A2", "none"))))
}
am2 <- suppressMessages(add_missing(hi, tibble(no = 1:8, code = c(rep("", 7), "C1"), reversed = FALSE, missing = FALSE), cb0, "employee burnout", "employee burnout", two_fake, NULL, lapply))
check(am2$added == 2 && identical(am2$s$code, c("A1", "A1", rep("A2", 5), "C1")), "additions are repeated while many predictors fit none")
bad1 <- list(role = "outcome", design = al$design[1], explanations = list(list(finding = "f", predictor = "overtime hours", evidence = al$evidence[1],
  result = al$result[1], `predictor_as_studied extra` = "Hours of overtime per week")))
check(any(grepl("has no predictor_as_studied", coding_problems(bad1, al))) &&
        clean_coding(bad1, al)$explanations[[1]]$predictor_as_studied == "Hours of overtime per week", "a finding without its predictor's wording is asked again, then filled in")

ds <- suppressMessages(drop_single(mutate(lo, studies = list("p1", "p2", "p3", "p4", "p5", "p5")), tibble(no = 1:6, code = c("A1", "A1", "A1", "C1", "C2", "C2"), reversed = FALSE, missing = FALSE),
  bind_rows(am$cb, tibble(code = "C2", family = "f", name = "odd", definition = "Odd things at work", excludes = "")), add_fake, NULL, lapply))
check(identical(ds$cb$name, "female sex") && ds$dropped == 2 && identical(ds$s$code, c("A1", "A1", "A1", "", "", "")), "an explanation resting on one study is dropped")

# The search cache
source("R/cache.R")
cache_dir <- tempfile(); cached <- suppressMessages(search_cache(cache_dir, list(names = "a"))); n_calls <- 0
search <- function(x) { n_calls <<- n_calls + 1; x }
r1 <- cached("down", search(tibble()), complete = function() FALSE)
r2 <- cached("down", search(tibble(paperId = "p")))
r3 <- cached("down", search(tibble(paperId = "q")))
check(nrow(r1) == 0 && r2$paperId == "p" && r3$paperId == "p" && n_calls == 2, "a failed search is not saved, a complete one is reused")
c2 <- suppressMessages(search_cache(cache_dir, list(names = "a"))); r4 <- c2("down", search(tibble(paperId = "z")))
c3 <- suppressMessages(search_cache(cache_dir, list(names = "b"))); r5 <- c3("down", search(tibble(paperId = "new")))
check(r4$paperId == "p" && r5$paperId == "new", "saved searches survive a rerun and are cleared when what they are based on changes")

# The run's memory (R/memory.R): names of pages, and each lint rule on made-up records.
source("R/memory.R")
check(mem_slug("Éva's Sorting — Test!") == "eva-s-sorting-test" && mem_slug(NA) == "", "page names are plain ASCII")
pp <- mem_paper_pages(c("A. Smith; B. Jones", "A. Smith", NA), c("2020", "2020", NA), c("Trust and the party", "Trust and the party", NA), c("abc123", "def456", "x"))
check(!anyDuplicated(pp) && startsWith(pp[1], "smith-2020-trust-party") && pp[3] == "nd", "paper pages get unique, readable names")
check(identical(keys_cited("a [E6, E72] b [S1][P3; P4] c [E9] d [note]"), c("E6", "E72", "S1", "P3", "P4", "E9")), "cited keys are found, also in groups")
mk <- function(...) tibble::tibble(...)
lk <- mk(step = c("3", "3", "3", "7"), from_id = c("explanation:x", "explanation:y", "explanation:z", "predictor"), to_id = "outcome",
         relation = c("explains", "explains", "explains", "direct test"), studies = c(5L, 1L, 6L, 9L), inc = c(2L, 1L, 6L, 8L), dec = c(3L, 0L, 0L, 1L),
         nul = 0L, mix = 0L, causal_studies = c(1L, 0L, 0L, 2L), verdict = c("mixed", "too few studies", "confident: increases", NA), verdict_causal = NA_character_)
cm <- mk(step = c("3", "3", "6", "6", "6", "6", "7"), paperId = c("a", "b", "c", "d", "e", "f", "g"), key = c("E1", "E2", "P1", "P2", "P3", "P4", "S1"),
         from_id = c("explanation:x", "explanation:x", "predictor", "predictor", "predictor", "predictor", "predictor"),
         to_id = c("outcome", "outcome", "effect:ungrouped", "effect:ungrouped", "effect:w", "effect:w", "outcome"),
         counted = c("increases", "decreases", "null", "null", "increases", "increases", "increases"), causal = FALSE,
         relevance = c(NA, NA, NA, NA, NA, NA, "direct"), read_from = c("abstract", "abstract", NA, NA, NA, NA, "abstract"))
rd <- mk(paperId = c("a", "a", "a", "b", "b", "h", "h"), step = c("3", "3", "7", "3", "3", "3", "3"), basis = c("abstract", "full text", "abstract", "abstract", "full text", "abstract", "full text"),
         role = c("outcome", "not_about_concept", NA, "outcome", "outcome", "outcome", "outcome"), relevance = c(NA, NA, "direct", NA, NA, NA, NA),
         results = c("increases", "", "", "not reported", "increases", "increases", "decreases"),
         design = c("cross-sectional observational", "cross-sectional observational", "survey experiment", NA, NA, NA, NA))
L <- mem_lint(cm, lk, rd)
r_of <- function(rule) L$subject[L$rule == rule]
check(length(r_of("opposite")) == 1 && grepl("^explanation:x", r_of("opposite")) && !any(grepl("direct", r_of("opposite"))),
      "lint: opposite findings flagged when the smaller side is at least a fifth (2 vs 3, not 8 vs 1)")
check(length(r_of("thin")) == 1 && grepl("explanation:y", r_of("thin")) && length(r_of("no_causal")) == 1 && grepl("explanation:z", r_of("no_causal")),
      "lint: a link on one paper, and a confident verdict without a causal study")
ft <- L[L$rule == "ft_disagrees", ]
check(nrow(ft) == 2 && setequal(ft$papers, c("a", "h")), "lint: a changed role or reversed direction in the full text is flagged, a direction it only adds is not")
check(any(L$rule == "design" & L$papers == "a"), "lint: an experiment in one step and an observational study in another")
check(sum(L$rule == "ungrouped") == 1 && grepl("step 6", r_of("ungrouped")), "lint: many findings without a place are flagged (step 6: 2 of 4), none are not (step 3)")
check(any(L$rule == "abstract_only" & L$papers == "g"), "lint: a direct test read only as an abstract goes to the reading list")
check(nrow(mem_lint(cm[0, ], lk[0, ], rd[0, ])) == 0, "lint: empty records give no flags and no error")

# Dreams (R/dream.R): the checks that decide, with made-up answers.
source("R/dream.R")
inc <- c(rep("increases", 4), rep("decreases", 4))
check(split_check(inc, c(rep("yes", 4), rep("no", 4)))$accepted, "blind split: a question that separates the two directions is accepted")
check(!split_check(inc, rep(c("yes", "no"), 4))$accepted && !split_check(inc, c("yes", "yes", rep("no", 6)))$accepted,
      "blind split: one that does not, or that leaves fewer than three studies on a side, is rejected")
check(dir_of("confident: increases", 9, 0) == "increases" && dir_of("mixed", 6, 2, 1, 1) == "mostly increases" && dir_of("mixed", 2, 0) == "unclear" &&
      dir_of("too few studies", 2, 0) == "unclear" && dir_of("mostly null", 3, 0, 6) == "unclear" && dir_of("mixed", 3, 1, 4, 0) == "unclear",
      "a direction needs a confident verdict, or 3 studies one way that are twice the other side and half of all results")
og <- opposite_groups(tibble(key = c("a", "a", "b", "c", "d", "e", "f"), cluster = "g", as_studied = "x", design = "d", context = "c",
                             counted = c("increases", "decreases", "increases", "increases", "decreases", "decreases", "not reported")), "x", function(n) n)
check(length(og) == 1 && og[[1]]$n == 5 && sum(og[[1]]$rows$dir == "increases") == 2 && sum(og[[1]]$rows$dir == "decreases") == 2,
      "opposite findings are counted one result per study, as the verdicts count them (a study with both is mixed)")
check(split_check(c(inc, "increases"), c(rep("yes", 4), rep("no", 4), NA))$accepted && split_check(c(inc, "increases"), c(rep("yes", 4), rep("no", 4), NA))$unclear == 1,
      "a study the model left out is on neither side of a blind split")
check(setequal(mem_countries("A survey in Germany and the United States"), c("Germany", "United States")) && !length(mem_countries("Latin Americans in a lab")) && !length(mem_countries(NA)),
      "countries are read from a study's context")
check(identical(mem_tag("verdict", c("Mostly null", "mostly null", NA)), "verdict/mostly-null"), "tags are lowercase, hyphenated and unique")
check(resolve_name("“political trust” measures confidence in institutions", c("trust", "political trust")) == "political trust" &&
      is.na(resolve_name("nothing listed", c("trust"))), "a name is found in an answer that wraps it in a sentence")
check(is.na(question_problem("Was it an experiment?")) && !is.na(question_problem("Does the study use (e.g.) a panel?")) &&
      !is.na(question_problem("Was it a survey, a panel or an experiment in the United States, Korea or Spain?")) &&
      !is.na(question_problem(paste(rep("word", 25), collapse = " "))), "a moderator question must name one general property in at most 20 words")
droot <- file.path(tempdir(), "dream_unit"); unlink(droot, recursive = TRUE)
real_json <- llm_json
llm_json <- function(prompt, schema, system = NULL, effort = "high") {
  if ("question" %in% names(schema$properties)) return(list(question = "Was it an experiment?", why = "Designs differ."))
  keys <- regmatches(prompt, gregexpr("(?<=\\[)K[0-9]+(?=\\])", prompt, perl = TRUE))[[1]]
  list(answers = lapply(keys, function(k) list(key = k, answer = if (as.integer(sub("K", "", k)) <= 4) "yes" else "no")))
}
grp <- list(list(id = "explanation:x", name = "x", about = "x", n = 8L, rows = tibble::tibble(key = paste0("K", 1:8), text = "a study", result = inc, dir = inc)))
mods <- dream_moderators(droot, grp, "step3", Inf, "the outcome")
check(length(mods) == 1 && mods[[1]]$fate == "accepted" && grepl("4 of 4 studies find that it increases", mods[[1]]$line), "a moderator that splits the findings is accepted and stated with its numbers")
n_ask <- 0; llm_json <- function(...) { n_ask <<- n_ask + 1; stop("server down") }
mods2 <- dream_moderators(droot, grp, "step3", Inf, "the outcome")
check(n_ask == 0 && identical(mods2[[1]]$fate, "accepted"), "a rerun asks nothing again (answers are saved)")
mods3 <- dream_moderators(file.path(tempdir(), "dream_unit2"), grp, "step3", Inf, "the outcome")
check(length(mods3) == 1 && mods3[[1]]$fate == "untested", "a server that fails leaves the proposal untested, without an error")
llm_json <- real_json

cat("2. Steps 1-3, fast tier, 15 studies, mock model, no network\n")
{
  # Made-up generated.json and saved searches, in the form steps 1-3 writes them.
  tmp <- file.path(tempdir(), "offline_test"); unlink(tmp, recursive = TRUE)
  out <- file.path(tmp, "outcome"); dir.create(out, recursive = TRUE)
  inp1 <- jsonlite::read_json("inputs/outcome.json", simplifyVector = TRUE)
  invisible(suppressMessages(generate_cached(file.path(out, "generated.json"), inp1[setdiff(names(inp1), "desired_direction")],
    "x", obj_schema(list(synonyms = str_array("x"))))))
  concept <- tolower(gsub("\\s+", " ", trimws(inp1$concept)))
  toy <- map_dfr(1:40, function(i) tibble(paperId = paste0("P", i), title = paste(concept, "and cause", i), year = 2015L, venue = "Journal", citations = 100L - i,
    authors = "A. Author; B. Author", doi = paste0("10.1/", i), abstract = paste("A study of", concept, paste0("word", letters[i %% 26 + 1], letters[i %/% 26 + 1], letters, "x", collapse = " ")),
    pdf = NA_character_, fields = "Psychology", url = NA_character_))
  sc <- file.path(out, "search_cache"); dir.create(sc)
  save <- function(name, d) write.csv(d, file.path(sc, paste0(name, ".csv")), row.names = FALSE)
  for (x in c("core", "measurement", "definition", "item")) save(x, mutate(toy[1:25, ], src = x))
  save("foundational", mutate(toy[1:5, ], cited_by_n = 5:1)); save("recommended", mutate(toy[26:30, ], found_by = "recommended"))
  save("openalex", tibble(toy[31, ], oa_type = "book", language = "en", found_by = "openalex")); save("explanations", mutate(toy, found_by = "explanations")); save("topic", mutate(toy[1:30, ], found_by = "topic"))
  jsonlite::write_json(list(n_lists = 10, by_source = list(openalex = 5, semantic_scholar = 5)), file.path(sc, "foundational_lists.json"), auto_unbox = TRUE)
  # meta.json must match what steps 1-3 bases its searches on: take the lines from steps 1-3 itself.
  env <- new.env(parent = globalenv()); L <- readLines("R/step1_outcome_topic.R")
  env$concept <- gsub("\\s+", " ", trimws(inp1$concept)); env$definition <- gsub("\\s+", " ", trimws(inp1$definition)); env$question <- gsub("\\s+", " ", trimws(inp1$survey_item$question))
  env$gen <- jsonlite::read_json(file.path(out, "generated.json"), simplifyVector = TRUE)$generated; env$OUT <- out
  suppressMessages(source("R/openalex.R")); source("R/tags.R"); env$tg_broad <- NULL; env$tg_narrow <- NULL     # no tags without a network
  block <- function(from, to) eval(parse(text = L[grep(from, L)[1]:(grep(to, L)[1] - 1)]), env)
  block("^max_core <- ", "^TIER <- "); block("^names_all <- ", "^phrase_q "); block("^SEARCH_VERSION <- ", "^cached <- search_cache")
  jsonlite::write_json(list(created = "toy", based_on = env$search_basis), file.path(sc, "meta.json"), auto_unbox = TRUE, pretty = TRUE)
  log <- file.path(tmp, "run.log")
  status <- system2("Rscript", c("run_workflow.R", "1", "2", "3", "--tier", "fast"), stdout = log, stderr = log,
                    env = c(paste0("LIT_OUTPUT=", tmp), "EXPL_LIMIT=15", "LLM_MOCK=1", "OFFLINE=1"))
  check(status == 0, "steps 1-3 runs to the end")
  check(any(grepl("Reusing the searches", readLines(log))), "steps 1-3 uses the saved searches")
  rep <- file.path(tmp, "outcome", "report.md")
  sections <- if (file.exists(rep)) sum(grepl("^## (2[01]|1[0-9]|[1-9])\\. ", readLines(rep))) else 0
  check(sections == 21, sprintf("report has all 21 sections (found %d)", sections))
  check(file.exists(file.path(tmp, "outcome", "topic_papers.csv")) && file.exists(file.path(tmp, "outcome", "concept_focus.json")), "step 1 wrote its reading, step 2 its scope")
  check(file.exists(file.path(tmp, "outcome", "explanation_clusters.csv")), "cluster table written")
  # The run's memory: built at the end of steps 1-3, every finding a claim, every [[link]] a page; rebuilt the same.
  memd <- file.path(tmp, "memory")
  wiki_ok <- function(w) { f <- list.files(w, "\\.md$", recursive = TRUE); pages <- sub("\\.md$", "", basename(f))
    t <- unlist(lapply(file.path(w, f), function(x) { l <- readLines(x, warn = FALSE); sub("^\\[\\[", "", unlist(regmatches(l, gregexpr("\\[\\[[^]|]+", l)))) }))
    if (!all(t %in% pages)) cat("    unresolved links:", head(unique(t[!t %in% pages]), 5), "\n")
    length(f) > 3 && all(t %in% pages) }
  n_fx <- nrow(read.csv(file.path(tmp, "outcome", "explanation_findings.csv")))
  n_cl <- if (file.exists(file.path(memd, "records", "claims.csv"))) nrow(read.csv(file.path(memd, "records", "claims.csv"))) else -1
  check(file.exists(file.path(memd, "wiki", "index.md")) && wiki_ok(file.path(memd, "wiki")) && n_cl == n_fx && n_fx > 0,
        sprintf("the run's memory is built: all %d findings are claims, every wiki link resolves", n_fx))
  # 0.6.1: the memory's three uses each have their pages; gaps and leads are records; every page carries tags as a list.
  wk <- function(f) file.path(memd, "wiki", f)
  gaps <- tryCatch(read.csv(file.path(memd, "records", "gaps.csv")), error = function(e) NULL)
  ideas <- tryCatch(jsonlite::read_json(file.path(memd, "records", "ideas.json")), error = function(e) NULL)
  check(all(file.exists(wk(c("overview.md", "map.md", "evidence.md", "gaps.md", "ideas.md", "tags.md", "contradictions.md", "reading_list.md")))) && !file.exists(wk("questions.md")) &&
        !is.null(gaps) && all(c("type", "concept", "subject", "detail") %in% names(gaps)) && all(gaps$type %in% names(GAP_TYPES)) && !is.null(ideas) &&
        any(grepl("^```mermaid", readLines(wk("map.md")))) && file.exists(file.path(memd, "records", "map.json")),
        "the memory has its pages for the overview, the gaps and the research leads, a map, and gaps as records")
  fm_tags <- vapply(setdiff(list.files(file.path(memd, "wiki"), "\\.md$", recursive = TRUE, full.names = TRUE), wk("log.md")), function(f) { l <- readLines(f, warn = FALSE); any(grepl("^tags: \\[", l[seq_len(min(12, length(l)))])) }, TRUE)
  listed <- readLines(wk("tags.md")); used <- unique(unlist(lapply(list.files(file.path(memd, "wiki"), "\\.md$", recursive = TRUE, full.names = TRUE), function(f) {
    l <- grep("^tags: \\[", readLines(f, warn = FALSE), value = TRUE); if (length(l)) unlist(regmatches(l[1], gregexpr('"[^"]+"', l[1]))) })))
  check(all(fm_tags) && length(used) > 3 && all(vapply(gsub('"', "", used), function(t) any(grepl(t, listed, fixed = TRUE)), TRUE)),
        "every wiki page carries tags as a list, and tags.md lists every tag in use")
  # 0.6.2: proposals are spread over the kinds of lead; a count of one is worded as one.
  pk <- idea_pick(lapply(c("path", "path", "path", "contested", "no_causal", "no_causal"), function(t) list(type = t)), 4)
  check(identical(vapply(pk, function(i) i$type, ""), c("path", "path", "contested", "no_causal")) && identical(.stud(c(1, 3, NA)), c("1 study", "3 studies", "no studies")),
        "proposals go to the first lead of every kind before the second of any; one study is not '1 studies'")
  # 0.6.3: the overview's counts are worded for one as well as many.
  check(identical(.pl(1, "gap"), "1 gap") && identical(.pl(3, "gap"), "3 gaps") && identical(.pl(1, "paper has a page", "papers have a page"), "1 paper has a page") &&
        !any(grepl("\\b1 (papers|findings|flags|gaps|research leads)\\b", readLines(file.path(memd, "wiki", "overview.md"), warn = FALSE))),
        "a count of one is worded as one in the overview ('1 gap', '1 paper has a page')")
  recs <- function() tools::md5sum(sort(list.files(file.path(memd, "records"), full.names = TRUE)))
  before <- recs(); n_log <- length(readLines(file.path(memd, "log.md")))
  system2("Rscript", c("run_workflow.R", "memory"), stdout = FALSE, stderr = FALSE, env = paste0("LIT_OUTPUT=", tmp))
  check(identical(unname(before), unname(recs())) && length(readLines(file.path(memd, "log.md"))) == n_log + 1,
        "rebuilding the memory from the saved results gives the same records and one more log line")
  Sys.setenv(LIT_MEMORY = "0"); check(is.null(memory_build(tmp)) && !nzchar(paste(memory_pointer(), collapse = "")), "LIT_MEMORY=0 builds nothing and adds no line to the reports"); Sys.unsetenv("LIT_MEMORY")
  tmp3 <- tempfile("share_")
  suppressWarnings(system2("Rscript", c("run_workflow.R", "7", "--tier", "fast"), stdout = FALSE, stderr = FALSE,
                           env = c(paste0("LIT_OUTPUT=", tmp3), paste0("LIT_SHARE=", tmp), "LLM_MOCK=1", "OFFLINE=1", "STEP_TRIES=1")))
  check(file.exists(file.path(tmp3, "outcome", "generated.json")) && !dir.exists(file.path(tmp3, "memory")), "LIT_SHARE within a tier copies search names, never the memory")
  if (status != 0) cat(tail(readLines(log), 15), sep = "\n")

  # Tiers are independent runs: another tier is refused in this folder, and may not take its searches or scope.
  other <- function(env) { l <- tempfile("tier_"); st <- suppressWarnings(system2("Rscript", c("run_workflow.R", "1", "--tier", "middle"), stdout = l, stderr = l,
                                                                                    env = c(env, "LLM_MOCK=1", "OFFLINE=1", "STEP_TRIES=1")))
                           st != 0 && any(grepl("Runs in different tiers", readLines(l))) }
  before <- file.info(list.files(tmp, recursive = TRUE, full.names = TRUE))$mtime
  check(other(paste0("LIT_OUTPUT=", tmp)) && identical(before, file.info(list.files(tmp, recursive = TRUE, full.names = TRUE))$mtime),
        "a run in another tier is refused in a folder that holds a fast run, and changes nothing there")
  tmp2 <- tempfile("othertier_")
  check(other(c(paste0("LIT_OUTPUT=", tmp2), paste0("LIT_SHARE=", tmp))) && !length(list.files(tmp2, recursive = TRUE)),
        "LIT_SHARE from another tier's run is refused, and nothing is copied")

  # A changed concept: the old results are moved aside, and none of the old searches is reused
  # (the run then stops, as there is no network).
  inp2 <- jsonlite::read_json("inputs/outcome.json"); inp2$concept <- "social trust"
  f2 <- file.path(tmp, "other.json"); jsonlite::write_json(inp2, f2, auto_unbox = TRUE)
  suppressWarnings(system2("Rscript", c("run_workflow.R", "1"), stdout = log, stderr = log,
                           env = c(paste0("LIT_OUTPUT=", tmp), paste0("LIT_INPUT=", f2), "LLM_MOCK=1", "OFFLINE=1", "STEP_TRIES=1")))
  check(length(list.files(file.path(tmp, "archive"), "report.md", recursive = TRUE)) == 1 &&
        !length(list.files(file.path(tmp, "outcome", "search_cache"), "csv$")), "a new concept archives the old results and reuses none of its searches")
}
sch <- obj_schema(list(main_text = list(type = "string"), papers = list(type = "array", items = obj_schema(list(paperId = list(type = "string"),
  effects = list(type = "array", items = obj_schema(list(as_studied = list(type = "string"), result = list(type = "string")))))))))
fx <- fix_field_names(jsonlite::fromJSON('{"maintext":"a","papers":[{"paperId":"1","effects":[{"As studied":"x","result":"y"}]},{"paperId":"2","effects":[]}]}'), sch)
ok1 <- jsonlite::fromJSON('{"main_text":"a","papers":[{"paperId":"1","effects":[{"as_studied":"x","result":"y"}]},{"paperId":"2","effects":[]}]}')
check(fx$main_text == "a" && fx$papers$effects[[1]]$as_studied == "x" && identical(fix_field_names(ok1, sch), ok1), "misspelled field names are repaired, right answers left alone")
cat("3. Steps 1-3 when no study explains the concept (toy studies)\n")
rec <- tempfile("none_"); st <- system2("Rscript", c("tests/record_outcome.R", ".", rec, "none"), stdout = FALSE, stderr = FALSE)
check(st == 0 && any(grepl("nothing to discuss", readLines(file.path(rec, "none", "report.md")))) &&
        !any(grepl("writing the literature section", readLines(file.path(rec, "none", "requests.txt")))), "steps 1-3 runs to the end and asks for no discussion")
cat(if (fails == 0) "\nAll offline checks passed.\n" else sprintf("\n%d check(s) failed.\n", fails))
quit(status = if (fails == 0) 0 else 1)
