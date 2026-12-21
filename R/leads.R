# R/leads.R -- what the memory is for beyond looking things up: an overview, the gaps, and leads for new research.
#
# Sourced by R/memory.R. Everything here is built by code from the records (and from accepted dreams); the language
# model only writes out a proposal for the leads, whose citations the code checks.
#
#   tags           every wiki page carries Obsidian tags from a fixed vocabulary (TAG_GUIDE; listed in wiki/tags.md)
#   mem_stats()    per explanation and effect: papers, causal studies, years, countries named in the studies' contexts
#   mem_gaps()     records/gaps.csv, wiki/gaps.md: where the evidence is missing, thin, contested or one-sided
#   mem_ideas()    records/ideas.json, wiki/ideas.md: research leads, one per gap worth a study, by rule
#   mem_idea_texts() a proposal of at most 120 words per lead by the model (5 / 12 / 30 by tier), citations checked
#   mem_map()      records/map.json, wiki/map.md: the concepts and their links as a diagram (Mermaid)
#   mem_traditions() memory/traditions.json: the research traditions the readers of step 1 named, grouped (a grouping,
#                  not a finding: until 0.6.0 it was counted as a dream, but its check passed almost always)

# ---- Tags ---------------------------------------------------------------------------------------------------
TAG_GUIDE <- c(
  "`concept/outcome`, `concept/predictor`, `concept/explanation`, `concept/effect`: what a concept page is.",
  "`family/<name>`: the family of explanations or effects a concept belongs to.",
  "`verdict/increases`, `verdict/decreases`, `verdict/mixed`, `verdict/null`, `verdict/too-few`, `verdict/none`: the step's rule-based verdict.",
  "`evidence/causal`: at least one study with a causal design; `evidence/correlational-only`: none.",
  "`gap/link-untested`, `gap/untested-path`, `gap/possible-mediator`, `gap/contested`, `gap/no-causal-test`, `gap/one-country`, `gap/thin`: gaps (see `gaps.md`).",
  "`lead`: a research lead in `ideas.md` rests on this concept. `lead/moderator`: a checked moderator splits its findings. `lead/is-the-predictor`: an explanation that is the predictor, a variant or its opposite.",
  "`trend/recent`: most of its studies are from the last five years of the run's papers.",
  "`paper`: a paper page. `role/explains-outcome`, `role/effect-of-predictor`, `role/direct-test`, `role/adjacent`, `role/field-of-outcome`, `role/field-of-predictor`: what the steps used it for.",
  "`design/<design>`: the design as coded; `approach/<approach>`: step 1's or 4's reading (theoretical, qualitative, ...).",
  "`read/full-text`, `read/abstract`: what the coding rests on. `found/<how>`: how the searches found it (name searches, `meaning`, `tags`, `dream`, ...).",
  "`country/<name>`: countries named in the study's context (by rule, a rough guide). `tradition/<name>`: the research tradition (step 1).",
  "`flag/readings-disagree`, `flag/design-unclear`, `flag/needs-full-text`: rule-based flags on a paper.",
  "`tradition`, `lint`, `meta`: tradition pages, flag pages, and the index, overview, map and other pages about the memory.")
VERDICT_TAG <- c("confident: increases" = "increases", "confident: decreases" = "decreases", "mixed" = "mixed", "mostly null" = "null",
                 "too few studies" = "too-few", "no verdict" = "none")
GAP_TAG <- c(direct = "gap/link-untested", path = "gap/untested-path", mediator = "gap/possible-mediator", contested = "gap/contested",
             no_causal = "gap/no-causal-test", one_country = "gap/one-country", thin = "gap/thin")
FLAG_TAG <- c(ft_disagrees = "flag/readings-disagree", design = "flag/design-unclear", abstract_only = "flag/needs-full-text")
mem_tag <- function(prefix, x) { x <- unique(unlist(x)); x <- x[!is.na(x) & nzchar(x)]; if (!length(x)) return(character())
  s <- unique(mem_slug(x, 40)); s <- s[nzchar(s)]; if (!length(s)) character() else paste0(prefix, "/", s) }

# ---- Countries named in a study's context (a rough guide: by rule, from the coder's free text) ---------------------------
COUNTRY_RX <- c("United States" = "United States|U\\.S\\.|\\bUSA?\\b|\\bAmericans?\\b", "United Kingdom" = "United Kingdom|\\bUK\\b|U\\.K\\.|\\bBritain\\b|\\bBritish\\b|\\bEngland\\b|\\bScotland\\b",
  "Canada" = "\\bCanad(a|ian)", "Germany" = "\\bGerman(y|s)?\\b", "France" = "\\bFrance\\b|\\bFrench\\b", "Spain" = "\\bSpain\\b|\\bSpanish\\b|\\bSpaniards?\\b", "Italy" = "\\bItal(y|ian)",
  "Netherlands" = "\\bNetherlands\\b|\\bDutch\\b", "Belgium" = "\\bBelgi(um|an)", "Sweden" = "\\bSwed(en|ish|es)\\b", "Norway" = "\\bNorw(ay|egian)", "Denmark" = "\\bDenmark\\b|\\bDanish\\b|\\bDanes\\b",
  "Finland" = "\\bFinland\\b|\\bFinnish\\b|\\bFinns\\b", "Switzerland" = "\\bSwitzerland\\b|\\bSwiss\\b", "Austria" = "\\bAustrian?s?\\b", "Poland" = "\\bPoland\\b|\\bPolish\\b|\\bPoles\\b",
  "Hungary" = "\\bHungar(y|ian)", "Czechia" = "\\bCzech", "Portugal" = "\\bPortug(al|uese)", "Greece" = "\\bGreece\\b|\\bGreeks?\\b", "Ireland" = "\\bIreland\\b|\\bIrish\\b",
  "Turkey" = "\\bTurk(ey|ish|s)\\b|T\u00fcrkiye", "Israel" = "\\bIsraeli?s?\\b", "Russia" = "\\bRussian?s?\\b", "Ukraine" = "\\bUkrain(e|ian)", "China" = "\\bChin(a|ese)\\b",
  "Japan" = "\\bJapan(ese)?\\b", "South Korea" = "\\bKorean?s?\\b", "India" = "\\bIndia\\b|\\bIndians\\b", "Indonesia" = "\\bIndonesian?s?\\b", "Taiwan" = "\\bTaiwan(ese)?\\b",
  "Hong Kong" = "Hong Kong", "Australia" = "\\bAustralian?s?\\b", "New Zealand" = "New Zealand", "Brazil" = "\\bBrazil(ian|ians)?\\b", "Mexico" = "\\bMexic(o|an|ans)\\b",
  "Argentina" = "\\bArgentin(a|e|ian)", "Chile" = "\\bChile(an|ans)?\\b", "Colombia" = "\\bColombian?s?\\b", "South Africa" = "South Africa", "Nigeria" = "\\bNigerian?s?\\b",
  "Kenya" = "\\bKenyan?s?\\b", "Egypt" = "\\bEgypt(ian|ians)?\\b", "Pakistan" = "\\bPakistani?s?\\b", "Philippines" = "\\bPhilippines\\b|\\bFilipinos?\\b",
  "Several countries" = "[0-9]+ (countries|nations|democracies)|\\b(several|multiple|many) countries|[Cc]ross-national|[Cc]ross-country|[Mm]ulti-?country|European countries|EU member")
mem_countries <- function(x) {
  if (is.null(x) || is.na(x) || !nzchar(x)) return(character())
  x <- gsub("(Latin|South|Central|North) Americans?", "", x)
  names(COUNTRY_RX)[vapply(COUNTRY_RX, function(rx) grepl(rx, x, perl = TRUE), TRUE)]
}

# ---- Per explanation and effect: papers, years, countries --------------------------------------------------------
mem_stats <- function(m) {
  P <- m$papers; cl <- m$claims; R <- m$readings
  ctx <- R[R$step %in% c("3", "6", "7") & !is.na(R$context), ]
  ctx <- ctx[order(ctx$basis != "full text"), ]; ctx <- ctx[!duplicated(ctx$paperId), ]
  cby <- setNames(lapply(ctx$context, mem_countries), ctx$paperId)                       # paper -> countries
  yr <- setNames(.n(P$year), P$paperId); last <- suppressWarnings(max(yr, na.rm = TRUE))
  one <- function(pid, x) {
    y <- yr[pid]; y <- y[!is.na(y)]; cs <- cby[intersect(pid, names(cby))]; cs <- cs[lengths(cs) > 0]
    tb <- sort(table(unlist(cs)), decreasing = TRUE)
    only <- if (length(tb)) sum(vapply(cs, function(v) identical(v, names(tb)[1]), TRUE)) else 0L       # papers naming only the commonest country
    tibble(papers = length(pid), causal = n_distinct(x$paperId[x$causal]),
           year_first = if (length(y)) min(y) else NA_integer_, year_last = if (length(y)) max(y) else NA_integer_,
           recent = if (length(y)) mean(y >= last - 4) else NA_real_, n_country = length(cs),
           top_country = if (length(tb)) names(tb)[1] else NA_character_, top_only = as.integer(only),
           countries = if (length(tb)) paste(sprintf("%s (%d)", names(tb), as.integer(tb)), collapse = ", ") else NA_character_)
  }
  ids <- m$ctab$id[m$ctab$kind %in% c("explanation", "effect")]
  st <- bind_rows(lapply(ids, function(id) { x <- cl[cl$from_id == id | cl$to_id == id, ]; bind_cols(tibble(id = id), one(unique(x$paperId), x)) }))
  dx <- cl[cl$step == "7" & cl$relevance %in% c("direct", "direct_opposite"), ]
  st <- bind_rows(st, bind_cols(tibble(id = "direct"), one(unique(dx$paperId), dx)))
  attr(st, "countries") <- cby
  st
}

# ---- Dreams and traditions as the memory reads them ---------------------------------------------------------------
mem_dreams <- function(mem) Filter(Negate(is.null), lapply(setNames(nm = c("step1", "step3", "step4", "step6", "step7")),
                                                            function(pt) .mj(file.path(mem, "dreams", paste0(pt, ".json")))))
.stud <- function(n) { n <- suppressWarnings(as.integer(n)); ifelse(is.na(n), "no studies", ifelse(n == 1L, "1 study", paste(n, "studies"))) }
.pl <- function(n, one, many = paste0(one, "s")) { n <- as.integer(n); paste(n, if (isTRUE(n == 1L)) one else many) }       # "1 gap", "3 gaps"
.acc <- function(dreams, pt, type) Filter(function(p) identical(p$type, type) && identical(p$fate, "accepted"), dreams[[pt]]$proposals %||% list())

# One answer per distinct request, saved; a failed request gives NULL and is asked again next run.
mem_ask <- function(dir, version, prompt, schema, system, effort = "low") {
  dir.create(dir, recursive = TRUE, showWarnings = FALSE)
  f <- file.path(dir, paste0(.md5(c(version, system, prompt, as.character(toJSON(schema, auto_unbox = TRUE)))), ".json"))
  if (file.exists(f)) return(tryCatch(read_json(f, simplifyVector = FALSE), error = function(e) NULL))
  res <- tryCatch(llm_json(prompt, schema, system, effort = effort), error = function(e) NULL)
  if (is.null(res)) return(NULL)
  res <- tryCatch(fromJSON(as.character(toJSON(res, auto_unbox = TRUE, null = "null")), simplifyVector = FALSE), error = function(e) NULL)
  if (!is.null(res)) write_json(res, f, auto_unbox = TRUE, null = "null")
  res
}
.one <- function(x) if (is.null(x) || !length(x)) NA_character_ else trimws(as.character(unlist(x)[1]))

# The research traditions the readers of step 1 named, grouped by the model. A label stays in a group only when a second
# request, which does not see the grouping's members, sorts it into the same group. This is a grouping for the overview
# (which bodies of work the field has, and what each has looked at), not a proposal that could turn out wrong.
mem_traditions <- function(root, read, max_labels = 300) {
  if (!memory_on() || is.null(read) || !nrow(read) || !"tradition" %in% names(read) || !exists("llm_json")) return(invisible(NULL))
  r <- read[!is.na(read$tradition) & nchar(trimws(read$tradition)) > 2, ]
  r$tradition <- trimws(tolower(r$tradition))
  freq <- sort(table(r$tradition), decreasing = TRUE)
  if (length(freq) < 4) return(invisible(NULL))
  parts <- file.path(root, "memory", "grouping_parts"); sys <- "You are a careful methodologist reviewing the notes of a literature review. Use only what is listed."
  labs <- head(names(freq), max_labels); codes <- paste0("L", seq_along(labs))
  g_schema <- obj_schema(list(traditions = list(type = "array", items = obj_schema(list(name = list(type = "string"), description = list(type = "string"),
                                                                                      members = str_array("Codes of the labels in this tradition"))))))
  g <- mem_ask(parts, MEMORY_VERSION, paste0("Readers of a literature named the research tradition of each paper. Group these labels into at most 15 research traditions: ",
    "labels that name the same tradition, school or body of work go together. Leave out labels that fit no group.\n\nLabels (code: label, number of papers):\n",
    paste(sprintf("%s: %s (%d)", codes, labs, as.integer(freq[labs])), collapse = "\n")), g_schema, sys)
  groups <- Filter(function(x) !is.na(.one(x$name)), g$traditions %||% list())
  if (is.null(g)) message("  (the traditions could not be grouped: the request got no usable answer; a rerun asks again)")
  if (length(groups) < 2) return(invisible(NULL))
  gnames <- vapply(groups, function(x) .one(x$name), ""); gcodes <- paste0("G", seq_along(groups))
  first <- setNames(rep(NA_character_, length(labs)), codes)
  for (i in seq_along(groups)) for (mb in unlist(groups[[i]]$members)) { mb <- trimws(mb); if (mb %in% codes) first[[mb]] <- gcodes[i] }
  s_schema <- obj_schema(list(sorted = list(type = "array", items = obj_schema(list(code = list(type = "string"), tradition = list(type = "string"))))))
  book <- paste(sprintf("%s = %s: %s", gcodes, gnames, vapply(groups, function(x) coalesce(.one(x$description), ""), "")), collapse = "\n")
  batches <- split(seq_along(labs), ceiling(seq_along(labs) / 100))
  second <- setNames(rep(NA_character_, length(labs)), codes)
  ask <- function(b) mem_ask(parts, MEMORY_VERSION, paste0("Sort each label into one of these research traditions, or 'none'.\n\nTraditions:\n", book,
      "\n\nLabels:\n", paste(sprintf("%s: %s", codes[rev(b)], labs[rev(b)]), collapse = "\n"), "\n\nGive each label's code and the tradition's code (G1, G2, ...) or none."), s_schema, sys)
  for (res in if (exists("llm_map")) llm_map(batches, ask) else lapply(batches, ask))
    for (x in res$sorted %||% list()) { k <- .one(x$code); v <- .one(x$tradition); if (!is.na(k) && k %in% codes) second[[k]] <- v }
  agreed <- ifelse(!is.na(first) & !is.na(second) & first == second, first, NA_character_)
  out <- lapply(seq_along(groups), function(i) {
    lab <- labs[which(agreed == gcodes[i])]; papers <- r[r$tradition %in% lab, ]
    if (nrow(papers) < 3) return(NULL)
    list(name = gnames[i], description = .one(groups[[i]]$description), labels = lab, papers = papers$paperId, n_papers = nrow(papers),
         approaches = as.list(table(papers$approach)), levels = as.list(table(papers$level))) })
  out <- Filter(Negate(is.null), out)
  write_json(list(note = "The research traditions the readers of step 1 named, grouped by a language model. A label is in a group only when a second request sorted it there too. A grouping for the overview, not a finding.",
                  created = format(Sys.time(), "%Y-%m-%d %H:%M"), n_labels = length(freq), n_sorted = length(labs),
                  n_same_twice = sum(!is.na(agreed)), n_grouped = sum(!is.na(first)), traditions = out),
             file.path(root, "memory", "traditions.json"), auto_unbox = TRUE, pretty = TRUE, null = "null")
  invisible(out)
}
# Read back; runs of 0.6.0 saved the grouping as a dream after step 1.
mem_trad_read <- function(mem, dreams = list()) {
  x <- .mj(file.path(mem, "traditions.json"))
  if (!is.null(x)) return(x)
  old <- .acc(dreams, "step1", "traditions"); if (!length(old)) return(NULL)
  list(traditions = lapply(old, function(t) list(name = t$name, description = t$description, labels = t$check$labels_agreed, papers = t$papers,
                                                 n_papers = t$n_papers, approaches = t$approaches, levels = t$levels)))
}
mem_traditions_lines <- function(root) {
  x <- .mj(file.path(root, "memory", "traditions.json")); tr <- x$traditions %||% list(); if (!length(tr) || !memory_on()) return(character())
  tr <- tr[order(-vapply(tr, function(a) as.integer(a$n_papers %||% 0L), 0L))]
  n <- function(a, k, w) as.integer(a[[k]][[w]] %||% 0L)
  c(sprintf("**Research traditions** _(the readers' labels grouped by a language model; of %s labels grouped, %s were sorted the same way by a second request and kept; a grouping for orientation, `memory/traditions.json`)_:",
            .s(x$n_grouped), .s(x$n_same_twice)), "",
    "| Tradition | Papers | Theoretical | Qualitative | Quantitative | Individual level |", "|---|---|---|---|---|---|",
    vapply(tr, function(a) sprintf("| %s | %d | %d | %d | %d | %d |", a$name, as.integer(a$n_papers), n(a, "approaches", "theoretical"), n(a, "approaches", "qualitative"),
                                   n(a, "approaches", "quantitative"), n(a, "levels", "individual")), ""), "")
}

# ---- Gaps: where the evidence is missing, thin, contested or one-sided -----------------------------------------------------
GAP_TYPES <- c(direct = "The link itself", path = "Indirect path, not tested in one study", mediator = "Possible mediator, not yet studied",
               contested = "Opposite findings", no_causal = "No causal test", one_country = "Studied in one country",
               thin = "Thin evidence", ungrouped = "Findings without a place", stated = "Stated by the authors")
GAP_NOTE <- c(direct = "What the studies compared with the researcher's question do not yet show about the link between predictor and outcome.",
  path = "An effect of the predictor (step 6) that is the same variable as an explanation of the outcome (step 3), matched twice and blind by a language model. No study read here tested both halves together.",
  mediator = "An explanation of the outcome that no study coded for the predictor measured, and that the predictor would change according to a language model asked twice, blind (a hypothesis, not a finding).",
  contested = "At least two studies each way, the smaller side at least a fifth. A checked moderator is given where a dream found one.",
  no_causal = "Three or more studies with a result that can be counted, none with a causal design.",
  one_country = "Four or more studies name a country, and nine in ten of them name only the same one (countries are read by rule from the coder's notes: a rough guide).",
  thin = "One or two studies.", ungrouped = "Findings that fit no explanation or group of effects.",
  stated = "Future directions the authors of the studies state, grouped by theme by a language model.")
mem_gaps <- function(m, lint, st, dreams, d) {
  out <- list()
  # other: a second concept of the gap; for the link itself, whether a new study ("research") or reading the full texts ("reading") would fill it
  add <- function(type, concept, subject, detail, papers = "", n = NA, other = NA) out[[length(out) + 1]] <<-
    tibble(type = type, concept = as.character(concept), other = as.character(other), subject = as.character(subject), detail = as.character(detail),
           papers = as.character(papers), n = as.integer(n))
  C <- m$ctab; cl <- m$claims
  nm <- function(id) coalesce(C$name[match(id, C$id)], sub("^[a-z]+:", "", id))
  arrow <- function(id) if (startsWith(id, "effect:")) paste0(m$predictor, " → ", nm(id)) else paste0(nm(id), " → ", m$outcome)
  pp <- function(id) paste(unique(cl$paperId[cl$from_id == id | cl$to_id == id]), collapse = ";")
  s <- function(id) st[match(id, st$id), ]
  if (isTRUE(d$has7)) {
    x <- cl[cl$step == "7" & cl$relevance %in% c("direct", "direct_opposite"), ]; z <- s("direct")
    n <- n_distinct(x$paperId); nab <- n_distinct(x$paperId[x$read_from %in% "abstract"])
    # What a new study could add (research), and what only reading would settle (kept apart: only the first makes a lead).
    miss <- if (!n) "no study among those compared tests the link directly" else c(
      if (n <= 2) sprintf("only %d direct test%s", n, if (n == 1) "" else "s"),
      if (z$causal == 0) "none of the direct tests has a causal design" else if (z$causal == 1 && n > 2) "only one direct test has a causal design",
      if (isTRUE(z$n_country >= 3 && z$top_only >= 0.9 * z$n_country)) sprintf("%d of the %d direct tests that name a country are from %s only", z$top_only, z$n_country, z$top_country))
    what <- paste0(m$predictor, " → ", m$outcome); ids <- paste(unique(x$paperId), collapse = ";")
    if (length(miss)) add("direct", "predictor", what, paste0(paste(miss, collapse = "; "), sprintf(" (%d direct tests, %d causal)", n, z$causal)), ids, n, "research")
    if (n && nab > n / 2) add("direct", "predictor", what, sprintf("%d of the %d direct tests were read only as abstracts: their full texts would settle the codings (see the reading list)", nab, n), ids, n, "reading")
  }
  for (p in dreams$step7$proposals %||% list()) if (identical(p$type, "indirect_path") && !is.null(p$mediator)) {
    ok <- identical(p$fate, "accepted")
    add("path", paste0("effect:", p$mediator), paste0(m$predictor, " → ", p$mediator, " → ", m$outcome),
        sprintf("%s → %s: %s (%s); %s → %s: %s (%s). %s", m$predictor, p$mediator, .s(p$predictor_to_mediator$direction), .stud(p$predictor_to_mediator$studies),
                p$explanation, m$outcome, .s(p$mediator_to_outcome$direction), .stud(p$mediator_to_outcome$studies),
                if (ok) paste0("Implied: ", .s(p$implied), ".") else "One half has no clear direction yet."),
        paste(unique(c(cl$paperId[cl$to_id == paste0("effect:", p$mediator)], cl$paperId[cl$from_id == paste0("explanation:", p$explanation)])), collapse = ";"),
        .n(p$predictor_to_mediator$studies) + .n(p$mediator_to_outcome$studies), paste0("explanation:", p$explanation))
  }
  for (p in .acc(dreams, "step7", "untested_mediator")) { id <- paste0("explanation:", p$concept)
    add("mediator", id, paste0(m$predictor, " → ", p$concept, " → ", m$outcome),
        sprintf("%s → %s: %s (%s; %s). More of the predictor would plausibly %s it: implied %s. No study coded for the predictor measured it.",
                p$concept, m$outcome, .s(p$to_outcome$direction), .stud(p$to_outcome$studies), .s(p$to_outcome$verdict), sub("s$", "", .s(p$relation)), .s(p$implied)),
        pp(id), .n(p$to_outcome$studies)) }
  mods <- c(.acc(dreams, "step3", "moderator"), .acc(dreams, "step6", "moderator"), .acc(dreams, "step7", "moderator"))
  mod_of <- function(id) { h <- Filter(function(x) identical(x$concept_id, id) || (id == "predictor" && identical(x$concept_id, "link:direct tests")), mods); if (length(h)) .s(h[[1]]$line) else NA_character_ }
  for (i in which(lint$rule == "opposite")) { id <- lint$concept[i]; md <- mod_of(id)
    add("contested", id, lint$subject[i], paste0(lint$detail[i], if (!is.na(md)) paste0(". Checked moderator: ", md) else ""), lint$papers[i], s(id)$papers) }
  # Counted as the steps count: studies with a result (the verdict, the map and the evidence table use the same number).
  counted <- function(id) { l <- m$links[(m$links$from_id == id | m$links$to_id == id) & m$links$step %in% c("3", "6"), ]; if (nrow(l)) l$studies[1] else NA_integer_ }
  for (i in which(st$id != "direct" & st$causal == 0)) { k <- coalesce(counted(st$id[i]), st$papers[i]); if (is.na(k) || k < 3) next
    more <- st$papers[i] - k
    add("no_causal", st$id[i], arrow(st$id[i]), sprintf("%d studies%s, none with a causal design (verdict: %s)", k,
      if (more > 0) sprintf(" with a result that can be counted (%d more name it without one)", more) else "", .cell(C$verdict[match(st$id[i], C$id)])), pp(st$id[i]), k) }
  for (i in which(st$id != "direct" & st$n_country >= 4 & st$top_only >= 0.9 * st$n_country)) add("one_country", st$id[i], arrow(st$id[i]),
    sprintf("%d of the %d studies that name a country are from %s only", st$top_only[i], st$n_country[i], st$top_country[i]), pp(st$id[i]), st$papers[i])
  for (i in which(lint$rule == "thin")) add("thin", lint$concept[i], lint$subject[i], lint$detail[i], lint$papers[i], s(lint$concept[i])$papers)
  for (i in which(lint$rule == "ungrouped")) add("ungrouped", NA, lint$subject[i], lint$detail[i], lint$papers[i])
  for (t in c(d$themes3 %||% list(), d$themes6 %||% list())) add("stated", NA, .s(t$theme), .s(t$summary))
  if (!length(out)) return(tibble(type = character(), concept = character(), other = character(), subject = character(), detail = character(), papers = character(), n = integer()))
  bind_rows(out)
}

# ---- Research leads: one per gap worth a study, by rule ---------------------------------------------------------------------
IDEA_CAP <- c(fast = 5, middle = 12, slow = 30)       # leads the model writes a proposal for
IDEA_PER_TYPE <- 6
IDEA_DESIGN <- c(
  direct = "Manipulate the predictor (or measure it before the outcome) and measure the outcome with the survey item, in one study.",
  path = "Measure all three in one study, the predictor manipulated if possible and the mediator measured before the outcome, and test the mediation.",
  mediator = "First test whether the predictor changes this variable at all; if it does, measure the outcome in the same study and test the mediation.",
  moderator = "Vary the moderator within one study, or sample both of its sides, with the same measures on both.",
  contested = "Code what differs between the two sets of studies (measure, population, design), or repeat both under one protocol.",
  no_causal = "Test it with an experiment where the variable can be manipulated, otherwise with panel data or a natural experiment.",
  one_country = "Repeat the strongest design in another country or population.",
  thin = "Replicate it with a larger sample and a preregistered analysis.")
mem_ideas <- function(gaps, m, st, d) {
  if (!nrow(gaps)) return(list())
  C <- m$ctab; cl <- m$claims
  nm <- function(id) coalesce(C$name[match(id, C$id)], sub("^[a-z]+:", "", id))
  ev <- function(ids, n = 12) { x <- cl[(cl$from_id %in% ids & cl$to_id == "outcome") | (cl$to_id %in% ids & cl$from_id == "predictor"), ]
    if ("predictor" %in% ids) x <- cl[cl$step == "7" & cl$relevance %in% c("direct", "direct_opposite"), ]
    x <- head(x[order(!x$causal), ], n)
    list(keys = unique(x$key[!is.na(x$key)]),
         lines = sprintf("[%s] %s%s: %s (%s; counted as: %s)", x$key, .cell(x$as_studied), ifelse(is.na(x$outcome_as_studied), "", paste0(" -> ", x$outcome_as_studied)),
                         .cell(x$finding), .cell(x$evidence), x$counted)) }
  # An effect whose every finding is on a neighbouring form of the predictor says so: the lead is then not about the predictor as defined.
  on_variant <- function(id) { x <- cl[cl$to_id == id & cl$from_id == "predictor" & cl$step == "6", ]
    if (nrow(x) && all(x$tested %in% "variant")) "; every finding is on a variant of the predictor, none on the predictor as defined" else "" }
  known <- function(id) { l <- m$links[(m$links$from_id == id | m$links$to_id == id) & m$links$step %in% c("3", "6"), ]; if (!nrow(l)) return("no findings")
    paste0(sprintf("%d %s (%d find%s an increase, %d a decrease, %d null, %d mixed; %d causal); verdict: %s", l$studies[1], if (l$studies[1] == 1) "study" else "studies", l$inc[1],
            if (l$studies[1] == 1) "s" else "", l$dec[1], l$nul[1], l$mix[1], l$causal_studies[1], .cell(l$verdict[1])), on_variant(id)) }
  want <- d$r1$inputs$desired_direction %||% d$r1$desired_direction
  mk <- function(g, type, title, known, missing, ids) { e <- ev(ids)
    list(type = type, gap = g$type, title = title, known = known, missing = missing, design = IDEA_DESIGN[[type]], concepts = ids[ids %in% C$id], keys = e$keys, lines = e$lines) }
  out <- list()
  take <- function(type, n = IDEA_PER_TYPE) { g <- gaps[gaps$type == type, ]; g <- g[order(-coalesce(g$n, 0L)), ]; head(g, n) }
  g <- gaps[gaps$type == "direct" & gaps$other %in% "research", ]
  if (nrow(g)) { z <- st[match("direct", st$id), ]; miss <- sub(" \\([0-9]+ direct tests, [0-9]+ causal\\)$", "", g$detail[1])
    out <- c(out, list(mk(g[1, ], "direct", paste0("Test the link directly: ", g$subject[1]), sprintf("%d direct tests among the studies compared, %d with a causal design", z$papers, z$causal),
                          paste0(toupper(substr(miss, 1, 1)), substr(miss, 2, nchar(miss)), "."), "predictor"))) }
  g <- gaps[gaps$type == "path", ]; g <- head(g[order(!grepl("Implied:", g$detail), -coalesce(g$n, 0L)), ], IDEA_PER_TYPE)       # both halves with a direction first
  for (i in seq_len(nrow(g))) out <- c(out, list(mk(g[i, ], "path", paste0("Test the path in one study: ", g$subject[i]), g$detail[i],
    "No study read here tested both halves together.", c(g$concept[i], g$other[i]))))
  g <- take("mediator"); for (i in seq_len(nrow(g))) out <- c(out, list(mk(g[i, ], "mediator", sprintf("Does %s change %s?", m$predictor, nm(g$concept[i])), g$detail[i],
    "Whether the predictor changes it: no study coded for the predictor measured it.", g$concept[i])))
  g <- take("contested"); g <- g[order(!grepl("Checked moderator", g$detail)), ]
  for (i in seq_len(nrow(g))) { md <- grepl("Checked moderator", g$detail[i])
    out <- c(out, list(mk(g[i, ], if (md) "moderator" else "contested", if (md) paste0("Test the moderator: ", g$subject[i]) else paste0("Why do studies disagree? ", g$subject[i]),
      g$detail[i], if (md) "The moderator was found by comparing studies, not tested within one." else "What separates the studies that find an increase from those that find a decrease.", g$concept[i]))) }
  g <- take("no_causal"); for (i in seq_len(nrow(g))) out <- c(out, list(mk(g[i, ], "no_causal", paste0("A causal test: ", g$subject[i]), known(g$concept[i]), "Whether the relation is causal.", g$concept[i])))
  g <- take("one_country"); for (i in seq_len(nrow(g))) out <- c(out, list(mk(g[i, ], "one_country", paste0("Elsewhere: ", g$subject[i]), paste0(known(g$concept[i]), ". ", g$detail[i], "."),
    "Whether it holds in other countries.", g$concept[i])))
  # Thin evidence is a lead only where a causal study found a direction.
  g <- gaps[gaps$type == "thin" & !is.na(gaps$concept), ]
  g <- g[vapply(g$concept, function(id) any(cl$causal & cl$counted %in% c("increases", "decreases") & (cl$from_id == id | cl$to_id == id)), TRUE), ]
  g <- head(g, IDEA_PER_TYPE)
  for (i in seq_len(nrow(g))) out <- c(out, list(mk(g[i, ], "thin", paste0("Replicate: ", g$subject[i]), paste0(known(g$concept[i]), "; a causal study found a direction."),
    "Whether the finding holds up: it rests on one or two studies.", g$concept[i])))
  for (i in seq_along(out)) { out[[i]]$id <- paste0("L", i)
    out[[i]]$basis <- .md5(c(MEMORY_VERSION, out[[i]]$title, out[[i]]$known, out[[i]]$missing, out[[i]]$lines))
    if (!is.null(want) && out[[i]]$type %in% c("path", "mediator")) out[[i]]$wanted <- paste0("The researcher wants the outcome to ", want, ".") }
  out
}
# The leads that get a proposal: the first of every kind, then the second of every kind, and so on (the first N would all be of one kind).
idea_pick <- function(ideas, n) { if (length(ideas) <= n) return(ideas)
  ty <- vapply(ideas, function(i) as.character(i$type %||% ""), ""); rk <- ave(seq_along(ty), ty, FUN = seq_along)
  ideas[sort(order(rk, seq_along(ty))[seq_len(n)])] }
# A proposal per lead by the model, cached by what it rests on; every cited key must be among the lead's findings.
mem_idea_texts <- function(ideas, m, mem, tier, make = TRUE) {
  f <- file.path(mem, "idea_texts.json"); old <- .mj(f) %||% list()
  have <- function(it) identical(old[[it$basis]]$basis, it$basis)
  todo <- head(Filter(Negate(have), idea_pick(ideas, IDEA_CAP[[if (tier %in% names(IDEA_CAP)) tier else "fast"]])), 40)
  new <- list()
  if (make && length(todo) && exists("llm_map") && exists("llm_json")) {
    ask <- function(it) {
      ok <- function(txt) { k <- keys_cited(txt); all(k %in% it$keys) && (length(k) > 0 || !length(it$keys)) && length(strsplit(txt, "\\s+")[[1]]) <= 190 }
      prompt <- paste0("A literature review found a gap. Write a short proposal for ONE study that would fill it.\n\n",
        "Outcome of the review: ", m$outcome, ".", if (!identical(m$predictor, "predictor")) paste0(" Predictor the researcher is interested in: ", m$predictor, "."), "\n",
        "Gap: ", it$title, "\nKnown: ", it$known, "\nMissing: ", it$missing, if (!is.null(it$wanted)) paste0("\n", it$wanted),
        if (length(it$lines)) paste0("\n\nFindings behind it (key in brackets; 'counted as' is the direction for MORE of the explaining variable or of the predictor):\n", paste(it$lines, collapse = "\n")),
        "\n\nIn at most 120 words give: the question, the hypothesis with its direction, a design that could answer it (sample, what is manipulated or measured, the comparison), ",
        "and what would be new. ", if (length(it$keys)) paste0("Cite the findings you build on only by the keys given, e.g. [", it$keys[1], "]. ") else "Cite no study. ",
        "Use only what is listed here. The gap is among the studies this review read: do not claim that no such study exists anywhere.")
      sch <- list(type = "object", properties = list(proposal = list(type = "string")), required = list("proposal"), additionalProperties = FALSE)
      answered <- FALSE
      for (try in 1:2) {
        res <- tryCatch(llm_json(prompt, sch, system = "You are a careful social scientist planning research from the notes of a literature review.", effort = "low"), error = function(e) NULL)
        txt <- trimws(.s(res$proposal)); answered <- answered || !is.null(res)
        if (!is.na(txt) && nchar(txt) > 40 && ok(txt)) return(list(basis = it$basis, text = txt, by = attr(res, "model") %||% "a language model"))
        prompt <- paste0(prompt, "\n\nYour last answer cited keys not in the list, cited none, or was too long.", if (length(it$keys)) paste0(" Cite only: ", paste(it$keys, collapse = ", "), "."))
      }
      # An answer that failed the check twice is not asked for again (the lead keeps its rule-written text); no answer at all is.
      if (answered) list(basis = it$basis, text = NULL, by = "none (the model's proposal did not pass the citation check)") else NULL
    }
    res <- llm_map(todo, ask)
    new <- Filter(function(x) is.list(x) && !is.null(x$basis), unname(res)); names(new) <- vapply(new, `[[`, "", "basis")
  }
  keep <- old[intersect(names(old), vapply(ideas, `[[`, "", "basis"))]
  all <- c(keep, new[setdiff(names(new), names(keep))])
  if (length(all) || file.exists(f)) write_json(all, f, auto_unbox = TRUE, pretty = TRUE)
  lapply(ideas, function(it) { t <- all[[it$basis]]; if (!is.null(t$text)) { it$proposal <- t$text; it$proposal_by <- t$by }; it })
}
IDEA_TYPES <- c(direct = "The link itself", path = "Indirect path", mediator = "Possible mediator", moderator = "Moderator to test", contested = "Opposite findings",
                no_causal = "No causal test", one_country = "One country", thin = "Promising, thin")
# Report lines: the leads as a table (steps 3, 6 and 7).
memory_leads_lines <- function(m, n = 10, title = "## Gaps and research leads (from the run's memory)") {
  if (is.null(m) || !length(m$ideas)) return(character())
  it <- head(m$ideas, n)
  c("", title, "",
    paste0("_Built by rules from the run's memory: where the studies read here leave something untested, contested or resting on one kind of evidence. ",
           "A lead is a starting point for a study, not a finding, and \"not studied\" means not among the studies this run read. ",
           sprintf("All %d leads with their evidence: `memory/wiki/ideas.md`; all %d gaps: `memory/wiki/gaps.md`._", length(m$ideas), nrow(m$gaps))), "",
    "| Lead | Kind | Known | Missing |", "|---|---|---|---|",
    vapply(it, function(x) sprintf("| %s. %s | %s | %s | %s |", x$id, .cell(x$title), IDEA_TYPES[[x$type]], .cell(x$known), .cell(x$missing)), ""), "")
}

# ---- The map: concepts and links as a diagram ------------------------------------------------------------------------------
mem_map <- function(m, st, dreams, top_expl = 14, top_eff = 8) {
  C <- m$ctab; L <- m$links
  arrow <- function(v, inc, dec) { v <- coalesce(v, ""); if (grepl("increases", v)) "↑" else if (grepl("decreases", v)) "↓" else if (grepl("null", v)) "0" else
    if (isTRUE(inc >= 2 * max(dec, 1))) "mostly ↑" else if (isTRUE(dec >= 2 * max(inc, 1))) "mostly ↓" else "±" }
  nodes <- lapply(seq_len(nrow(C)), function(i) list(id = C$id[i], kind = C$kind[i], name = C$name[i], family = C$family[i], studies = C$studies[i], page = C$page[i]))
  edges <- lapply(seq_len(nrow(L)), function(i) list(from = L$from_id[i], to = L$to_id[i], relation = L$relation[i], studies = L$studies[i], increases = L$inc[i], decreases = L$dec[i],
                                                     null = L$nul[i], mixed = L$mix[i], causal_studies = L$causal_studies[i], verdict = L$verdict[i], sign = arrow(L$verdict[i], L$inc[i], L$dec[i])))
  for (p in .acc(dreams, "step6", "same_variable")) edges <- c(edges, list(list(from = paste0("effect:", p$concept), to = paste0("explanation:", p$explanation),
                                                                                relation = paste("same variable,", .s(p$relation)), by = "dream")))
  for (p in .acc(dreams, "step4", "same_as_predictor")) edges <- c(edges, list(list(from = paste0("explanation:", p$concept), to = "predictor", relation = paste("is the predictor:", .s(p$relation)), by = "dream")))
  for (p in .acc(dreams, "step7", "untested_mediator")) edges <- c(edges, list(list(from = "predictor", to = paste0("explanation:", p$concept), relation = paste("would plausibly", sub("s$", "", .s(p$relation)), "(hypothesis)"), by = "dream")))
  # The diagram shows the most studied explanations and effects, and every concept a dream linked.
  linked <- unique(unlist(lapply(Filter(function(e) identical(e$by, "dream"), edges), function(e) c(e$from, e$to))))
  top <- function(kind, n) { x <- C[C$kind == kind, ]; head(x$id[order(-coalesce(x$studies, 0L))], n) }
  show <- unique(c("outcome", if ("predictor" %in% C$id) "predictor", top("explanation", top_expl), top("effect", top_eff), intersect(linked, C$id)))
  nid <- setNames(paste0("n", seq_along(show)), show)
  q <- function(x) gsub('"', "'", gsub("[\r\n]+", " ", x))
  lab <- function(id) { r <- C[C$id == id, ]; sprintf('%s["%s%s"]', nid[[id]], q(r$name), if (!is.na(r$studies)) paste0("<br/>", .stud(r$studies)) else "") }
  el <- unlist(lapply(edges, function(e) { if (!all(c(e$from, e$to) %in% show)) return(NULL)
    if (identical(e$by, "dream")) sprintf('  %s -.->|"%s"| %s', nid[[e$from]], q(e$relation), nid[[e$to]]) else
      sprintf('  %s %s|"%s %d (%d causal)"| %s', nid[[e$from]], if (e$relation == "direct test") "==>" else "-->", e$sign, as.integer(e$studies), as.integer(coalesce(e$causal_studies, 0L)), nid[[e$to]]) }))
  cls <- c(sprintf("  class %s outcome", nid[["outcome"]]), if ("predictor" %in% show) sprintf("  class %s predictor", nid[["predictor"]]),
           if (any(startsWith(show, "effect:"))) sprintf("  class %s effect", paste(nid[startsWith(show, "effect:")], collapse = ",")))
  list(json = list(note = "The concepts of this run and the links between them; 'by: dream' marks a link a language model proposed and a check accepted.", nodes = nodes, edges = edges),
       mermaid = c("```mermaid", "flowchart LR", paste0("  ", vapply(show, lab, "")), el,
                   "  classDef outcome fill:#fde68a,stroke:#92400e", "  classDef predictor fill:#bfdbfe,stroke:#1e40af", "  classDef effect fill:#e9d5ff,stroke:#6b21a8", cls, "```"),
       shown = show)
}
