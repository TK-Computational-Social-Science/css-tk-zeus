# R/dream.R -- dreams: passes of the language model over the run's memory that PROPOSE, and checks by code that decide.
#
# A dream adds no source and changes no coding. It looks at what the steps of THIS run have found and proposes:
# groupings, matches between concepts, what might separate opposite findings. A proposal counts only when a check
# the code can run accepts it; rejected proposals stay in the files with the numbers that rejected them.
#
#   after step 1  traditions: the model groups the research traditions the readings name; a second, blind sorting
#                 must agree (blind agreement). Shown under the map and as pages in the wiki.
#   after step 3  moderators: for an explanation with opposite findings the model proposes one yes/no question about
#                 the studies (not their results); a second request answers it per study without seeing the results;
#                 accepted when the two sides point different ways (blind split). Given to step 3's discussion.
#   step 4        which of step 3's explanations are the predictor, a variant or its opposite (blind agreement). Their
#                 wordings are offered as search phrases when the model's own find too few papers (the usual check
#                 decides), and step 7 ranks those studies of step 3 first.
#   step 6        a reading list: papers of step 4's pool closest to how the coded studies word the predictor are coded
#                 too, with the same instructions (the coder's own role decides); moderators of mixed effects; which
#                 effects are the same variable as an explanation of step 3 (blind agreement).
#   step 7        indirect paths (the predictor affects M in step 6, M explains the outcome in step 3) and moderators
#                 of opposite direct tests. Given to step 7's discussion and report.
# Steps 2 and 5 have one record each and get no dream.
#
# Files: memory/dreams/<point>.json (every proposal, its check and its fate), memory/dreams/summary.json (yield per
# type), memory/dream_parts/ (one answer per distinct request, so a rerun asks nothing again).
# LIT_DREAM=0 turns dreams off; LIT_DREAM=note makes and checks them but nothing acts on them. One run, one memory:
# runs in other tiers never see these files.
#
# Usage: R/llm.R and R/memory.R sourced; dplyr, purrr, jsonlite, tibble loaded.

DREAM_VERSION <- 1
DREAM_SYS <- "You are a careful methodologist reviewing the notes of a literature review. Use only what is listed."
DREAM_CAP <- c(fast = 3, middle = 10, slow = Inf)       # moderators tried per step
TOPUP_N   <- c(fast = 30, middle = 80, slow = 150)      # studies added to step 6 by its reading list
dream_mode <- function() { m <- tolower(Sys.getenv("LIT_DREAM", "1")); if (m %in% c("0", "off", "no", "false")) "off" else if (m == "note") "note" else "on" }
dream_on   <- function() memory_on() && dream_mode() != "off"
dream_acts <- function() memory_on() && dream_mode() == "on"
.tier_of <- function(tier, x) x[[if (tier %in% names(x)) tier else "fast"]]

# One answer per distinct request, saved; a failed request gives NULL and is asked again next run.
dream_ask <- function(root, prompt, schema, system = DREAM_SYS, effort = "low") {
  parts <- file.path(root, "memory", "dream_parts"); dir.create(parts, recursive = TRUE, showWarnings = FALSE)
  f <- file.path(parts, paste0(.md5(c(DREAM_VERSION, system, prompt, as.character(toJSON(schema, auto_unbox = TRUE)))), ".json"))
  if (file.exists(f)) return(tryCatch(read_json(f, simplifyVector = FALSE), error = function(e) NULL))
  res <- tryCatch(llm_json(prompt, schema, system, effort = effort), error = function(e) NULL)
  if (is.null(res)) return(NULL)
  res <- tryCatch(fromJSON(as.character(toJSON(res, auto_unbox = TRUE, null = "null")), simplifyVector = FALSE), error = function(e) NULL)
  if (!is.null(res)) write_json(res, f, auto_unbox = TRUE, null = "null")
  res
}
.enum <- function(...) list(type = "string", enum = list(...))      # (R/coding.R's enum(), which step 7 does not load)
.ch <- function(x) if (is.null(x) || !length(x)) NA_character_ else trimws(as.character(unlist(x)[1]))
.dmap <- function(items, f) if (!length(items)) list() else if (exists("llm_map")) llm_map(items, f) else lapply(items, f)

dream_save <- function(root, point, proposals, extra = list()) {
  dir <- file.path(root, "memory", "dreams"); dir.create(dir, recursive = TRUE, showWarnings = FALSE)
  write_json(c(list(note = "Proposals a language model made from this run's memory, the check each went through and its fate (accepted / rejected / untested). Only accepted proposals are used, and only when LIT_DREAM is not 'note'.",
                    point = point, version = DREAM_VERSION, mode = dream_mode(), created = format(Sys.time(), "%Y-%m-%d %H:%M"),
                    proposals = unname(proposals)), extra),
             file.path(dir, paste0(point, ".json")), auto_unbox = TRUE, pretty = TRUE, null = "null", na = "null")
  dream_summary(root)
}
dream_read <- function(root, point) .mj(file.path(root, "memory", "dreams", paste0(point, ".json")))
dream_accepted <- function(root, point, type = NULL) {
  x <- dream_read(root, point)$proposals %||% list()
  Filter(function(p) identical(p$fate, "accepted") && (is.null(type) || identical(p$type, type)), x)
}
# Yield per type over all points, so that a type that does not pay can be dropped.
dream_summary <- function(root) {
  dir <- file.path(root, "memory", "dreams")
  pts <- list.files(dir, "^step[0-9]\\.json$", full.names = TRUE)
  rows <- bind_rows(lapply(pts, function(f) { x <- .mj(f); ps <- x$proposals %||% list(); if (!length(ps)) return(NULL)
    tibble(point = x$point, type = vapply(ps, function(p) .ch(p$type), ""), fate = vapply(ps, function(p) .ch(p$fate), "")) }))
  topup <- .mj(file.path(dir, "step6.json"))$topup
  out <- if (!nrow(rows)) list() else lapply(split(rows, paste(rows$point, rows$type)), function(r) list(point = r$point[1], type = r$type[1],
    proposed = nrow(r), accepted = sum(r$fate == "accepted"), rejected = sum(r$fate == "rejected"), untested = sum(r$fate == "untested")))
  write_json(list(note = "Yield of the dreams of this run, per point and type.", mode = dream_mode(), by_type = unname(out), topup = topup),
             file.path(dir, "summary.json"), auto_unbox = TRUE, pretty = TRUE, null = "null")
  invisible(out)
}
DREAM_TYPES <- c(traditions = "Traditions grouped", moderator = "Moderator of opposite findings", same_as_predictor = "Explanation that is the predictor, a variant or its opposite",
                 same_variable = "Effect that is the same variable as an explanation", indirect_path = "Indirect path", topup = "Studies added by the reading list")
dream_report_lines <- function(root, points) {
  if (!dream_on()) return(character())
  s <- .mj(file.path(root, "memory", "dreams", "summary.json"))
  rows <- Filter(function(r) r$point %in% points, s$by_type %||% list())
  tp <- if ("step6" %in% points) s$topup
  if (!length(rows) && is.null(tp)) return(character())
  row <- function(rs) vapply(rs, function(r) sprintf("| %s | %s | %d | %d | %d | %d |", sub("step", "after step ", r$point), DREAM_TYPES[[r$type]] %||% r$type,
                                                   as.integer(r$proposed), as.integer(r$accepted), as.integer(r$rejected), as.integer(r$untested)), "")
  c("", paste0("**Dreams** _(proposals a language model made from this run's memory; each counts only when a check by code accepts it; details in `memory/dreams/`",
               if (dream_mode() == "note") "; LIT_DREAM=note: nothing acts on them", ")_"), "",
    "| Where | Proposal | Proposed | Accepted | Rejected | Not tested |", "|---|---|---|---|---|---|",
    row(Filter(function(r) r$point <= "step6", rows)),
    if (!is.null(tp)) sprintf("| after step 6 | %s | %d | %d testing effects | %d not about the predictor | %d |", DREAM_TYPES[["topup"]],
                              as.integer(tp$added %||% 0), as.integer(tp$testing %||% 0), as.integer(tp$not_about %||% 0), as.integer(tp$other %||% 0)),
    row(Filter(function(r) r$point > "step6", rows)), "")
}

# A dream that fails leaves the step as it would be without it.
dream_safely <- function(expr, what) tryCatch(expr, error = function(e) { message("  The dream (", what, ") was left out: ", conditionMessage(e)); NULL })

# ---- The checks ---------------------------------------------------------------------------------------------
# Blind split. rows: key, text (what was studied, design, context; never the result), dir ("increases"/"decreases").
# yes and no must each hold at least min_n studies (with 2 a chance split was accepted in a trial), each side at least `share` one way, and the two sides different ways.
split_check <- function(dirs, answers, min_n = 3, share = 0.75) {
  side <- function(a) { d <- dirs[answers == a]; n <- length(d); if (!n) return(list(n = 0L, way = NA_character_, share = 0))
    t <- sort(table(d), decreasing = TRUE); list(n = n, way = names(t)[1], share = as.numeric(t[1]) / n, increases = sum(d == "increases"), decreases = sum(d == "decreases")) }
  y <- side("yes"); n <- side("no")
  ok <- y$n >= min_n && n$n >= min_n && y$share >= share && n$share >= share && !identical(y$way, n$way)
  list(accepted = ok, yes = y, no = n, unclear = sum(!answers %in% c("yes", "no")))
}
# A moderator question must name ONE general property of a study. A long question, a list of cases or examples, or a contrast
# ("rather than") lets the proposer, who saw the results, describe the studies one by one, and the blind split then proves nothing.
question_problem <- function(q) {
  if (is.na(q) || nchar(q) < 8) return("no usable question")
  w <- length(strsplit(trimws(q), "\\s+")[[1]])
  if (w > 20) return(sprintf("%d words (at most 20)", w))
  if (grepl("\\(|e\\.g\\.|i\\.e\\.|\\beither\\b|rather than|/|;", q, ignore.case = TRUE)) return("a list, examples or a contrast")
  if (lengths(regmatches(q, gregexpr("\\bor\\b|,", q, ignore.case = TRUE))) > 1) return("more than one alternative")
  NA_character_
}
dream_moderators <- function(root, groups, point, cap, outcome_word) {
  # groups: list of list(id, name, about, rows = tibble(key, text, result, dir)) with opposite findings
  groups <- head(groups, cap); if (!length(groups)) return(list())
  q_schema <- obj_schema(list(question = list(type = "string"), why = list(type = "string")))
  a_schema <- obj_schema(list(answers = list(type = "array", items = obj_schema(list(key = list(type = "string"), answer = .enum("yes", "no", "unclear"))))))
  asked <- .dmap(groups, function(g) {
    r <- g$rows
    ow <- g$outcome %||% outcome_word
    q <- dream_ask(root, paste0("Studies of ", g$about, " disagree: some find that more of it increases ", ow, ", others that it decreases it.\n\n",
      "Findings (key; what was studied, design, context; result as counted for MORE of it):\n",
      paste(sprintf("[%s] %s => %s", r$key, r$text, r$result), collapse = "\n"),
      "\n\nPropose ONE yes/no question about the studies that would separate those finding an increase from those finding a decrease. ",
      "It must be answerable for each study from what was studied, its design and its context alone (for example the population, the country, ",
      "the kind of measure or treatment), never from its result. It must name ONE general property that any study could have: at most 20 words, ",
      "no list of alternatives, no examples, no brackets, no 'rather than', no names of particular studies. ",
      "Give in 'why' one sentence on why the answer could matter."), q_schema)
    question <- .ch(q$question); prob <- question_problem(question)
    if (!is.na(prob)) return(list(type = "moderator", concept = g$name, concept_id = g$id, rests_on = r$key, fate = if (is.na(question)) "untested" else "rejected",
                                  proposal = list(question = question, why = .ch(q$why)), check = list(method = "form", reason = prob)))
    d <- r[r$dir %in% c("increases", "decreases"), ]
    d <- d[order(vapply(d$key, function(k) .md5(c(k, question)), "")), ]          # an order unrelated to the results
    a <- dream_ask(root, paste0("Answer this yes/no question for each study, from the description alone.\nQuestion: ", question, "\n\nStudies:\n",
      paste(sprintf("[%s] %s", d$key, d$text), collapse = "\n"), "\n\nAnswer 'unclear' when the description does not say."), a_schema,
      system = "You are a careful coder. Answer from the description only.")
    ans <- setNames(rep("unclear", nrow(d)), d$key)
    for (x in a$answers %||% list()) { k <- gsub("[][]", "", .ch(x$key)); if (!is.na(k) && k %in% names(ans)) ans[[k]] <- .ch(x$answer) %||% "unclear" }
    chk <- split_check(d$dir, unname(ans))
    line <- if (chk$accepted) sprintf("%s: where the answer to \"%s\" is yes, %d of %d studies find that it %s %s; where it is no, %d of %d find that it %s it.",
      g$name, question, max(chk$yes$increases, chk$yes$decreases), chk$yes$n, chk$yes$way, ow, max(chk$no$increases, chk$no$decreases), chk$no$n, chk$no$way)
    list(type = "moderator", concept = g$name, concept_id = g$id, rests_on = d$key, proposal = list(question = question, why = .ch(q$why)),
         check = list(method = "blind split", answers = as.list(ans), yes = chk$yes, no = chk$no, unclear = chk$unclear),
         fate = if (chk$accepted) "accepted" else "rejected", line = line)
  })
  Filter(Negate(is.null), unname(asked))
}
# Blind agreement: the same question asked twice, the second time with the items in another order and no sight of the first answer.
dream_classify <- function(root, items, ask_text, labels, none = "none") {
  # items: tibble(code, text). Returns tibble(code, first, second, agreed)
  sch <- obj_schema(list(items = list(type = "array", items = obj_schema(list(code = list(type = "string"), relation = do.call(.enum, as.list(c(labels, none))))))))
  one <- function(order) { it <- items[order, ]
    a <- dream_ask(root, paste0(ask_text, "\n\nItems:\n", paste(sprintf("%s: %s", it$code, it$text), collapse = "\n"),
                                "\n\nGive every item's code with one relation."), sch)
    out <- setNames(rep(NA_character_, nrow(items)), items$code)
    for (x in a$items %||% list()) { k <- .ch(x$code); if (!is.na(k) && k %in% names(out)) out[[k]] <- .ch(x$relation) }
    out }
  if (!nrow(items)) return(tibble(code = character(), first = character(), second = character(), agreed = character()))
  f <- one(seq_len(nrow(items))); s <- one(rev(seq_len(nrow(items))))
  tibble(code = items$code, first = unname(f), second = unname(s), agreed = ifelse(!is.na(f) & f == s, f, NA_character_))
}

# ---- After step 1: traditions --------------------------------------------------------------------------------
dream_traditions <- function(root, read, max_labels = 300) {
  if (!dream_on() || is.null(read) || !nrow(read) || !"tradition" %in% names(read)) return(NULL)
  r <- read[!is.na(read$tradition) & nchar(trimws(read$tradition)) > 2, ]
  r$tradition <- trimws(tolower(r$tradition))
  freq <- sort(table(r$tradition), decreasing = TRUE)
  if (length(freq) < 4) return(NULL)
  labs <- head(names(freq), max_labels)
  codes <- paste0("L", seq_along(labs))
  g_schema <- obj_schema(list(traditions = list(type = "array", items = obj_schema(list(name = list(type = "string"), description = list(type = "string"),
                                                                                      members = str_array("Codes of the labels in this tradition"))))))
  g <- dream_ask(root, paste0("Readers of a literature named the research tradition of each paper. Group these labels into at most 15 research traditions: ",
    "labels that name the same tradition, school or body of work go together. Leave out labels that fit no group.\n\nLabels (code: label, number of papers):\n",
    paste(sprintf("%s: %s (%d)", codes, labs, as.integer(freq[labs])), collapse = "\n")), g_schema)
  groups <- Filter(function(x) !is.na(.ch(x$name)), g$traditions %||% list())
  if (length(groups) < 2) return(dream_save(root, "step1", list(list(type = "traditions", fate = "untested", proposal = list(), check = list(reason = "no grouping returned")))))
  gnames <- vapply(groups, function(x) .ch(x$name), ""); gcodes <- paste0("G", seq_along(groups))
  first <- setNames(rep(NA_character_, length(labs)), codes)
  for (i in seq_along(groups)) for (m in unlist(groups[[i]]$members)) { m <- trimws(m); if (m %in% codes) first[[m]] <- gcodes[i] }
  # The blind check: the labels sorted into the named traditions by a second request, in batches.
  s_schema <- obj_schema(list(sorted = list(type = "array", items = obj_schema(list(code = list(type = "string"), tradition = list(type = "string"))))))
  book <- paste(sprintf("%s = %s: %s", gcodes, gnames, vapply(groups, function(x) coalesce(.ch(x$description), ""), "")), collapse = "\n")
  batches <- split(seq_along(labs), ceiling(seq_along(labs) / 100))
  second <- setNames(rep(NA_character_, length(labs)), codes)
  for (res in .dmap(batches, function(b) dream_ask(root, paste0("Sort each label into one of these research traditions, or 'none'.\n\nTraditions:\n", book,
      "\n\nLabels:\n", paste(sprintf("%s: %s", codes[rev(b)], labs[rev(b)]), collapse = "\n"), "\n\nGive each label's code and the tradition's code (G1, G2, ...) or none."), s_schema)))
    for (x in res$sorted %||% list()) { k <- .ch(x$code); v <- .ch(x$tradition); if (!is.na(k) && k %in% codes) second[[k]] <- v }
  agreed <- ifelse(!is.na(first) & first == second, first, NA_character_)
  props <- lapply(seq_along(groups), function(i) {
    mem <- labs[which(agreed == gcodes[i])]; prop <- labs[which(first == gcodes[i])]
    papers <- r[r$tradition %in% mem, ]
    list(type = "traditions", name = gnames[i], description = .ch(groups[[i]]$description), proposal = list(labels = prop),
         check = list(method = "blind agreement", labels_agreed = mem, labels_proposed = length(prop)),
         fate = if (length(mem) >= 2 && length(mem) >= 0.5 * length(prop) && nrow(papers) >= 3) "accepted" else "rejected",
         papers = papers$paperId, n_papers = nrow(papers),
         approaches = as.list(table(papers$approach)), levels = as.list(table(papers$level)))
  })
  dream_save(root, "step1", props, list(n_labels = length(freq), n_sorted = length(labs)))
}
dream_traditions_lines <- function(root) {
  acc <- dream_accepted(root, "step1", "traditions"); if (!length(acc) || !dream_acts()) return(character())
  acc <- acc[order(-vapply(acc, function(a) as.integer(a$n_papers %||% 0L), 0L))]
  n <- function(a, k, w) as.integer(a[[k]][[w]] %||% 0L)
  c("**Research traditions** _(the readers' labels grouped by a language model and kept where a second, blind sorting agreed; `memory/dreams/step1.json`)_:", "",
    "| Tradition | Papers | Theoretical | Qualitative | Quantitative | Individual level |", "|---|---|---|---|---|---|",
    vapply(acc, function(a) sprintf("| %s | %d | %d | %d | %d | %d |", a$name, as.integer(a$n_papers), n(a, "approaches", "theoretical"), n(a, "approaches", "qualitative"),
                                    n(a, "approaches", "quantitative"), n(a, "levels", "individual")), ""), "")
}

# ---- After step 3 / step 6 / step 7: moderators ---------------------------------------------------------------
# findings: key, cluster (or one group), as_studied, design, context, counted. Groups with opposite findings (at least 2 each
# way, the smaller side at least a fifth), the most studied first.
opposite_groups <- function(findings, kind, about_fn) {
  if (is.null(findings) || !nrow(findings)) return(list())
  f <- findings[findings$cluster != "ungrouped" & !is.na(findings$key), ]
  out <- lapply(split(f, f$cluster), function(x) {
    x <- x[!duplicated(x$key), ]
    inc <- sum(x$counted == "increases"); dec <- sum(x$counted == "decreases")
    if (inc < 2 || dec < 2 || min(inc, dec) < 0.2 * (inc + dec)) return(NULL)
    list(id = paste0(kind, ":", x$cluster[1]), name = x$cluster[1], about = about_fn(x$cluster[1]), n = nrow(x),
         rows = tibble(key = x$key, text = sprintf("%s; %s; %s", .cell(x$as_studied), .cell(x$design), .cell(x$context)), result = x$counted, dir = x$counted))
  })
  out <- Filter(Negate(is.null), out)
  out[order(-vapply(out, `[[`, 0L, "n"))]
}
dream_moderator_lines <- function(root, point) {
  if (!dream_acts()) return(character())
  acc <- dream_accepted(root, point, "moderator"); if (!length(acc)) return(character())
  c("Checked moderators (a question about the studies, proposed by a language model and answered for each study without its result; it splits the opposite findings):",
    paste0("- ", vapply(acc, function(a) .ch(a$line), "")))
}
dream_step3 <- function(root, findings, coded, outcome, tier) {
  if (!dream_on() || is.null(findings) || !nrow(findings)) return(NULL)
  f <- tibble(key = findings$key, cluster = findings$cluster, as_studied = findings$predictor_as_studied,
              design = vapply(findings$paperId, function(id) .ch(coded[[id]]$design), ""), context = vapply(findings$paperId, function(id) .ch(coded[[id]]$context), ""),
              counted = findings$cluster_result)
  groups <- opposite_groups(f, "explanation", function(n) sprintf("'%s' (an explanation of %s)", n, outcome))
  props <- dream_moderators(root, groups, "step3", .tier_of(tier, DREAM_CAP), outcome)
  dream_save(root, "step3", props, list(groups_with_opposite_findings = length(groups)))
}

# ---- Step 4: which of step 3's explanations are the predictor -----------------------------------------------
dream_step4 <- function(root, step1_dir, predictor, definition, outcome_names) {
  if (!dream_on()) return(NULL)
  book <- .mj(file.path(step1_dir, "predictor_clusters.json"))$generated$clusters
  fx <- .mcsv(file.path(step1_dir, "explanation_findings.csv"))
  if (!length(book) || is.null(fx) || !"cluster" %in% names(fx)) return(NULL)
  ex <- tibble(name = vapply(book, function(b) .ch(b$name), ""), description = vapply(book, function(b) .ch(b$description), ""))
  ex <- ex[!is.na(ex$name) & ex$name %in% fx$cluster, ]
  if (!nrow(ex)) return(NULL)
  ex$code <- paste0("X", seq_len(nrow(ex)))
  cls <- dream_classify(root, tibble(code = ex$code, text = paste0(ex$name, ": ", ex$description)),
    paste0("The predictor of a research idea: ", predictor, ".\nDefinition: ", definition, "\n\nBelow are explanations another part of the review found ",
           "for a different outcome. For each, say whether it IS this predictor (same: the same thing under another name), a variant of it ",
           "(variant: the same kind of thing in a broader or neighbouring form), its opposite or absence (opposite), or something else (none)."),
    c("same", "variant", "opposite"))
  props <- lapply(seq_len(nrow(ex)), function(i) {
    if (is.na(cls$first[i]) || cls$first[i] == "none") return(NULL)
    rows <- fx[fx$cluster == ex$name[i], ]
    wording <- unique(tolower(trimws(rows$predictor_as_studied)))
    wording <- wording[!is.na(wording) & lengths(strsplit(wording, "\\s+")) <= 4 & !has_name(wording, outcome_names)]
    list(type = "same_as_predictor", concept = ex$name[i], relation = cls$first[i], proposal = list(relation = cls$first[i]),
         check = list(method = "blind agreement", second = cls$second[i]), fate = if (!is.na(cls$agreed[i])) "accepted" else "rejected",
         papers = unique(rows$paperId), keys = unique(rows$key), wordings = head(wording, 12))
  })
  dream_save(root, "step4", Filter(Negate(is.null), props), list(n_explanations = nrow(ex)))
}
# Wordings of step 3's studies of the predictor itself: candidate phrases for try_terms().
dream_phrases <- function(root) if (!dream_acts()) character() else
  unique(unlist(lapply(Filter(function(p) identical(p$relation, "same"), dream_accepted(root, "step4", "same_as_predictor")), function(p) unlist(p$wordings))))
dream_step3_ids <- function(root) if (!dream_acts()) character() else unique(unlist(lapply(dream_accepted(root, "step4", "same_as_predictor"), function(p) unlist(p$papers))))
dream_step4_lines <- function(root) {
  acc <- dream_accepted(root, "step4", "same_as_predictor"); if (!length(acc) || !dream_acts()) return(character())
  n <- function(r) { a <- Filter(function(p) identical(p$relation, r), acc); length(unique(unlist(lapply(a, function(p) unlist(p$papers))))) }
  nm <- function(r) paste(vapply(Filter(function(p) identical(p$relation, r), acc), function(p) p$concept, ""), collapse = "; ")
  c("", sprintf(paste0("**Already in steps 1-3** _(explanations of the outcome that a language model judged, twice and blind, to be this predictor or close to it; `memory/dreams/step4.json`)_: ",
                       "%d studies on the predictor itself (%s), %d on variants (%s), %d on its opposite (%s). Step 7 compares them with your question first."),
                n("same"), .cell(nm("same")), n("variant"), .cell(nm("variant")), n("opposite"), .cell(nm("opposite"))), "")
}

# ---- Step 6: reading list, moderators, the same variable as an explanation --------------------------------------
# Papers of the pool not yet coded, closest to how the coded studies (and step 3's, see step 4) word the predictor.
# coded: the codings of the studies already selected (their wordings of the predictor or its opposite, not of variants); pool: papers not selected. Papers the reading list
# added before are coded already and reused from the cache, so a rerun picks the same ones.
dream_reading_list <- function(root, pool, coded, extra_wordings, tier, close_fn) {
  if (!dream_acts() || is.null(pool) || !nrow(pool)) return(NULL)
  w <- unlist(lapply(unname(coded), function(p) if (identical(p$role, "tests_effects")) vapply(Filter(function(e) .ch(e$tested) %in% c("predictor", "opposite"), p$effects), function(e) .ch(e$predictor_as_studied), "")))
  w <- unique(c(w[!is.na(w)], extra_wordings))
  if (!length(w)) return(NULL)
  cand <- pool[!pool$paperId %in% names(coded) & !is.na(pool$abstract) & nchar(pool$abstract) > 100 &
               !not_a_study(pool$title, if ("oa_type" %in% names(pool)) pool$oa_type), ]
  if (!nrow(cand)) return(NULL)
  cand$closeness <- close_fn(paste(w, collapse = "; "), paste(cand$title, cand$abstract))
  head(cand[order(-cand$closeness), ], .tier_of(tier, TOPUP_N))
}
dream_step6 <- function(root, effects, coded, predictor, step1_dir, out6, tier, topup = NULL) {
  if (!dream_on()) return(NULL)
  props <- list()
  if (!is.null(effects) && nrow(effects)) {
    f <- tibble(key = effects$key, cluster = effects$cluster, as_studied = paste0(effects$predictor_as_studied, " -> ", effects$outcome_as_studied),
                design = vapply(effects$paperId, function(id) .ch(coded[[id]]$design), ""), context = vapply(effects$paperId, function(id) .ch(coded[[id]]$context), ""),
                counted = effects$cluster_result)
    groups <- opposite_groups(f, "effect", function(n) predictor)
    groups <- lapply(groups, function(g) { g$outcome <- sprintf("'%s'", g$name); g })
    props <- c(props, dream_moderators(root, groups, "step6", .tier_of(tier, DREAM_CAP), "the outcome"))
    # The same variable: an effect of the predictor (step 6) that is an explanation of the outcome (step 3).
    book3 <- .mj(file.path(step1_dir, "predictor_clusters.json"))$generated$clusters
    oc <- unique(effects$cluster[effects$cluster != "ungrouped"])
    book6 <- .mj(file.path(out6, "outcome_clusters.json"))$generated$clusters
    d6 <- setNames(vapply(book6 %||% list(), function(b) .ch(b$description), ""), vapply(book6 %||% list(), function(b) .ch(b$name), ""))
    if (length(book3) && length(oc)) {
      ex <- vapply(book3, function(b) paste0(.ch(b$name), ": ", .ch(b$description)), "")
      exn <- vapply(book3, function(b) .ch(b$name), "")
      for (i in seq_along(oc)) {
        sch <- obj_schema(list(explanation = list(type = "string"), relation = .enum("same", "reversed", "none")))
        q <- function(order) dream_ask(root, paste0("An effect found in one part of a literature review: '", oc[i], "'", if (!is.na(d6[oc[i]])) paste0(" (", d6[oc[i]], ")"), ".\n\n",
          "Below are variables another part of the review found to explain a different outcome. Is one of them the SAME variable as this effect, measured the same way round ",
          "(same) or as its reverse (reversed)? Give its name exactly as listed, or relation 'none' with an empty name.\n\n", paste0("- ", ex[order], collapse = "\n")), sch)
        a <- q(seq_along(ex)); b <- q(rev(seq_along(ex)))
        an <- resolve_name(.ch(a$explanation), exn); bn <- resolve_name(.ch(b$explanation), exn); ar <- .ch(a$relation); br <- .ch(b$relation)
        if (is.na(ar) || ar == "none" || !an %in% exn) next
        props[[length(props) + 1]] <- list(type = "same_variable", concept = oc[i], explanation = an, relation = ar, proposal = list(explanation = an, relation = ar),
          check = list(method = "blind agreement", second = list(explanation = bn, relation = br)),
          fate = if (identical(an, bn) && identical(ar, br)) "accepted" else "rejected")
      }
    }
  }
  dream_save(root, "step6", props, list(topup = topup))
}

# A name as listed, also when the model wrote a sentence around it: the longest listed name the answer contains.
resolve_name <- function(x, names) {
  if (is.na(x) || !nzchar(x)) return(NA_character_)
  if (x %in% names) return(x)
  hit <- names[vapply(names, function(n) grepl(tolower(n), tolower(x), fixed = TRUE), TRUE)]
  if (length(hit)) hit[which.max(nchar(hit))] else NA_character_
}

# ---- Step 7: indirect paths and moderators of opposite direct tests ---------------------------------------------
dir_of <- function(verdict, inc, dec) {
  v <- tolower(coalesce(verdict, ""))
  if (grepl("confident: increases", v)) "increases" else if (grepl("confident: decreases", v)) "decreases" else
    if (isTRUE(inc >= 2 * max(dec, 1))) "mostly increases" else if (isTRUE(dec >= 2 * max(inc, 1))) "mostly decreases" else "unclear"
}
dream_step7 <- function(root, studies, predictor, outcome, tier) {
  if (!dream_on()) return(NULL)
  props <- list()
  c3 <- .mcsv(file.path(root, "outcome", "explanation_clusters.csv")); c6 <- .mcsv(file.path(root, "predictor", "outcome_clusters.csv"))
  f3 <- .mcsv(file.path(root, "outcome", "explanation_findings.csv")); f6 <- .mcsv(file.path(root, "predictor", "effect_findings.csv"))
  direct <- if (!is.null(studies) && nrow(studies)) studies[as.character(studies$relevance_used) %in% c("direct", "direct_opposite"), ] else NULL
  sign <- function(x) if (grepl("increases", x)) 1 else if (grepl("decreases", x)) -1 else 0
  for (m in dream_accepted(root, "step6", "same_variable")) {
    r6 <- c6[c6$cluster == m$concept, ]; r3 <- c3[c3$cluster == m$explanation, ]
    if (!nrow(r6) || !nrow(r3)) next
    a <- dir_of(r6$verdict, .n(r6$inc), .n(r6$dec)); b <- dir_of(r3$verdict, .n(r3$inc), .n(r3$dec))
    sb <- sign(b) * if (identical(m$relation, "reversed")) -1 else 1
    implied <- if (sign(a) * sb > 0) "more of the predictor, more of the outcome" else if (sign(a) * sb < 0) "more of the predictor, less of the outcome" else "no direction (one half is unclear)"
    props[[length(props) + 1]] <- list(type = "indirect_path", mediator = m$concept, explanation = m$explanation, relation = m$relation,
      predictor_to_mediator = list(direction = a, studies = .n(r6$studies), verdict = r6$verdict, keys = head(unique(f6$key[f6$cluster == m$concept]), 8)),
      mediator_to_outcome = list(direction = b, studies = .n(r3$studies), verdict = r3$verdict, keys = head(unique(f3$key[f3$cluster == m$explanation]), 8)),
      implied = implied, direct_tests = if (is.null(direct)) 0L else nrow(direct),
      proposal = list(path = paste(predictor, "->", m$concept, "->", outcome)), check = list(method = "built from accepted matches and the steps' verdicts"),
      fate = if (sign(a) != 0 && sign(b) != 0) "accepted" else "rejected")
  }
  if (!is.null(direct) && nrow(direct)) {
    cnt <- unname(c("increases outcome" = "increases", "reduces outcome" = "decreases")[direct$direction])
    cnt <- ifelse(direct$relevance_used == "direct_opposite" & cnt %in% names(FLIP_DIR), FLIP_DIR[cnt], cnt)
    f <- tibble(key = direct$key, cluster = "direct tests", as_studied = paste0(direct$predictor_as_studied, " -> ", direct$outcome_as_studied),
                design = direct$design, context = direct$context, counted = coalesce(cnt, "other"))
    groups <- opposite_groups(f, "link", function(n) predictor)
    props <- c(props, dream_moderators(root, groups, "step7", .tier_of(tier, DREAM_CAP), outcome))
  }
  dream_save(root, "step7", props)
}
dream_paths <- function(root) if (!dream_acts()) list() else dream_accepted(root, "step7", "indirect_path")
dream_path_lines <- function(root, for_model = FALSE) {
  p <- dream_paths(root); if (!length(p)) return(character())
  if (for_model) return(c("Indirect paths (an effect of the predictor in its own review that is, by two blind matches, the same variable as an explanation of the outcome in the outcome's review; directions are the steps' rule-based verdicts):",
    vapply(p, function(x) sprintf("- predictor -> %s (%s; %s studies) and %s -> outcome (%s; %s studies)%s: implied %s", x$mediator, x$predictor_to_mediator$direction,
      x$predictor_to_mediator$studies, x$explanation, x$mediator_to_outcome$direction, x$mediator_to_outcome$studies,
      if (identical(x$relation, "reversed")) " [measured the other way round]" else "", x$implied), "")))
  c("_An effect of the predictor (step 6) that is the same variable as an explanation of the outcome (step 3), matched twice and blind by a language model; ",
    "the directions are the two steps' rule-based verdicts. A path is a lead for a study of mediation, not evidence that the predictor affects the outcome._", "",
    "| Via | Predictor → it (step 6) | It → outcome (step 3) | Implied | Studies |", "|---|---|---|---|---|",
    vapply(p, function(x) sprintf("| %s%s | %s (%s studies) | %s (%s studies) | %s | %s; %s |", x$mediator,
      if (!identical(x$mediator, x$explanation)) paste0(" = ", x$explanation, if (identical(x$relation, "reversed")) " (reversed)" else "") else "",
      x$predictor_to_mediator$direction, x$predictor_to_mediator$studies, x$mediator_to_outcome$direction, x$mediator_to_outcome$studies, x$implied,
      paste(unlist(x$predictor_to_mediator$keys), collapse = ", "), paste(unlist(x$mediator_to_outcome$keys), collapse = ", ")), ""))
}
